#!/usr/bin/env python3
"""Parse the full read-only EPSS LUT dump without inventing missing data."""
import argparse
import csv
import json
import re
from pathlib import Path

CPU_TO_DOMAIN = {0: "0", 4: "1", 7: "2"}
BEGIN = re.compile(
    r"EPSS_DUMP_BEGIN cpu=(\d+) entries=(\d+) stride=(\d+) "
    r"xo_rate=(\d+) cpu_hw_rate=(\d+)"
)
ROW = re.compile(
    r"EPSS_RAW cpu=(\d+) row=(\d+) "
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
    metadata = {}
    rows = []

    for line_no, line in enumerate(args.log.read_text(errors="replace").splitlines(), 1):
        begin = BEGIN.search(line)
        if begin:
            cpu, entries, stride, xo_rate, cpu_hw_rate = map(int, begin.groups())
            if cpu not in CPU_TO_DOMAIN:
                raise SystemExit(f"FAIL: unexpected EPSS representative CPU {cpu}")
            domain = CPU_TO_DOMAIN[cpu]
            metadata[domain] = {
                "cpu": cpu,
                "entries": entries,
                "stride_bytes": stride,
                "xo_rate_hz": xo_rate,
                "cpu_hw_rate_hz": cpu_hw_rate,
            }
            continue

        match = ROW.search(line)
        if not match:
            continue
        cpu, row, freq_raw, volt_raw, src, lval, cores, freq, volt, vc = match.groups()
        cpu = int(cpu)
        if cpu not in CPU_TO_DOMAIN:
            raise SystemExit(f"FAIL: unexpected EPSS representative CPU {cpu}")
        domain = CPU_TO_DOMAIN[cpu]
        rows.append({
            "domain": int(domain), "cpu": cpu, "row": int(row),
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

    baseline_path = Path(__file__).resolve().parents[1] / "expected-stock-frequencies.json"
    baseline = json.loads(baseline_path.read_text())
    summary_domains = {}
    for domain in ("0", "1", "2"):
        if domain not in domains or domain not in metadata:
            raise SystemExit(f"FAIL: missing EPSS dump for domain {domain}")
        items = domains[domain]
        meta = metadata[domain]
        indexes = [x["row"] for x in items]
        expected_indexes = list(range(meta["entries"]))
        if indexes != expected_indexes:
            raise SystemExit(
                f"FAIL domain {domain}: expected row indexes 0..{meta['entries'] - 1}, got {indexes}"
            )
        if meta["stride_bytes"] != 4:
            raise SystemExit(f"FAIL domain {domain}: unexpected LUT stride {meta['stride_bytes']} bytes")
        if any(x["cpu"] != meta["cpu"] for x in items):
            raise SystemExit(f"FAIL domain {domain}: CPU label differs between header and rows")

        decode_mismatches = []
        for item in items:
            independent_khz = (
                meta["xo_rate_hz"] * item["lval"] // 1000
                if item["src"] else meta["cpu_hw_rate_hz"] // 1000
            )
            if independent_khz != item["freq_khz"]:
                decode_mismatches.append({
                    "row": item["row"],
                    "driver_khz": item["freq_khz"],
                    "independent_khz": independent_khz,
                })

        expected_freqs = baseline["domains"][domain]["frequencies"]
        observed = {x["freq_khz"] for x in items}
        missing = [f for f in expected_freqs if f not in observed]
        summary_domains[domain] = {
            **meta,
            "rows": len(items),
            "decoded_frequencies_khz": [x["freq_khz"] for x in items],
            "raw_frequency_words": [x["freq_raw"] for x in items],
            "raw_voltage_words": [x["volt_raw"] for x in items],
            "expected_sysfs_frequencies": len(expected_freqs),
            "expected_frequencies_missing_from_raw": missing,
            "decode_mismatches": decode_mismatches,
            "expected_table_match": not missing and not decode_mismatches,
        }

    csv_path = out / "epss_raw_rows.csv"
    with csv_path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    summary = {
        "input": str(args.log),
        "total_rows": len(rows),
        "expected_stock_steps": baseline["expected_total_steps"],
        "domains": summary_domains,
        "note": "All hardware row indexes are preserved. No rows or OPPs are synthesized."
    }
    json_path = out / "epss_raw_summary.json"
    json_path.write_text(json.dumps(summary, indent=2) + "\n")
    matched = sum(x["expected_table_match"] for x in summary_domains.values())
    print(f"PASS: parsed {len(rows)} raw EPSS rows across domains 0, 1 and 2")
    print(f"Independent raw-word decode and stock-table cross-check: {matched}/3 domains match")
    print(f"CSV: {csv_path}")
    print(f"JSON: {json_path}")

if __name__ == "__main__":
    main()
