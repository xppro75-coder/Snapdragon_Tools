#!/usr/bin/env python3
"""Decode full read-only EPSS LUT dumps emitted by qcom-cpufreq-hw."""
from __future__ import annotations
import argparse, csv, re, sys
from collections import defaultdict
from pathlib import Path

PATTERN = re.compile(
    r"EPSS_RAW\s+domain=(?P<domain>\d+)\s+cpu=(?P<cpu>\d+)\s+row=(?P<row>\d+)\s+"
    r"freq_raw=0x(?P<freq_raw>[0-9a-fA-F]{8})\s+"
    r"volt_raw=0x(?P<volt_raw>[0-9a-fA-F]{8})\s+"
    r"src=(?P<src>\d+)\s+lval=(?P<lval>\d+)\s+"
    r"core_count=(?P<core_count>\d+)\s+freq_khz=(?P<freq_khz>\d+)\s+"
    r"volt_uv=(?P<volt_uv>\d+)\s+vc=(?P<vc>\d+)\s+"
    r"xo_rate_hz=(?P<xo_rate_hz>\d+)\s+"
    r"cpu_hw_rate_hz=(?P<cpu_hw_rate_hz>\d+)"
)
DOMAINS = {0: ("LITTLE", 0), 1: ("BIG", 4), 2: ("PRIME", 7)}
MAX_CORES = 4
FIELDS = ["domain", "cluster", "cpu", "row", "freq_raw", "volt_raw", "src",
          "lval", "core_count", "max_cores", "driver_class", "freq_khz",
          "volt_uv", "vc", "xo_rate_hz", "cpu_hw_rate_hz",
          "freq_decode_ok", "volt_decode_ok", "duplicate_prev"]

def parse_lines(lines):
    rows = defaultdict(list)
    for line_no, line in enumerate(lines, 1):
        m = PATTERN.search(line)
        if not m:
            continue
        g = m.groupdict()
        row = {k: (int(v, 16) if k.endswith("_raw") else int(v))
               for k, v in g.items()}
        fr, vr = row["freq_raw"], row["volt_raw"]
        raw_src, raw_lval = (fr >> 30) & 3, fr & 0xff
        raw_cc = (fr >> 16) & 7
        raw_uv, raw_vc = (vr & 0xfff) * 1000, (vr >> 16) & 0x3f
        expected_freq = (row["xo_rate_hz"] * raw_lval // 1000
                         if raw_src else row["cpu_hw_rate_hz"] // 1000)
        cc = row["core_count"]
        driver_class = ("normal" if cc == MAX_CORES else
                        "skip_pair_candidate" if cc == MAX_CORES - 1 else
                        "boost_flagged")
        row["cluster"] = DOMAINS.get(row["domain"], ("UNKNOWN", -1))[0]
        row["max_cores"] = MAX_CORES
        row["driver_class"] = driver_class
        row["freq_decode_ok"] = (raw_src == row["src"] and
                                 raw_lval == row["lval"] and
                                 raw_cc == cc and
                                 expected_freq == row["freq_khz"])
        row["volt_decode_ok"] = (raw_uv == row["volt_uv"] and raw_vc == row["vc"])
        row["duplicate_prev"] = False
        row["line_no"] = line_no
        row["freq_raw"] = f"0x{fr:08x}"
        row["volt_raw"] = f"0x{vr:08x}"
        rows[row["domain"]].append(row)
    for domain_rows in rows.values():
        domain_rows.sort(key=lambda x: x["row"])
        for i in range(1, len(domain_rows)):
            if domain_rows[i]["freq_khz"] == domain_rows[i-1]["freq_khz"]:
                domain_rows[i]["duplicate_prev"] = True
    return dict(rows)

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", type=Path, help="dmesg/logcat text containing EPSS_RAW lines")
    ap.add_argument("--out-dir", type=Path, default=Path("epss_decoded"))
    ap.add_argument("--allow-missing-domains", action="store_true")
    ap.add_argument("--expected-rows", type=int, default=40,
                    help="expected raw rows per domain (default: 40 from the pinned Kona DTS/driver)")
    args = ap.parse_args()
    if not args.input.is_file():
        ap.error(f"input file does not exist: {args.input}")
    rows = parse_lines(args.input.read_text(errors="replace").splitlines())
    missing = sorted(set(DOMAINS) - set(rows))
    if missing and not args.allow_missing_domains:
        print("ERROR: missing domains: " + ", ".join(f"{d}:{DOMAINS[d][0]}" for d in missing), file=sys.stderr)
        return 2
    if not rows:
        print("ERROR: no EPSS_RAW records found", file=sys.stderr)
        return 2
    args.out_dir.mkdir(parents=True, exist_ok=True)
    errors, summary = 0, []
    for domain in sorted(rows):
        dr = rows[domain]
        indexes = [r["row"] for r in dr]
        contiguous = indexes == list(range(len(dr)))
        if not contiguous:
            errors += 1
        if len(dr) != args.expected_rows:
            print(f"ERROR: domain {domain} has {len(dr)} rows; expected {args.expected_rows}", file=sys.stderr)
            errors += 1
        expected_cpu = DOMAINS.get(domain, ("UNKNOWN", -1))[1]
        for row in dr:
            if row["cpu"] != expected_cpu:
                errors += 1
            if not row["freq_decode_ok"] or not row["volt_decode_ok"]:
                errors += 1
        path = args.out_dir / f"domain{domain}_{DOMAINS.get(domain, ('unknown', -1))[0].lower()}.csv"
        with path.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            w.writerows({k: row[k] for k in FIELDS} for row in dr)
        freqs = [r["freq_khz"] for r in dr]
        terminal = next((r["row"] for r in dr if r["duplicate_prev"]), None)
        summary.append((domain, DOMAINS.get(domain, ("UNKNOWN", -1))[0], len(dr),
                        min(freqs), max(freqs), terminal, contiguous, path))
    print("domain cluster rows min_khz max_khz first_duplicate_row contiguous csv")
    for item in summary:
        print(*item)
    if errors:
        print(f"VALIDATION FAILED: {errors} raw-decode/domain/index issue(s)", file=sys.stderr)
        return 1
    print("All captured raw rows decoded and indexed. The full pre-pass continues beyond the driver's first duplicate-frequency terminator.")
    print("This validates the dump, not electrical reachability or thermal safety.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
