"""Run Bronze, Silver, Gold, verification and evidence views."""
import argparse
import csv
import json
import os
import platform
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import duckdb

from analytics import analyze
from source import SOURCE_BYTES, SOURCE_SHA256, download_source, sha256
from storage import ProjectStorage
from verify import verify

PREFIX = "bigdata-project"
RUNS = Path("runs")
ASSETS = ("silver.parquet", "weather_impact.csv", "quality.json", "benchmark.json", "verification.json")


def utc_now():
    return datetime.now(timezone.utc)


def save_json(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def commit_id():
    head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
    return head.stdout.strip() if head.returncode == 0 else "unavailable"


def run(bucket):
    started = utc_now()
    run_id = f"{started:%Y%m%dT%H%M%SZ}-{uuid4().hex[:6]}"
    folder = RUNS / run_id
    folder.mkdir(parents=True)
    namespace = os.environ.get("KUBERNETES_NAMESPACE")
    identity = {
        "run_id": run_id,
        "started_utc": started.isoformat(timespec="seconds"),
        "namespace": namespace,
        "pod": os.environ.get("HOSTNAME") if namespace else None,
        "bucket": bucket,
        "commit": commit_id(),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "duckdb": duckdb.__version__,
    }
    storage = ProjectStorage(bucket, PREFIX) if bucket else None
    remote_prefix = f"{PREFIX}/processed/{run_id}/"
    trace = []

    def step(component, message):
        line = f"{utc_now():%H:%M:%SZ} [{component}] {message}"
        print(line, flush=True)
        trace.append({"component": component, "line": line})

    print(f"Run {run_id} | {namespace or 'no Kubernetes namespace'} | commit {identity['commit']}", flush=True)

    def audit(quality):
        step("DuckDB", f"Bronze type/key checks passed: {quality['raw_rows']:,} rows, "
                       f"{quality['missing_calendar_slots']} absent hours")

    with TemporaryDirectory() as temporary:
        staging = Path(temporary)
        source = download_source(staging)
        step("UCI", f"hour.csv downloaded and SHA-256 checked ({SOURCE_BYTES:,} bytes)")
        bronze = source
        if storage:
            bronze = staging / "s3-hour.csv"
            key = storage.stage_bronze(source, bronze)
            step("S3", f"{key} uploaded, read back and SHA-256 matched")
        gold = folder / "weather_impact.csv"
        quality, timings = analyze(bronze, folder / "silver.parquet", gold, staging, audit)
        step("DuckDB", f"Silver ZSTD Parquet written ({timings['parquet']['bytes']:,} bytes)")
        step("DuckDB", "Gold produced from materialized Silver (6 rows, shared hourly strata)")
        save_json(folder / "quality.json", quality)
        save_json(folder / "benchmark.json", timings)
        check_target = gold
        if storage:
            for name in ("silver.parquet", "weather_impact.csv", "quality.json", "benchmark.json"):
                storage.put(folder / name, remote_prefix + name)
            check_target = staging / "published-gold.csv"
            storage.client.download_file(bucket, remote_prefix + gold.name, str(check_target))
            if sha256(check_target) != sha256(gold):
                raise ValueError("Published Gold SHA-256 differs from the computed Gold")
            step("S3", "Silver and Gold uploaded; published Gold SHA-256 matched")
        verification = verify(bronze, check_target)
        save_json(folder / "verification.json", verification)
        step("Python", f"Independent Bronze-to-Gold check passed: {verification['gold_rows']} rows, "
                       f"{verification['numeric_fields_checked']} numeric values")
        step("DuckDB", f"7 paired trials: Parquet {timings['parquet']['median_ms']:.3f} ms; "
                       f"CSV {timings['csv']['median_ms']:.3f} ms (median)")
        with gold.open(newline="", encoding="utf-8") as stream:
            for result in csv.DictReader(stream):
                if result["rider_type"] == "total":
                    step("Result", f"{result['period']}: {float(result['adjusted_delta_pct']):+.2f}% total rentals")

    manifest = {
        **identity,
        "finished_utc": utc_now().isoformat(timespec="seconds"),
        "raw_sha256": SOURCE_SHA256,
        "raw_s3_uri": f"s3://{bucket}/{PREFIX}/raw/hour.csv" if storage else None,
        "processed_s3_uri": f"s3://{bucket}/{remote_prefix}" if storage else None,
        "artifacts": {
            name: {"bytes": (folder / name).stat().st_size, "sha256": sha256(folder / name)}
            for name in ASSETS
        },
        "trace": trace,
    }
    success = folder / "_SUCCESS.json"
    if storage:
        storage.put(folder / "verification.json", remote_prefix + "verification.json")
        # A run is complete in S3 only after all assets and their checks succeed.
        pending = folder / "_pending.json"
        save_json(pending, manifest)
        storage.put(pending, remote_prefix + success.name)
        pending.rename(success)
        print(f"Complete: {manifest['processed_s3_uri']}", flush=True)
    else:
        save_json(success, manifest)
    print(f"Local results: {folder}", flush=True)


def evidence(view, run_id):
    manifests = sorted(RUNS.glob("*/_SUCCESS.json"), reverse=True)
    if run_id:
        manifests = [path for path in manifests if path.parent.name == run_id]
    if not manifests:
        raise ValueError("No matching completed run in runs/.")
    path = manifests[0]
    run_manifest = load_json(path)
    namespace = run_manifest["namespace"]
    bucket = run_manifest["bucket"]
    print(f"{utc_now():%Y-%m-%d %H:%M:%S UTC} | Onyxia namespace: {namespace or 'absent (local run)'}")
    print(f"Run {run_manifest['run_id']} | Pod: {run_manifest['pod'] or 'local'} | Commit: {run_manifest['commit']}")
    print(f"Execution started: {run_manifest['started_utc']}")
    if view == "01":
        if not bucket:
            raise ValueError("S3 inventory requires a completed S3 run.")
        storage = ProjectStorage(bucket, PREFIX)
        print(f"Bucket: s3://{bucket}/")
        prefixes = (f"{PREFIX}/raw/", f"{PREFIX}/processed/{run_manifest['run_id']}/")
        for prefix in prefixes:
            for key, size in storage.inventory(prefix):
                print(f"{size:>9,} B  {key}")
        return
    print(f"Python {run_manifest['python']} | DuckDB {run_manifest['duckdb']}")
    for event in run_manifest["trace"]:
        component = event["component"]
        is_benchmark = event["line"].endswith("(median)")
        if view == "02" and component in ("UCI", "S3", "DuckDB") and not is_benchmark:
            print(event["line"])
        if view == "03" and (component in ("Python", "Result") or is_benchmark):
            print(event["line"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    execute = commands.add_parser("run")
    execute.add_argument("--local", action="store_true", help="Run without S3 for development")
    execute.add_argument("--bucket", default=os.environ.get("KUBERNETES_NAMESPACE"))
    show = commands.add_parser("evidence")
    show.add_argument("view", choices=("01", "02", "03"))
    show.add_argument("--run-id")
    args = parser.parse_args()
    if args.command == "evidence":
        evidence(args.view, args.run_id)
    else:
        if not args.local and not args.bucket:
            parser.error("Use --bucket with your Onyxia bucket, or --local for development.")
        run(None if args.local else args.bucket)


if __name__ == "__main__":
    main()
