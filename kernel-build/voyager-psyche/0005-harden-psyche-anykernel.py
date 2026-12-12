#!/usr/bin/env python3
"""Harden the upstream Voyager AnyKernel3 installer for psyche MIUI only.

The existing AnyKernel3 split_boot/flash_boot/flash_dtbo implementation is
preserved, with the psyche DTB explicitly injected after split_boot. Device and
ROM checks are restricted to psyche MIUI; vendor_boot remains untouched.
"""
from pathlib import Path
import re
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: harden-psyche-anykernel.py PATH/anykernel.sh")

path = Path(sys.argv[1])
source = path.read_text()

required = [
    "do.devicecheck=0",
    "device.name1=alioth",
    "block=boot;",
    "is_slot_device=auto;",
    "split_boot;",
    "flash_boot;",
    "flash_dtbo;",
    "split_boot;\n\nflash_boot;\nflash_dtbo;",
]
for item in required:
    if item not in source:
        raise SystemExit(f"Unexpected AnyKernel3 source; missing {item!r}")

source = source.replace("do.devicecheck=0", "do.devicecheck=1", 1)
source = source.replace(
    "split_boot;\n\nflash_boot;\nflash_dtbo;",
    """split_boot;
if [ -f "$home/dtb" ]; then
    cp -f "$home/dtb" "$split_img/dtb" || abort "Failed to inject psyche DTB. Aborting...";
    ui_print "  -> psyche DTB injected into boot image.";
else
    abort "Missing psyche DTB payload. Aborting...";
fi

flash_boot;
flash_dtbo;""",
    1,
)
source = re.sub(r"(?m)^device\.name\d+=.*\n", "", source)
source = source.replace(
    "do.cleanuponabort=0\n",
    "do.cleanuponabort=0\ndevice.name1=psyche\n",
    1,
)

pattern = re.compile(
    r"(?s)userflavor=.*?\n\n## AnyKernel boot install"
)
replacement = '''miui_fingerprint="$(getprop ro.vendor.build.fingerprint)";
if [ -z "$miui_fingerprint" ]; then
    miui_fingerprint="$(getprop ro.system.build.fingerprint)";
fi;
if [ -z "$miui_fingerprint" ]; then
    miui_fingerprint="$(file_getprop /vendor/build.prop "ro.vendor.build.fingerprint")";
fi;
if [ -z "$miui_fingerprint" ]; then
    miui_fingerprint="$(file_getprop /system/vendor/build.prop "ro.vendor.build.fingerprint")";
fi;
miui_incremental="$(getprop ro.vendor.build.version.incremental)";
if [ -z "$miui_incremental" ]; then
    miui_incremental="$(getprop ro.system.build.version.incremental)";
fi;
if [ -z "$miui_incremental" ]; then
    miui_incremental="$(file_getprop /vendor/build.prop "ro.vendor.build.version.incremental")";
fi;
if [ -z "$miui_incremental" ]; then
    miui_incremental="$(file_getprop /system/build.prop "ro.build.version.incremental")";
fi;
case "$miui_fingerprint" in
    Xiaomi/psyche/psyche:*:user/release-keys) ;;
    *)
        ui_print "  -> Xiaomi psyche stock MIUI fingerprint was not detected. Aborting...";
        exit 1;
        ;;
esac;
case "$miui_incremental" in
    V[0-9]*)
        ui_print "  -> MIUI firmware $miui_incremental detected from $miui_fingerprint";
        ;;
    *)
        ui_print "  -> MIUI firmware version was not detected. Aborting...";
        exit 1;
        ;;
esac;
os="miui"; os_string="MIUI ROM";
ui_print "  -> $os_string is detected!";
if [ -f $home/kernels/$os/Image ] && [ -f $home/kernels/$os/dtb ] && [ -f $home/kernels/$os/dtbo.img ]; then
    mv $home/kernels/$os/Image $home/Image;
    mv $home/kernels/$os/dtb $home/dtb;
    mv $home/kernels/$os/dtbo.img $home/dtbo.img;
else
    ui_print "  -> There is no complete MIUI kernel payload in this zip! Aborting...";
    exit 1;
fi;

## AnyKernel boot install'''
source, replacements = pattern.subn(replacement, source, count=1)
if replacements != 1:
    raise SystemExit(f"Expected one ROM-selection block, replaced {replacements}")

if source.count("device.name1=psyche") != 1:
    raise SystemExit("psyche device allowlist was not installed exactly once")
if re.search(r"(?m)^device\.name\d+=(?!psyche$)", source):
    raise SystemExit("Unexpected device remains in AnyKernel allowlist")
if "do.devicecheck=1" not in source:
    raise SystemExit("AnyKernel device check is not enabled")
if "block=boot;" not in source or "is_slot_device=auto;" not in source:
    raise SystemExit("Boot partition/slot behavior changed unexpectedly")
if "split_boot;" not in source or "flash_boot;" not in source or "flash_dtbo;" not in source:
    raise SystemExit("Original AnyKernel install sequence changed")
if 'cp -f "$home/dtb" "$split_img/dtb"' not in source:
    raise SystemExit("DTB replacement after split_boot was not installed")
if re.search(r"(?m)^\s*(block=vendor_boot|flash_generic vendor_boot|flash_vendor_boot)", source):
    raise SystemExit("Unexpected vendor_boot write path found")

path.write_text(source)
print("AnyKernel3 hardened: device=psyche, ROM=MIUI, boot+DTBO only.")
