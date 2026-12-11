#!/usr/bin/env python3
"""Verify the patched stock psyche DTBO profile applies to all Voyager Kona bases."""
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

DT_TABLE_MAGIC = 0xD7B7AB1E
FDT_MAGIC = b"\xd0\x0d\xfe\xed"
PROFILE_INDEX = 11
EXPECTED_MODEL = "Qualcomm Technologies, Inc. xiaomi psyche"
EXPECTED_BASE_MODELS = {
    "Qualcomm Technologies, Inc. kona v1 SoC",
    "Qualcomm Technologies, Inc. kona v2 SoC",
    "Qualcomm Technologies, Inc. kona v2.1 SoC",
}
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
EXPECTED_REG = [
    0x18591000, 0x1000,
    0x18592000, 0x1000,
    0x18593000, 0x1000,
]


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
    compatible = run(["fdtget", "-t", "s", str(output), "/", "compatible"])
    if "qcom,kona" not in compatible.split():
        raise RuntimeError(f"Unexpected psyche DTBO compatible: {compatible!r}")
    board_id = run(["fdtget", "-t", "x", str(output), "/", "qcom,board-id"])
    if [int(value, 16) for value in board_id.split()] != [0x30, 0]:
        raise RuntimeError(f"Unexpected psyche DTBO board-id: {board_id}")


def extract_base_dtbs(dtb_path: Path, workdir: Path) -> dict[str, Path]:
    data = dtb_path.read_bytes()
    found: dict[str, Path] = {}
    pos = 0
    index = 0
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
        candidate = workdir / f"base-candidate-{index}.dtb"
        index += 1
        candidate.write_bytes(data[pos:pos + size])
        try:
            model = run(["fdtget", "-t", "s", str(candidate), "/", "model"])
        except RuntimeError:
            candidate.unlink(missing_ok=True)
            pos += size
            continue
        if model in EXPECTED_BASE_MODELS:
            if model in found:
                raise RuntimeError(f"Duplicate base DTB model in collection: {model}")
            found[model] = candidate
        else:
            candidate.unlink(missing_ok=True)
        pos += size

    missing = EXPECTED_BASE_MODELS - set(found)
    if missing:
        raise RuntimeError(f"Missing required Voyager base DTBs: {sorted(missing)}")
    return found


def verify_one_base(model: str, base: Path, overlay: Path, workdir: Path) -> None:
    compatible = run(["fdtget", "-t", "s", str(base), "/", "compatible"])
    if "qcom,kona" not in compatible.split():
        raise RuntimeError(f"{model}: base DTB is not compatible with Kona")

    symbol_path = run(["fdtget", "-t", "s", str(base),
                       "/__symbols__", "cpufreq_hw"])
    cpu_compatible = run(["fdtget", "-t", "s", str(base),
                          symbol_path, "compatible"])
    if "qcom,cpufreq-hw-epss" not in cpu_compatible.split():
        raise RuntimeError(f"{model}: unexpected CPUFreq HW compatible {cpu_compatible!r}")

    reg = run(["fdtget", "-t", "x", str(base), symbol_path, "reg"])
    if [int(value, 16) for value in reg.split()] != EXPECTED_REG:
        raise RuntimeError(f"{model}: unexpected EPSS register windows: {reg}")

    merged = workdir / (model.replace(" ", "_").replace(".", "_") + "-merged.dtb")
    run(["fdtoverlay", "-i", str(base), "-o", str(merged), str(overlay)])
    merged_symbol = run(["fdtget", "-t", "s", str(merged),
                         "/__symbols__", "cpufreq_hw"])
    for domain, expected in EXPECTED_TABLES.items():
        raw = run(["fdtget", "-t", "x", str(merged), merged_symbol,
                   f"qcom,cpufreq-table-{domain}"])
        actual = [int(value, 16) for value in raw.split()]
        if actual != expected:
            raise RuntimeError(f"{model}: applied domain {domain} table mismatch")
    print(f"Applied and verified stock psyche overlay on {model} ({symbol_path}).")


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
        extract_psyche_overlay(dtbo_image, overlay)
        bases = extract_base_dtbs(dtb_collection, temp_path)
        for model in sorted(EXPECTED_BASE_MODELS):
            verify_one_base(model, bases[model], overlay, temp_path)

    print("Stock MIUI psyche DTBO overlay applies to all three Voyager Kona base DTBs.")
    print("Verified CPUFreq allowlists: LITTLE=17, GOLD=18, PRIME=21.")


if __name__ == "__main__":
    main()
