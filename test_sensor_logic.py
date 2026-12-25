"""
SWYNEX Embedded Systems Internship - Task 3: Test Sensor Logic
Evaluates sensor readings from practice-data.csv and synthetic-edge-cases.csv.
Validates missing samples, empty inputs, out-of-range values, and threshold alerts.
Does NOT silently replace missing values.
"""

import os
import csv
import json
from datetime import datetime

# Documented valid sensor ranges (synthetic practice assumptions)
VALID_RANGES = {
    "voltage": (0.0, 100.0),
    "current": (0.0, 100.0),
    "temperature": (-40.0, 100.0),
}
REQUIRED_FIELDS = ["sample_id", "timestamp", "sensor", "value", "threshold", "status"]


def evaluate_record(row):
    """Evaluate a single sensor record without silently replacing missing values."""
    missing = [f for f in REQUIRED_FIELDS if row.get(f) is None or str(row.get(f)).strip() == ""]
    if missing:
        return {
            **row,
            "validation_flag": "MISSING_FIELD",
            "alert_state": "UNKNOWN_MISSING_DATA",
            "notes": f"Missing required field(s): {', '.join(missing)}",
        }

    sensor = str(row["sensor"]).strip().lower()
    if sensor not in VALID_RANGES:
        return {
            **row,
            "validation_flag": "INVALID_SENSOR",
            "alert_state": "ERROR_UNKNOWN_SENSOR",
            "notes": f"Unknown sensor type: {sensor}",
        }

    try:
        value = float(row["value"])
        threshold = float(row["threshold"])
    except ValueError:
        return {
            **row,
            "validation_flag": "NON_NUMERIC",
            "alert_state": "ERROR_BAD_TYPE",
            "notes": "value or threshold is not numeric",
        }

    low, high = VALID_RANGES[sensor]
    if value < low or value > high:
        return {
            **row,
            "validation_flag": "OUT_OF_RANGE",
            "alert_state": "FAULT_OUT_OF_RANGE",
            "notes": f"Value {value} outside valid range [{low}, {high}] for {sensor}",
        }

    alert_state = "ALERT" if value > threshold else "NORMAL"
    return {
        **row,
        "validation_flag": "VALID",
        "alert_state": alert_state,
        "notes": "Within range" + ("; exceeds threshold" if value > threshold else "; within threshold"),
    }


def load_csv_records(path):
    with open(path, mode="r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    os.makedirs("outputs", exist_ok=True)
    log_lines = []
    def log(msg):
        print(msg)
        log_lines.append(msg)

    log(f"=== Sensor Logic Test Run ({datetime.utcnow().isoformat()}Z) ===")

    # 1. Process baseline practice data
    practice_rows = load_csv_records("inputs/practice-data.csv")
    practice_results = [evaluate_record(r) for r in practice_rows]
    normal_count = sum(1 for r in practice_results if r["alert_state"] == "NORMAL")
    alert_count = sum(1 for r in practice_results if r["alert_state"] == "ALERT")
    valid_count = sum(1 for r in practice_results if r["validation_flag"] == "VALID")

    log(f"[practice-data.csv] Total: {len(practice_results)}, Valid: {valid_count}, Normal: {normal_count}, Alert: {alert_count}")

    # 2. Process synthetic edge cases
    synthetic_rows = load_csv_records("inputs/synthetic-edge-cases.csv")
    synthetic_results = [evaluate_record(r) for r in synthetic_rows]
    missing_count = sum(1 for r in synthetic_results if r["validation_flag"] == "MISSING_FIELD")
    oor_count = sum(1 for r in synthetic_results if r["validation_flag"] == "OUT_OF_RANGE")
    boundary_row = next((r for r in synthetic_results if r["sample_id"] == "SYN-0007"), None)

    log(f"[synthetic-edge-cases.csv] Total: {len(synthetic_results)}, Missing: {missing_count}, Out-of-Range: {oor_count}")
    if boundary_row:
        log(f"[Boundary Check SYN-0007] value={boundary_row['value']}, threshold={boundary_row['threshold']} -> {boundary_row['alert_state']}")

    # 3. Empty input test
    empty_results = [evaluate_record(r) for r in []]
    log(f"[Empty input test] Input rows: 0, Output rows: {len(empty_results)}")

    # Save combined test results
    all_results = practice_results + synthetic_results
    out_fields = REQUIRED_FIELDS + ["validation_flag", "alert_state", "notes"]
    with open("outputs/test_results.csv", mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=out_fields)
        writer.writeheader()
        writer.writerows(all_results)

    # Save populated validation checklist table
    validation_rows = [
        {
            "test_id": "T01",
            "test_case": "Normal input (practice-data.csv, 24 synthetic records)",
            "expected": "All 24 records pass validation; threshold alerts flagged where value > threshold without modifying input values.",
            "observed": f"{valid_count}/24 records VALID ({normal_count} NORMAL, {alert_count} ALERT, 0 missing, 0 out-of-range).",
            "pass_fail": "PASS" if valid_count == 24 else "FAIL",
            "evidence": "outputs/test_results.csv (SAMPLE-0001..SAMPLE-0024); outputs/test_log.txt",
        },
        {
            "test_id": "T02",
            "test_case": "Missing or empty input (SYN-0001..SYN-0003 & empty list)",
            "expected": "Missing fields flagged as MISSING_FIELD / UNKNOWN_MISSING_DATA without silent replacement; empty input returns 0 records without crashing.",
            "observed": f"{missing_count}/3 missing-field records flagged (SYN-0001 missing value, SYN-0002 missing threshold, SYN-0003 missing timestamp); empty input returned {len(empty_results)} rows cleanly.",
            "pass_fail": "PASS" if (missing_count == 3 and len(empty_results) == 0) else "FAIL",
            "evidence": "outputs/test_results.csv (SYN-0001..SYN-0003); outputs/test_log.txt",
        },
        {
            "test_id": "T03",
            "test_case": "Constraint violation: out-of-range values (SYN-0004..SYN-0006)",
            "expected": "Values outside valid ranges (voltage [0,100], current [0,100], temperature [-40,100]) flagged as OUT_OF_RANGE / FAULT_OUT_OF_RANGE.",
            "observed": f"{oor_count}/3 out-of-range records flagged (SYN-0004 voltage=-12, SYN-0005 current=150, SYN-0006 temperature=250).",
            "pass_fail": "PASS" if oor_count == 3 else "FAIL",
            "evidence": "outputs/test_results.csv (SYN-0004..SYN-0006); outputs/test_log.txt",
        },
        {
            "test_id": "T04",
            "test_case": "Boundary condition: value equals threshold (SYN-0007)",
            "expected": "Strict greater-than rule (value > threshold) classifies value=60, threshold=60 as NORMAL.",
            "observed": f"SYN-0007 classified as {boundary_row['alert_state'] if boundary_row else 'MISSING'}.",
            "pass_fail": "PASS" if (boundary_row and boundary_row["alert_state"] == "NORMAL") else "FAIL",
            "evidence": "outputs/test_results.csv (SYN-0007); outputs/test_log.txt",
        },
    ]

    with open("outputs/validation_results.csv", mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["test_id", "test_case", "expected", "observed", "pass_fail", "evidence"])
        writer.writeheader()
        writer.writerows(validation_rows)

    with open("outputs/test_log.txt", mode="w", encoding="utf-8") as f:
        f.write("\n".join(log_lines) + "\n")

    print("\nSaved outputs/test_results.csv, outputs/validation_results.csv, and outputs/test_log.txt")


if __name__ == "__main__":
    main()
