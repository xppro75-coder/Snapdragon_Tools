#!/usr/bin/env python3
"""Prepare Voyager's MIUI build hook to install the patched stock psyche DTBO."""
from pathlib import Path
import re
import shutil
import sys

if len(sys.argv) != 4:
    raise SystemExit(
        "usage: prepare-psyche-miui-build.py VOYAGER_ROOT STOCK_DTBO RECIPE_ROOT"
    )

voyager_root, stock_dtbo, recipe_root = map(Path, sys.argv[1:])
stock_dtbo = stock_dtbo.resolve()
recipe_root = recipe_root.resolve()
hook = voyager_root / "build_config/patch_MIUI.sh"
prebuilt_dir = voyager_root / "build_config/prebuilts"
prebuilt = prebuilt_dir / "dtbo.img"

if not hook.is_file():
    raise SystemExit(f"Missing Voyager MIUI hook: {hook}")
hardener = recipe_root / "kernel-build/voyager-psyche/0005-harden-psyche-anykernel.py"
if not hardener.is_file():
    raise SystemExit(f"Missing psyche AnyKernel hardener: {hardener}")
if not stock_dtbo.is_file() or stock_dtbo.stat().st_size != 32 * 1024 * 1024:
    raise SystemExit("Patched stock DTBO is missing or is not exactly 32 MiB")

source = hook.read_text()
old_condition = "if [[ $DEVICE == lmi ]]; then"
new_condition = "if [[ $DEVICE == lmi || $DEVICE == psyche ]]; then"
if source.count(old_condition) != 1:
    raise SystemExit("Unexpected use_prebuilt_dtbo() condition; refusing blind edit")
source = source.replace(old_condition, new_condition, 1)

copy_pattern = re.compile(
    r"(?m)^(\s*)cp build_config/prebuilts/dtbo\.img anykernel/kernels/\$OS$"
)
matches = list(copy_pattern.finditer(source))
if len(matches) != 1:
    raise SystemExit(
        f"Expected one prebuilt DTBO copy hook, found {len(matches)}"
    )
match = matches[0]
indent = match.group(1)
inject = (
    indent
    + 'test "$(git -C anykernel rev-parse HEAD)" = "ee76c74567bb220a829c214ade41625d365cf103" || { echo "Unexpected AnyKernel3 revision"; exit 1; }'
    + "\n"
    + match.group(0)
    + "\n"
    + indent
    + 'python3 "$GITHUB_WORKSPACE/kernel-build/voyager-psyche/0005-harden-psyche-anykernel.py" anykernel/anykernel.sh'
    + "\\n"
    + indent
    + "mkdir -p anykernel/out"
)
source = source[:match.start()] + inject + source[match.end():]

if "DEVICE == lmi || $DEVICE == psyche" not in source:
    raise SystemExit("psyche PREBUILT_DTBO selector was not installed")
if source.count("0005-harden-psyche-anykernel.py") != 1:
    raise SystemExit("AnyKernel hardening hook was not installed exactly once")
if source.count("mkdir -p anykernel/out") != 1:
    raise SystemExit("AnyKernel output directory setup was not installed exactly once")

prebuilt_dir.mkdir(parents=True, exist_ok=True)
shutil.copyfile(stock_dtbo, prebuilt)
hook.write_text(source)

if prebuilt.stat().st_size != 32 * 1024 * 1024:
    raise SystemExit("Copied prebuilt DTBO size verification failed")
print("Voyager MIUI hook prepared for psyche.")
print(f"Stock MIUI DTBO staged: {prebuilt} ({prebuilt.stat().st_size} bytes)")
print("PREBUILT_DTBO enabled for psyche; pinned AnyKernel3 revision and hardening run before ZIP creation.")
