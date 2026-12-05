# Snapdragon Stock Tools — project inventory

Audit date: 2026-12-06  
Repository: `xppro75-coder/Snapdragon_Tools`  
Branch: `main`  
Workspace baseline commit: `71afe497b6dabb9b17855b0c79ce30dd97234fbe`

## 1. Repository inventory

The repository currently contains the legacy Snapdragon Tools 3.1 source tree and related device assets:

- `Snapdragon_Tools_3.1.zip` — legacy installer archive.
- `META-INF/com/google/android/updater-script` — legacy recovery installer script.
- `META-INF/com/google/android/aroma-config` — legacy AROMA configuration.
- `META-INF/com/google/android/update-binary` and `update-binary-installer`.
- `script/main.sh`, `script/common.sh`, `script/clean_up.sh`.
- Legacy DTB handlers: `dtb_MSM8953.sh`, `dtb_MSM8998.sh`, `dtb_SDM660.sh`.
- Packaged tools: `busybox`, `magiskboot`, `dtc`, `dtp`.
- Legacy profile files: `overclock.prop`, `restore.prop`, `sdm660.prop`.
- Device assets under `Project_Snapdragon_Tools/MI12X/`, including a kernel ZIP, AROMA source archives, and `dtbo.emmc.win`.

The repository tree was read from GitHub's recursive Git tree endpoint. The legacy source files listed above are present on `main`.

## 2. Critical audit findings in the legacy 3.1 source

### A/B and partition targeting

The legacy `updater-script` reads from:

```
/dev/block/bootdevice/by-name/boot
```

and writes back to the same unsuffixed `boot` path. It does not resolve the active slot. The English AROMA agreement explicitly tells A/B users to exit.

This is incompatible with the current Mi 12X workflow unless the partition resolver and all read/write paths are redesigned and validated. Do not flash this legacy installer as-is.

### Wrong platform selection for the target device

The legacy AROMA menu offers MSM8953, SDM660, MSM8998, and a generic mode. It does not provide a Snapdragon 870 / SM8250 / Xiaomi psyche profile.

### Wrong image target for the proven GPU workflow

The legacy installer unpacks and repacks `boot.img`. The verified Adreno 650 restore workflow for this project patched the active `vendor_boot_a` image. The old installer is therefore not a valid implementation of that workflow.

### Legacy display logic needs a clean re-audit

The legacy `common.sh` contains an old display-rate transformation and edits DTB properties in-place. Its assumptions and error handling must not be reused without validating the exact Mi 12X DTB/DTBO layout and panel properties.

## 3. Verified project baseline to preserve

The following is the current project baseline confirmed from the prior project conversation (2026-12-01):

- **Canonical latest working build:** `SDM_870_Stock_Tools_Psyche_1.0.5_BETA_no_144_final.zip`.
- Version: `1.0.5 BETA`; the 144 Hz diagnostic/menu item, its scripts, and related logic were removed. Keep the device's stock 60/90/120 Hz modes.
- Recorded SHA-256: `cbba769edbcae2489a46be305ea97795041745b0633b5caaa35a5d4db5d1f354`.
- The archive was reported structurally checked, but not TWRP-install tested at that time.
- Earlier device validation also confirmed the 1.0.5 GPU/DTBO line as the working baseline; the user explicitly said not to substitute 1.0.2.
- `1.0.2 BETA` is an earlier successful Adreno 650/vendor_boot milestone, not the current canonical project build.

The exact 1.0.5 ZIP was not present in the current GitHub tree, current Library search results, or this runtime's mounted `/mnt/data` files during the 2026-12-06 recovery attempt. The exact archive is required for byte-for-byte preservation and upload; do not reconstruct or rename a different build as 1.0.5.

## 4. Required engineering direction

Build forward from the verified 1.0.2 implementation, not from a rewrite of 3.1.

Planned shared image pipeline:

1. Detect the running slot and resolve the intended partition.
2. Resolve `boot`, `vendor_boot`, or `dtbo` explicitly; never assume a generic unsuffixed path.
3. Locate and validate the required MagiskBoot/DTC binaries.
4. Extract the source image to a clean workspace.
5. Apply only the selected patch operation.
6. Repack the image.
7. Re-extract the result and verify expected DTB/DTBO content and image structure.
8. Save an output artifact and report hashes.
9. Keep operations output-only unless an explicit write mode is selected.

For the current Mi 12X baseline, slot A is the installed/working slot. Do not introduce automatic slot switching or write to slot B as part of routine testing.

## 5. Work status

- [x] Confirm GitHub repository write access.
- [x] Create `ChatGPT_Workspace/README.md`.
- [x] Inspect the current recursive repository tree.
- [x] Read and audit the legacy installer, AROMA config, and shell entry points.
- [x] Record compatibility hazards and preservation rules.
- [ ] Import and hash the exact known-good 1.0.2 source/archive.
- [ ] Map the 1.0.2 file layout and dependencies.
- [ ] Create a regression checklist for output-only and write modes.
- [ ] Implement DTBO display work only after the 1.0.2 baseline is secured.

## 6. Safety rule

No legacy installer or newly generated image is considered device-ready merely because it builds. Every image change must pass static inspection, repack/re-extract verification, hash recording, and an explicit device-test decision.
