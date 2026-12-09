"""Run typed DuckDB transformations and compare equivalent Silver formats."""
from pathlib import Path
from statistics import median
from time import perf_counter_ns

import duckdb

SQL = Path(__file__).parent


def sql(name):
    return (SQL / name).read_text(encoding="utf-8")


def sql_literal(value):
    return "'" + str(value).replace("'", "''") + "'"


def describe_result(query):
    return dict(zip((column[0] for column in query.description), query.fetchone(), strict=True))


def analyze(raw_path, silver_path, gold_path, staging, audit_callback):
    with duckdb.connect(config={"threads": 1}) as engine:
        engine.execute(sql("bronze.sql"), [str(raw_path)])
        quality = describe_result(engine.execute(sql("quality.sql")))
        for key in ("duplicate_or_null_ids", "duplicate_hour_slots", "invalid_analytical_rows"):
            if quality[key]:
                raise ValueError(f"Data quality check failed: {key}={quality[key]}")
        audit_callback(quality)

        engine.execute(sql("silver.sql"))
        silver_csv = staging / "silver.csv"
        ordered_silver = "SELECT * FROM silver ORDER BY service_date, hour_of_day"
        engine.execute(f"COPY ({ordered_silver}) TO {sql_literal(silver_path)} (FORMAT PARQUET, COMPRESSION ZSTD)")
        engine.execute(f"COPY ({ordered_silver}) TO {sql_literal(silver_csv)} (FORMAT CSV, HEADER)")
        types = engine.execute("DESCRIBE silver").fetchall()
        csv_columns = ", ".join(f"{sql_literal(col[0])}: {sql_literal(col[1])}" for col in types)
        scans = {
            "parquet": f"read_parquet({sql_literal(silver_path)})",
            "csv": (
                f"read_csv({sql_literal(silver_csv)}, columns = {{{csv_columns}}}, "
                "header = true, auto_detect = false, delim = ',')"
            ),
        }
        query = sql("gold.sql").strip().removesuffix(";")
        engine.execute(f"CREATE OR REPLACE TEMP VIEW silver AS SELECT * FROM {scans['parquet']}")
        engine.execute(f"COPY ({query}) TO {sql_literal(gold_path)} (FORMAT CSV, HEADER)")
        expected = engine.execute(query).fetchall()
        timings = benchmark(engine, scans, query, expected)
        timings["parquet"]["bytes"] = silver_path.stat().st_size
        timings["csv"]["bytes"] = silver_csv.stat().st_size
    return quality, timings


def benchmark(engine, scans, query, expected):
    samples = {format_name: [] for format_name in scans}
    formats = tuple(scans)
    for trial in range(8):
        order = formats if trial % 2 == 0 else formats[::-1]
        for format_name in order:
            engine.execute(f"CREATE OR REPLACE TEMP VIEW silver AS SELECT * FROM {scans[format_name]}")
            started = perf_counter_ns()
            result = engine.execute(query).fetchall()
            elapsed_ms = (perf_counter_ns() - started) / 1_000_000
            if result != expected:
                raise ValueError(f"{format_name} Gold differs from the reference result")
            if trial:
                samples[format_name].append(round(elapsed_ms, 3))
    return {
        name: {"median_ms": median(values), "samples_ms": values}
        for name, values in samples.items()
    }
