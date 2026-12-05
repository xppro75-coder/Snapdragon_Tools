#!/usr/bin/env python3
"""Validate the known 56-step sysfs baseline without inventing missing values."""
import json
import pathlib
import sys

baseline = pathlib.Path(__file__).resolve().parents[1] / "expected-stock-frequencies.json"
data = json.loads(baseline.read_text())
total = 0
for domain, entry in data["domains"].items():
    values = entry["frequencies"]
    if values != sorted(set(values)):
        raise SystemExit(f"FAIL domain {domain}: values are not strictly increasing and unique")
    print(f"domain {domain} {entry['cluster']}: {len(values)} steps, {values[0]}..{values[-1]} kHz")
    total += len(values)
if total != data["expected_total_steps"]:
    raise SystemExit(f"FAIL: expected {data['expected_total_steps']} steps, got {total}")
print(f"PASS: {total} known stock frequency steps")
