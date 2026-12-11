#!/usr/bin/env python3
"""Verify the patched stock psyche DTBO profile applies to Voyager's boot DTB."""
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

DT_TABLE_MAGIC = 0xD7B7AB1E
FDT_MAGIC = b"\xd0\x0d\xfe\xed"
PROFILE_INDEX = 11
EXPECTED_MODEL = "Qualcomm Technologies, Inc. xiaomi psyche"
EXPECTED_TABLES = {
    0: [300000, 403200, 518400, 614400, 691200, 787200, 883200, 979200,
        1075200, 1171200, 1248000, 1344000, 1420800, 1516800, 1612800,
        1708800, 1804800],
    1: [710400, 825600, 940800, 1056000, 1171200, 1286400, 1382400,
        1478400, 1574400, 1670400, 1766400, 1862400, 1958400, 2054400,
        2150400, 2246400, 2342400, 2419200],
    2: [844800, 960000, 1075200, 1190400, 1305600, 1401600, 1516800,
        1632000, 1747200, 1862400, 1977600, 2073600, 2169600, 2265600,
        2361600, 2457600, 2553600, 2649600, 2745600, 2841600, 3187200],
}


def u32(data: bytes, offset: int) -> int:
    return struct.unpack_from(">I", data, offset)[0]


def run(args: list[str]) -> str:
    result = subprocess.run(args, text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE)
    if result.returncode:
        raise RuntimeError(
            f"Command failed ({result.returncode}): {' '.join(args)}\n"
            f"{result.stdout}\n{result.stderr}"
        )
    return result.stdout.strip()


def extract_psyche_overlay(dtbo_path: Path, output: Path) -> None:
    data = dtbo_path.read_bytes()
    if u32(data, 0) != DT_TABLE_MAGIC:
        raise RuntimeError("Final dtbo.img is not an Android DT table")
    header_size, entry_size, count, entries_offset = (
        u32(data, 8), u32(data, 12), u32(data, 16), u32(data, 20)
    )
    if (header_size, entry_size, count, entries_offset) != (32, 32, 29, 32):
        raise RuntimeError("Unexpected final DTBO table geometry")
    entry = entries_offset + PROFILE_INDEX * entry_size
    size, offset = u32(data, entry), u32(data, entry + 4)
    blob = data[offset:offset + size]
    output.write_bytes(blob)
    model = run(["fdtget", "-t", "s", str(output), "/", "model"])
    if model != EXPECTED_MODEL:
        raise RuntimeError(f"DTBO entry {PROFILE_INDEX} is not psyche: {model!r}")


def extract_psyche_base_dtb(dtb_path: Path, output: Path) -> int:
    data = dtb_path.read_bytes()
    pos = 0
    matches = []
    while True:
        pos = data.find(FDT_MAGIC, pos)
        if pos < 0:
            break
        if pos + 8 > len(data):
            break
        size = u32(data, pos + 4)
        if size < 40 or pos + size > len(data):
            pos += 4
            continue
        candidate = output.parent / f"candidate-{len(matches)}.dtb"
        candidate.write_bytes(data[pos:pos + size])
        try:
            model = run(["fdtget", "-t", "s", str(candidate), "/", "model"])
        except RuntimeError:
            candidate.unlink(missing_ok=True)
            pos += size
            continue
        if model == EXPECTED_MODEL:
            matches.append((pos, candidate))
        else:
            candidate.unlink(missing_ok=True)
        pos += size
    if len(matches) != 1:
        raise RuntimeError(
            f"Expected exactly one psyche base DTB in collection, found {len(matches)}"
        )
    offset, candidate = matches[0]
    candidate.replace(output)
    return offset


def main() -> None:
    if len(sys.argv) != 4:
        raise SystemExit(
            "usage: verify-psyche-dtbo-overlay.py DTB_COLLECTION DTBO_IMAGE WORKDIR"
        )
    dtb_collection, dtbo_image, workdir = map(Path, sys.argv[1:])
    if not dtb_collection.is_file() or not dtbo_image.is_file():
        raise SystemExit("Missing boot DTB collection or final DTBO image")

    workdir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="psyche-overlay-verify-", dir=workdir) as temp:
        temp_path = Path(temp)
        overlay = temp_path / "stock-psyche.dtbo"
        base = temp_path / "voyager-psyche.dtb"
        merged = temp_path / "merged-psyche.dtb"

        extract_psyche_overlay(dtbo_image, overlay)
        base_offset = extract_psyche_base_dtb(dtb_collection, base)
        model = run(["fdtget", "-t", "s", str(base), "/", "model"])
        symbol_path = run(["fdtget", "-t", "s", str(base), "/__symbols__", "cpufreq_hw"])
        compatible = run(["fdtget", "-t", "s", str(base), symbol_path, "compatible"])
        if "qcom,cpufreq-hw-epss" not in compatible:
            raise RuntimeError(f"Unexpected CPUFreq HW compatible: {compatible!r}")

        run(["fdtoverlay", "-i", str(base), "-o", str(merged), str(overlay)])
        merged_symbol_path = run([
            "fdtget", "-t", "s", str(merged), "/__symbols__", "cpufreq_hw"
        ])
        for domain, expected in EXPECTED_TABLES.items():
            raw = run([
                "fdtget", "-t", "x", str(merged), merged_symbol_path,
                f"qcom,cpufreq-table-{domain}"
            ])
            actual = [int(value, 16) for value in raw.split()]
            if actual != expected:
                raise RuntimeError(f"Applied DTBO domain {domain} table mismatch")

        reg = run(["fdtget", "-t", "x", str(merged), merged_symbol_path, "reg"])
        reg_cells = [int(value, 16) for value in reg.split()]
        expected_reg = [
            0x18591000, 0x1000,
            0x18592000, 0x1000,
            0x18593000, 0x1000,
        ]
        if reg_cells != expected_reg:
            raise RuntimeError(f"Unexpected EPSS register windows: {reg}")

        print(f"Voyager base DTB model: {model}")
        print(f"Base DTB collection offset: {base_offset}")
        print(f"CPUFreq HW node: {merged_symbol_path}")
        print("Stock MIUI psyche DTBO overlay applied successfully.")
        print("Verified EPSS domains: 0x18591000 / 0x18592000 / 0x18593000")
        print("Verified CPUFreq allowlists: LITTLE=17, GOLD=18, PRIME=21")


if __name__ == "__main__":
    main()
