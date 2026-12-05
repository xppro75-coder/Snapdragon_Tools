# Snapdragon Stock Tools — project inventory

Audit date: 2026-12-06  
Repository: `xppro75-coder/Snapdragon_Tools`  
Branch: `main`

## 1. Repository inventory

The repository contains the legacy Snapdragon Tools 3.1 source tree and device assets, plus this workspace. The legacy 3.1 installer is not a safe baseline for Mi 12X/SM8250; see the compatibility findings below.

## 2. Legacy 3.1 compatibility findings

- Its updater reads/writes the unsuffixed `/dev/block/bootdevice/by-name/boot`, without active-slot resolution.
- Its AROMA agreement tells A/B users to exit.
- Its SoC menu does not include SM8250 / Snapdragon 870 / psyche.
- It patches `boot.img`, whereas the proven Adreno 650 workflow targeted active `vendor_boot_a`.
- Its legacy display logic must not be reused without a fresh DTB/DTBO audit.

Do not flash the legacy 3.1 installer as-is.

## 3. Canonical project modules recovered and verified (2026-12-06)

Both exact ZIPs were recovered from the user's ChatGPT Library and materialized as original bytes in the working environment. No archive contents were modified.

### 3.1 Stock tools 1.0.5 BETA — canonical base

- File: `SDM_870_Stock_Tools_Psyche_1.0.5_BETA_no_144_final.zip`
- Size: 6,547,949 bytes
- SHA-256: `cbba769edbcae2489a46be305ea97795041745b0633b5caaa35a5d4db5d1f354`
- ZIP integrity: passed (`unzip -t`, no compressed-data errors).
- Text scan: no 144 Hz / 144000-related strings found in the inspected text/config/script files.
- Preserve stock 60/90/120 Hz behavior.
- This is the canonical forward baseline. Do not replace it with 1.0.2.

### 3.2 Glossy iOS theme module 1.2.4.1 BETA Updater Fix

- File: `SDM870_Stock_Tools_Glossy_iOS_v1.2.4.1_BETA_Updater_Fix.zip`
- Size: 6,120,047 bytes
- SHA-256: `1b25333ec093becfa2eeca6bf7ab4c292c2d784be4b2623ed5b442bc5082865b`
- ZIP integrity: passed (`unzip -t`, no compressed-data errors).
- Archive contains 179 entries and includes `META-INF/com/google/android/aroma/themes/snapdragonglossyios/`.
- README identifies the included manager as AROMA-Next Manager 1.2.2 BETA; archive filename is retained exactly as supplied.

### 3.3 GitHub transfer status

The two ZIPs are verified and present in the current working environment at:
- `/mnt/data/snapdragon_import/SDM_870_Stock_Tools_Psyche_1.0.5_BETA_no_144_final.zip`
- `/mnt/data/snapdragon_import/SDM870_Stock_Tools_Glossy_iOS_v1.2.4.1_BETA_Updater_Fix.zip`

They have **not yet been committed to this GitHub repository**. The available GitHub connector exposes blob creation as a text/base64 string input but provides no local-file/path upload handoff. Do not claim the binary ZIPs are in GitHub until their exact bytes are uploaded and fetched back for verification.

## 4. Engineering direction

- Use 1.0.5 BETA as the canonical module baseline.
- Treat Glossy iOS 1.2.4.1 BETA Updater Fix as the latest recovered theme/installer module.
- Preserve the existing proven GPU and DTBO mechanisms; do not rebuild from legacy 3.1.
- Keep the shared image pipeline slot-aware and output-only unless explicit write mode is selected.
- Current device workflow uses slot A; do not introduce routine slot switching or writes to slot B.

## 5. Safety rule

A ZIP passing CRC/integrity checks is not equivalent to a successful TWRP install or device test. Keep those statuses distinct. Every image change still requires static inspection, repack/re-extract verification, hash recording, and an explicit device-test decision.
