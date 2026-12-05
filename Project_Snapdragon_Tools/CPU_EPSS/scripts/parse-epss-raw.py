#!/usr/bin/env python3
"""Parse read-only EPSS_RAW kernel log rows without inventing missing data."""
import argparse
import csv
import json
import re
from pathlib import Path

ROW = re.compile(
    r"EPSS_RAW domain=(\d+) row=(\d+) "
    r"freq_raw=0x([0-9a-fA-F]{8}) volt_raw=0x([0-9a-fA-F]{8}) "
    r"src=(\d+) lval=(\d+) core_count=(\d+) "
    r"freq_khz=(\d+) volt_uv=(\d+) vc=(\d+)"
)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("log", type=Path, help="epss_probe.txt collected from the probe kernel")
    ap.add_argument("--out", type=Path, default=None, help="output directory (default: beside input)")
    args = ap.parse_args()

    out = args.out or args.log.parent
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for line_no, line in enumerate(args.log.read_text(errors="replace").splitlines(), 1):
        match = ROW.search(line)
        if not match:
            continue
        domain, row, freq_raw, volt_raw, src, lval, cores, freq, volt, vc = match.groups()
        rows.append({
            "domain": int(domain), "row": int(row),
            "freq_raw": "0x" + freq_raw.lower(),
            "volt_raw": "0x" + volt_raw.lower(),
            "src": int(src), "lval": int(lval), "core_count": int(cores),
            "freq_khz": int(freq), "volt_uv": int(volt), "vc": int(vc),
            "source_line": line_no,
        })

    if not rows:
        raise SystemExit("FAIL: no EPSS_RAW rows found in input log")

    rows.sort(key=lambda x: (x["domain"], x["row"]))
    domains = {}
    for item in rows:
        domains.setdefault(str(item["domain"]), []).append(item)

    for domain in ("0", "1", "2"):
        if domain not in domains:
            raise SystemExit(f"FAIL: missing EPSS domain {domain}")
        indexes = [x["row"] for x in domains[domain]]
        if indexes != sorted(set(indexes)):
            raise SystemExit(f"FAIL: duplicate or unordered row indexes in domain {domain}")

    csv_path = out / "epss_raw_rows.csv"
    with csv_path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    summary = {
        "input": str(args.log),
        "total_rows": len(rows),
        "domains": {
            domain: {
                "rows": len(items),
                "decoded_frequencies_khz": [x["freq_khz"] for x in items],
                "raw_frequency_words": [x["freq_raw"] for x in items],
                "raw_voltage_words": [x["volt_raw"] for x in items],
            }
            for domain, items in domains.items()
        },
        "note": "Decoded rows are preserved in hardware row order. No rows or OPPs are synthesized."
    }
    json_path = out / "epss_raw_summary.json"
    json_path.write_text(json.dumps(summary, indent=2) + "\n")
    print(f"PASS: parsed {len(rows)} raw EPSS rows across domains 0, 1 and 2")
    print(f"CSV: {csv_path}")
    print(f"JSON: {json_path}")

if __name__ == "__main__":
    main()
