#!/usr/bin/env python3
"""Add the psyche CPUFreq allowlist fragment to the stock MIUI DTBO profile.

Only profile index 11 (model xiaomi psyche) is modified. The other 28 FDT
payloads and all original metadata are retained byte-for-byte. The image stays
32 MiB and keeps its 29-entry Android DT table.
"""
from __future__ import annotations

import hashlib
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

MAGIC = 0xD7B7AB1E
EXPECTED_IMAGE_SIZE = 32 * 1024 * 1024
PROFILE_INDEX = 11
EXPECTED_MODEL = "Qualcomm Technologies, Inc. xiaomi psyche"
EXPECTED_FRAGMENTS = 136
NEW_FRAGMENT = 136

TABLES = {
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


def u64(data: bytes, offset: int) -> int:
    return struct.unpack_from(">Q", data, offset)[0]


def put_u32(data: bytearray, offset: int, value: int) -> None:
    struct.pack_into(">I", data, offset, value)


def run(args: list[str]) -> str:
    result = subprocess.run(args, text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE)
    if result.returncode:
        raise RuntimeError(
            f"Command failed ({result.returncode}): {' '.join(args)}\n"
            f"{result.stdout}\n{result.stderr}"
        )
    return result.stdout.strip()


def fdt_model(path: Path) -> str:
    return run(["fdtget", "-t", "s", str(path), "/", "model"])


def decompile(path: Path, output: Path) -> str:
    run(["dtc", "-I", "dtb", "-O", "dts", "-o", str(output), str(path)])
    return output.read_text()


def block_bounds(source: str, node: str) -> tuple[int, int]:
    match = re.search(rf"(?m)^\s*{re.escape(node)}\s*\{{", source)
    if not match:
        raise RuntimeError(f"Missing {node} node in decompiled DTBO")
    opening = source.find("{", match.start())
    depth = 0
    in_string = False
    escaped = False
    for pos in range(opening, len(source)):
        ch = source[pos]
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return opening, pos
    raise RuntimeError(f"Unterminated {node} node")


def add_fragment(source: str) -> str:
    fix_open, fix_close = block_bounds(source, "__fixups__")
    fix_block = source[fix_open:fix_close]
    if re.search(r"(?m)^\s*cpufreq_hw\s*=", fix_block):
        raise RuntimeError("cpufreq_hw fixup already exists; refusing duplicate")
    fix_indent_match = re.search(r"(?m)^(\s*)__fixups__", source)
    indent = (fix_indent_match.group(1) if fix_indent_match else "") + "\t"
    fix_line = f'{indent}cpufreq_hw = "/fragment@{NEW_FRAGMENT}:target:0";\n'
    source = source[:fix_close] + fix_line + source[fix_close:]

    if re.search(rf"(?m)^\s*fragment@{NEW_FRAGMENT}\s*\{{", source):
        raise RuntimeError(f"fragment@{NEW_FRAGMENT} already exists")

    rows = []
    for domain, frequencies in TABLES.items():
        cells = ", ".join(str(value) for value in frequencies)
        rows.append(f"\t\t\tqcom,cpufreq-table-{domain} = <{cells}>;")
    fragment = (
        f"\n\tfragment@{NEW_FRAGMENT} {{\n"
        "\t\ttarget = <0xffffffff>;\n"
        "\t\t__overlay__ {\n"
        + "\n".join(rows) + "\n"
        "\t\t};\n"
        "\t};\n"
    )
    root_close = source.rfind("};")
    if root_close < 0:
        raise RuntimeError("Could not locate root-node terminator")
    return source[:root_close] + fragment + source[root_close:]


def parse_table(data: bytes):
    if len(data) != EXPECTED_IMAGE_SIZE:
        raise RuntimeError(f"Stock DTBO must be 32 MiB, got {len(data)} bytes")
    if u32(data, 0) != MAGIC:
        raise RuntimeError("Input is not an Android DT table image")
    total_size, header_size, entry_size, count, entries_offset, page_size, version = (
        u32(data, i * 4) for i in range(1, 8)
    )
    if (header_size, entry_size, count, entries_offset, page_size) != (32, 32, 29, 32, 4096):
        raise RuntimeError(
            "Unexpected stock DTBO table layout: "
            f"header={header_size}, entry={entry_size}, count={count}, "
            f"entries={entries_offset}, page={page_size}"
        )
    if total_size > len(data) or entries_offset + count * entry_size > total_size:
        raise RuntimeError("DT table header points outside the image")
    entries = []
    for i in range(count):
        off = entries_offset + i * entry_size
        entries.append({
            "size": u32(data, off),
            "offset": u32(data, off + 4),
            "metadata": data[off + 8:off + entry_size],
        })
    if entries[0]["offset"] != entries_offset + count * entry_size:
        raise RuntimeError("Unexpected gap before first DTBO payload")
    for i in range(1, count):
        prev = entries[i - 1]
        if entries[i]["offset"] != prev["offset"] + prev["size"]:
            raise RuntimeError(f"Unexpected DTBO payload gap before entry {i}")
    last = entries[-1]
    table_end = last["offset"] + last["size"]
    if table_end != total_size:
        raise RuntimeError(
            f"Unexpected bytes after last DTBO payload: {table_end} != {total_size}"
        )

    # This backup is a complete AVB-wrapped DTBO partition. Preserve the
    # vbmeta/footer offsets and recompute the unsigned dtbo SHA-256 descriptor
    # plus both image-size fields when the DT table grows.
    footer_offset = len(data) - 64
    if data[footer_offset:footer_offset + 4] != b"AVBf":
        raise RuntimeError("Missing AVB footer at the end of stock DTBO partition")
    if u32(data, footer_offset + 4) != 1 or u32(data, footer_offset + 8) != 0:
        raise RuntimeError("Unexpected AVB footer version")
    original_image_size = struct.unpack_from(">Q", data, footer_offset + 12)[0]
    vbmeta_offset = struct.unpack_from(">Q", data, footer_offset + 20)[0]
    vbmeta_size = struct.unpack_from(">Q", data, footer_offset + 28)[0]
    if original_image_size != total_size:
        raise RuntimeError("AVB footer original_image_size does not match DT table")
    if vbmeta_offset < total_size or vbmeta_offset + vbmeta_size > footer_offset:
        raise RuntimeError("AVB footer points outside the stock DTBO image")
    if data[vbmeta_offset:vbmeta_offset + 4] != b"AVB0":
        raise RuntimeError("AVB footer does not point to a vbmeta image")
    if any(data[total_size:vbmeta_offset]):
        raise RuntimeError("Unexpected non-zero gap before vbmeta")

    auth_size = u64(data, vbmeta_offset + 12)
    aux_size = u64(data, vbmeta_offset + 20)
    algorithm = u32(data, vbmeta_offset + 28)
    hash_size = u64(data, vbmeta_offset + 40)
    signature_size = u64(data, vbmeta_offset + 56)
    public_key_size = u64(data, vbmeta_offset + 72)
    desc_offset = u64(data, vbmeta_offset + 96)
    desc_size = u64(data, vbmeta_offset + 104)
    if (algorithm, auth_size, hash_size, signature_size, public_key_size) != (0, 0, 0, 0, 0):
        raise RuntimeError(
            "Stock DTBO vbmeta is authenticated; refusing to alter it without "
            "the signing key"
        )
    if 256 + auth_size + aux_size != vbmeta_size:
        raise RuntimeError("Unexpected AVB vbmeta block geometry")
    if desc_offset + desc_size > aux_size:
        raise RuntimeError("AVB descriptor block exceeds auxiliary data")

    # The unsigned stock vbmeta contains a SHA-256 hash descriptor for dtbo.
    # Validate its current digest before changing the image.
    desc_start = vbmeta_offset + 256 + auth_size + desc_offset
    if u64(data, desc_start) != 2:
        raise RuntimeError("Expected AVB hash descriptor as first descriptor")
    if u64(data, desc_start + 8) != 184:
        raise RuntimeError("Unexpected AVB hash descriptor size")
    if u64(data, desc_start + 16) != total_size:
        raise RuntimeError("AVB hash descriptor image_size does not match DT table")
    hash_algorithm = data[desc_start + 24:desc_start + 56].split(b"\0", 1)[0]
    part_len, salt_len, digest_len, descriptor_flags = struct.unpack_from(
        ">4I", data, desc_start + 56
    )
    if (hash_algorithm, part_len, salt_len, digest_len, descriptor_flags) != (
        b"sha256", 4, 32, 32, 0
    ):
        raise RuntimeError("Unexpected stock DTBO AVB hash descriptor format")
    variable = desc_start + 132
    partition_name = data[variable:variable + part_len]
    salt = data[variable + part_len:variable + part_len + salt_len]
    digest_offset = variable + part_len + salt_len
    stored_digest = data[digest_offset:digest_offset + digest_len]
    if partition_name != b"dtbo":
        raise RuntimeError(f"Unexpected AVB partition name: {partition_name!r}")
    prefix_digest = hashlib.sha256(salt + data[:total_size]).digest()
    suffix_digest = hashlib.sha256(data[:total_size] + salt).digest()
    if stored_digest == prefix_digest:
        hash_mode = "salt-prefix"
    elif stored_digest == suffix_digest:
        hash_mode = "salt-suffix"
    else:
        raise RuntimeError("Original AVB SHA-256 descriptor does not match stock DTBO")

    if any(data[vbmeta_offset + vbmeta_size:footer_offset]):
        raise RuntimeError("Unexpected non-zero data between vbmeta and AVB footer")

    return (total_size, header_size, entry_size, count, entries_offset,
            page_size, version, entries, vbmeta_offset, vbmeta_size,
            footer_offset, desc_start, digest_offset, salt, hash_mode)


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit("usage: patch-stock-miui-dtbo.py INPUT.emmc.win OUTPUT.img")
    source_path, output_path = map(Path, sys.argv[1:])
    original = source_path.read_bytes()
    (total_size, header_size, entry_size, count, entries_offset, page_size,
     version, entries, vbmeta_offset, vbmeta_size, footer_offset,
     hash_desc_start, digest_offset, avb_salt, hash_mode) = parse_table(original)

    target = entries[PROFILE_INDEX]
    start = target["offset"]
    end = start + target["size"]
    with tempfile.TemporaryDirectory(prefix="psyche-dtbo-") as temp:
        temp_path = Path(temp)
        original_profile = temp_path / "psyche-original.dtbo"
        dts_path = temp_path / "psyche.dts"
        modified_profile = temp_path / "psyche-modified.dtbo"
        original_profile.write_bytes(original[start:end])

        model = fdt_model(original_profile)
        if model != EXPECTED_MODEL:
            raise RuntimeError(
                f"DTBO entry {PROFILE_INDEX} is not psyche: {model!r}"
            )
        original_dts = decompile(original_profile, dts_path)
        original_fragment_names = set(re.findall(
            r"(?m)^\s*(fragment@\d+)\s*\{", original_dts
        ))
        original_fragment_count = len(original_fragment_names)
        if original_fragment_count != EXPECTED_FRAGMENTS:
            raise RuntimeError(
                f"Expected {EXPECTED_FRAGMENTS} original fragments, "
                f"found {original_fragment_count}"
            )

        modified_dts = add_fragment(original_dts)
        dts_path.write_text(modified_dts)
        try:
            run(["dtc", "-I", "dts", "-O", "dtb", "-o",
                 str(modified_profile), str(dts_path)])
        except RuntimeError:
            # Print the exact generated DTS context so syntax failures are
            # actionable in CI rather than reporting only a temporary path.
            generated = dts_path.read_text().splitlines()
            for line_no in range(1, len(generated) + 1):
                pass
            print("Generated DTS tail (last 40 lines):", file=sys.stderr)
            for line_no, line in enumerate(generated[-40:], start=max(1, len(generated) - 39)):
                print(f"{line_no}: {line}", file=sys.stderr)
            raise

        if fdt_model(modified_profile) != EXPECTED_MODEL:
            raise RuntimeError("Modified profile model changed")
        final_dts = decompile(modified_profile, temp_path / "final.dts")
        final_fragment_names = set(re.findall(
            r"(?m)^\s*(fragment@\d+)\s*\{", final_dts
        ))
        final_fragment_count = len(final_fragment_names)
        if final_fragment_names != original_fragment_names | {f"fragment@{NEW_FRAGMENT}"}:
            raise RuntimeError("An original fragment was changed or removed")
        if final_fragment_count != EXPECTED_FRAGMENTS + 1:
            raise RuntimeError(
                f"Expected {EXPECTED_FRAGMENTS + 1} fragments after patch, "
                f"found {final_fragment_count}"
            )
        fixup = run(["fdtget", "-t", "s", str(modified_profile),
                     "/__fixups__", "cpufreq_hw"])
        if fixup != f"/fragment@{NEW_FRAGMENT}:target:0":
            raise RuntimeError(f"Unexpected cpufreq_hw fixup: {fixup!r}")
        target_cell = run(["fdtget", "-t", "x", str(modified_profile),
                           f"/fragment@{NEW_FRAGMENT}", "target"])
        if target_cell.lower() != "ffffffff":
            raise RuntimeError(f"Unexpected fragment target cell: {target_cell}")
        for domain, expected in TABLES.items():
            raw = run(["fdtget", "-t", "x", str(modified_profile),
                       f"/fragment@{NEW_FRAGMENT}/__overlay__",
                       f"qcom,cpufreq-table-{domain}"])
            actual = [int(value, 16) for value in raw.split()]
            if actual != expected:
                raise RuntimeError(f"Domain {domain} table readback mismatch")

        new_profile = modified_profile.read_bytes()

    if new_profile == original[start:end]:
        raise RuntimeError("DTBO profile did not change")

    payloads = [
        original[e["offset"]:e["offset"] + e["size"]]
        for e in entries
    ]
    payloads[PROFILE_INDEX] = new_profile

    output = bytearray(original[:entries_offset + count * entry_size])
    cursor = entries_offset + count * entry_size
    new_entries = []
    for i, payload in enumerate(payloads):
        entry_off = entries_offset + i * entry_size
        put_u32(output, entry_off, len(payload))
        put_u32(output, entry_off + 4, cursor)
        output.extend(payload)
        new_entries.append({"size": len(payload), "offset": cursor})
        cursor += len(payload)
    new_total_size = len(output)
    if new_total_size > vbmeta_offset:
        raise RuntimeError(
            f"Modified DTBO overlaps AVB vbmeta: {new_total_size} > {vbmeta_offset}"
        )
    put_u32(output, 4, new_total_size)
    # Keep vbmeta and the AVB footer at their original absolute offsets.
    output.extend(b"\0" * (vbmeta_offset - len(output)))
    output.extend(original[vbmeta_offset:])
    if len(output) != EXPECTED_IMAGE_SIZE:
        raise RuntimeError("Rebuilt DTBO partition size changed unexpectedly")
    footer_out = len(output) - 64
    struct.pack_into(">Q", output, footer_out + 12, new_total_size)
    struct.pack_into(">Q", output, hash_desc_start + 16, new_total_size)
    image_digest_input = bytes(output[:new_total_size])
    if hash_mode == "salt-prefix":
        new_digest = hashlib.sha256(avb_salt + image_digest_input).digest()
    else:
        new_digest = hashlib.sha256(image_digest_input + avb_salt).digest()
    output[digest_offset:digest_offset + 32] = new_digest

    rebuilt = bytes(output)
    # Full table checks: only the psyche payload changes; all other FDT
    # payloads, vbmeta bytes, and the AVB footer remain byte-identical except
    # for the footer's original_image_size field.
    for i, entry in enumerate(entries):
        if i == PROFILE_INDEX:
            continue
        begin = new_entries[i]["offset"]
        size = new_entries[i]["size"]
        if rebuilt[begin:begin + size] != original[entry["offset"]:entry["offset"] + entry["size"]]:
            raise RuntimeError(f"Non-psyche DTBO payload {i} changed")
    # Preserve AVB geometry and all vbmeta fields except the hash descriptor's
    # image_size/digest; the stock vbmeta uses algorithm NONE (no signature).
    if rebuilt[vbmeta_offset:hash_desc_start + 16] != original[vbmeta_offset:hash_desc_start + 16]:
        raise RuntimeError("AVB vbmeta header/hash descriptor header changed unexpectedly")
    if rebuilt[hash_desc_start + 24:digest_offset] != original[hash_desc_start + 24:digest_offset]:
        raise RuntimeError("AVB hash descriptor metadata changed unexpectedly")
    if rebuilt[digest_offset + 32:vbmeta_offset + vbmeta_size] != original[digest_offset + 32:vbmeta_offset + vbmeta_size]:
        raise RuntimeError("AVB vbmeta data after the hash descriptor changed")
    if rebuilt[footer_offset:footer_offset + 12] != original[footer_offset:footer_offset + 12]:
        raise RuntimeError("AVB footer header changed unexpectedly")
    if rebuilt[footer_offset + 20:] != original[footer_offset + 20:]:
        raise RuntimeError("AVB footer fields other than original_image_size changed")
    if struct.unpack_from(">Q", rebuilt, footer_offset + 12)[0] != new_total_size:
        raise RuntimeError("AVB footer original_image_size failed readback")
    # Re-parse the finished image and verify table geometry and metadata.
    (check_total, _, _, check_count, _, _, _, check_entries, check_vbmeta,
     check_vbmeta_size, check_footer, check_desc, check_digest, check_salt,
     check_mode) = parse_table(rebuilt)
    if (check_vbmeta, check_vbmeta_size, check_footer, check_desc,
        check_digest, check_salt, check_mode) != (
        vbmeta_offset, vbmeta_size, footer_offset, hash_desc_start,
        digest_offset, avb_salt, hash_mode
    ):
        raise RuntimeError("AVB metadata offsets changed unexpectedly")
    if check_total != new_total_size or check_count != count:
        raise RuntimeError("Rebuilt DT table header failed readback")
    for i, entry in enumerate(entries):
        table_off = entries_offset + i * entry_size
        if rebuilt[table_off + 8:table_off + entry_size] != entry["metadata"]:
            raise RuntimeError(f"DT table metadata changed for profile {i}")
        if (check_entries[i]["size"], check_entries[i]["offset"]) != (
            new_entries[i]["size"], new_entries[i]["offset"]
        ):
            raise RuntimeError(f"DT table entry {i} failed readback")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(rebuilt)
    print(f"DTBO input SHA256: {hashlib.sha256(original).hexdigest()}")
    print(f"DTBO output SHA256: {hashlib.sha256(rebuilt).hexdigest()}")
    print(f"Profiles preserved: {count}")
    print(f"Modified profile: {PROFILE_INDEX} ({EXPECTED_MODEL})")
    print(f"Original fragments retained: {EXPECTED_FRAGMENTS}")
    print(f"New fragment: fragment@{NEW_FRAGMENT}")
    print("CPUFreq OPP counts: LITTLE=17 GOLD=18 PRIME=21")
    print(f"Original table total_size: {total_size}")
    print(f"Modified table total_size: {new_total_size}")
    print(f"AVB vbmeta offset preserved: {vbmeta_offset}")
    print(f"AVB vbmeta size preserved: {vbmeta_size}")
    print(f"AVB footer original_image_size updated: {new_total_size}")
    print(f"AVB SHA-256 descriptor recomputed ({hash_mode})")
    print("AVB vbmeta algorithm: NONE (no auth block/signature)")
    print(f"Image size: {len(rebuilt)} bytes")


if __name__ == "__main__":
    main()
