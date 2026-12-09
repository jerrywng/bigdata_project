"""Check Gold from Bronze with the standard library and exact arithmetic."""
import csv
from collections import defaultdict
from datetime import date
from fractions import Fraction
from math import isclose


def verify(raw_path, gold_path):
    strata = defaultdict(lambda: {1: [], 3: []})
    with raw_path.open(newline="", encoding="utf-8") as stream:
        for record in csv.DictReader(stream):
            day = date.fromisoformat(record["dteday"])
            hour = int(record["hr"])
            weather = int(record["weathersit"])
            if day.weekday() >= 5 or record["holiday"] != "0" or weather not in (1, 3):
                continue
            if hour in (7, 8, 9, 16, 17, 18):
                period = "commute"
            elif hour in range(10, 16):
                period = "midday"
            else:
                continue
            casual = int(record["casual"])
            registered = int(record["registered"])
            strata[period, day.year, day.month, hour][weather].append(
                (casual, registered, casual + registered)
            )

    with gold_path.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    actual = {(row["period"], row["rider_type"]): row for row in rows}
    rider_types = ("casual", "registered", "total")
    periods = ("commute", "midday")
    if len(rows) != 6 or set(actual) != {(p, r) for p in periods for r in rider_types}:
        raise ValueError("Unexpected or duplicate Gold period/rider keys")

    numeric_fields_checked = 0
    for period in periods:
        eligible = [groups for key, groups in strata.items() if key[0] == period]
        shared = [groups for groups in eligible if groups[1] and groups[3]]
        clear_eligible = [rides for groups in eligible for rides in groups[1]]
        precip_eligible = [rides for groups in eligible for rides in groups[3]]
        clear_matched = sum(len(groups[1]) for groups in shared)
        precip_matched = sum(len(groups[3]) for groups in shared)
        for index, rider in enumerate(rider_types):
            clear_target = sum(
                len(groups[3]) * Fraction(sum(rides[index] for rides in groups[1]), len(groups[1]))
                for groups in shared
            ) / precip_matched
            precip_target = Fraction(
                sum(rides[index] for groups in shared for rides in groups[3]), precip_matched
            )
            expected = {
                "eligible_clear_hours": len(clear_eligible),
                "eligible_precip_hours": len(precip_eligible),
                "shared_strata": len(shared),
                "matched_clear_hours": clear_matched,
                "matched_precip_hours": precip_matched,
                "precip_support_pct": Fraction(100 * precip_matched, len(precip_eligible)),
                "crude_clear_mean": Fraction(sum(rides[index] for rides in clear_eligible), len(clear_eligible)),
                "crude_precip_mean": Fraction(sum(rides[index] for rides in precip_eligible), len(precip_eligible)),
                "adjusted_clear_mean": clear_target,
                "adjusted_precip_mean": precip_target,
                "adjusted_delta": precip_target - clear_target,
                "adjusted_delta_pct": 100 * (precip_target / clear_target - 1),
            }
            for field, value in expected.items():
                observed = float(actual[period, rider][field])
                if not isclose(observed, float(value), rel_tol=0, abs_tol=0.00000051):
                    raise ValueError(f"{period}/{rider}/{field}: DuckDB={observed}, Python={float(value)}")
                numeric_fields_checked += 1
    return {"gold_rows": len(rows), "numeric_fields_checked": numeric_fields_checked}
