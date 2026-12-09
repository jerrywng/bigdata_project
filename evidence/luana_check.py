"""Independent check of the report's adjusted commute-hour change (Luana Deduit, Gr11).

Uses only the Python standard library (csv, fractions) on the original UCI hour.csv.
It does not import or reuse src/verify.py or the SQL pipeline.

Usage:
    python evidence/luana_check.py path/to/hour.csv
"""
import csv
import hashlib
import sys
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

PINNED_SHA256 = "e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f"
PEAK_HOURS = (7, 8, 9, 16, 17, 18)
REPORTED_PCT = -42.67


def load_groups(path):
    """Total rentals per (year, month, hour), split by weather category 1 and 3."""
    groups = defaultdict(lambda: {1: [], 3: []})
    with path.open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            # workingday = 1 means neither a weekend nor a holiday.
            if row["workingday"] != "1":
                continue
            hour = int(row["hr"])
            weather = int(row["weathersit"])
            if hour not in PEAK_HOURS or weather not in (1, 3):
                continue
            year, month = int(row["dteday"][:4]), int(row["dteday"][5:7])
            groups[year, month, hour][weather].append(int(row["cnt"]))
    return groups


def main():
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "hour.csv")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    print(f"File: {path} ({path.stat().st_size:,} bytes)")
    print(f"SHA-256: {digest} ({'matches' if digest == PINNED_SHA256 else 'DOES NOT match'} the pinned UCI file)")

    groups = load_groups(path)
    shared = {key: g for key, g in sorted(groups.items()) if g[1] and g[3]}

    weight_total = sum(len(g[3]) for g in shared.values())
    clear_mean = sum(len(g[3]) * Fraction(sum(g[1]), len(g[1])) for g in shared.values()) / weight_total
    precip_mean = Fraction(sum(sum(g[3]) for g in shared.values()), weight_total)
    change_pct = 100 * (precip_mean / clear_mean - 1)

    print("\nOverall (working days, hours 7-9 and 16-18, total rentals)")
    print(f"  (year, month, hour) groups with both categories: {len(shared)}")
    print(f"  matched clear hours (cat 1): {sum(len(g[1]) for g in shared.values())}")
    print(f"  matched light-precipitation hours (cat 3): {weight_total}")
    print(f"  weighted clear mean: {float(clear_mean):.4f} rentals/hour")
    print(f"  light-precipitation mean: {float(precip_mean):.4f} rentals/hour")
    print(f"  adjusted change: {float(change_pct):.4f} %  (report: {REPORTED_PCT} %)")
    agrees = round(float(change_pct), 2) == REPORTED_PCT
    print(f"  agrees with the report to 2 decimals: {'yes' if agrees else 'NO'}")

    # Worked example: the single group with the most category-3 hours (earliest on ties).
    key = max(shared, key=lambda k: (len(shared[k][3]), [-x for x in k]))
    g = shared[key]
    c_mean, p_mean = Fraction(sum(g[1]), len(g[1])), Fraction(sum(g[3]), len(g[3]))
    print(f"\nWorked example: year {key[0]}, month {key[1]}, hour {key[2]}:00")
    print(f"  clear: {len(g[1])} hours, {sum(g[1])} rentals, mean {float(c_mean):.4f}")
    print(f"  light precipitation: {len(g[3])} hours, {sum(g[3])} rentals, mean {float(p_mean):.4f}")
    print(f"  change in this group alone: {float(100 * (p_mean / c_mean - 1)):.4f} %")
    return 0 if agrees else 1


if __name__ == "__main__":
    sys.exit(main())
