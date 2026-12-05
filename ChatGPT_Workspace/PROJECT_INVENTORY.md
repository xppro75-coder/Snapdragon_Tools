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

Both exact ZIPs were recovered, verified, and subsequently uploaded by the user to GitHub. Their GitHub file entries were fetched and their Git Blob SHA-1 values matched the locally verified original bytes. No archive contents were modified.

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

Both ZIPs are now committed under `ChatGPT_Workspace/` on `main`:
- `SDM_870_Stock_Tools_Psyche_1.0.5_BETA_no_144_final.zip` — 6,547,949 bytes; Git Blob SHA-1 `c6517f9742d37c618fba939715b82fc1f0ef01ea`.
- `SDM870_Stock_Tools_Glossy_iOS_v1.2.4.1_BETA_Updater_Fix.zip` — 6,120,047 bytes; Git Blob SHA-1 `6f096cfa8ee135cb9ce6064892549bbf97e4c370`.

Both Git Blob SHA-1 values were compared with the exact original ZIP bytes and matched. GitHub paths:
- `ChatGPT_Workspace/SDM_870_Stock_Tools_Psyche_1.0.5_BETA_no_144_final.zip`
- `ChatGPT_Workspace/SDM870_Stock_Tools_Glossy_iOS_v1.2.4.1_BETA_Updater_Fix.zip`

## 4. Engineering direction

- Use 1.0.5 BETA as the canonical module baseline.
- Treat Glossy iOS 1.2.4.1 BETA Updater Fix as the latest recovered theme/installer module.
- Preserve the existing proven GPU and DTBO mechanisms; do not rebuild from legacy 3.1.
- Keep the shared image pipeline slot-aware and output-only unless explicit write mode is selected.
- Current device workflow uses slot A; do not introduce routine slot switching or writes to slot B.

## 5. CPU / EPSS diagnostic kernel lab

A read-only EPSS diagnostic kernel project has been added under `ChatGPT_Workspace/CPU_EPSS_LAB/`.

- Base source: `liyafe1997/kernel_xiaomi_sm8250_mod`, commit `262e587588a28c250c8bb4cc11256840d3c67d8c`, matching the repository's existing `Kernel_MIUI_psyche_NoKernelSU_20260715_021211_anykernel3_262e5875.zip`.
- Verified source map: EPSS domain 0 LITTLE (`0x18591000`, CPU0–3), domain 1 BIG (`0x18592000`, CPU4–6), domain 2 PRIME (`0x18593000`, CPU7); frequency LUT `+0x100`, voltage LUT `+0x200`, PERF_STATE `+0x320`, row stride 4 bytes.
- The driver overlay logs raw frequency/voltage LUT words and decoded fields during probe. It does not write EPSS registers or alter CPUFreq behavior.
- `tools/parse_epss_dump.py` converts complete kernel logs into per-domain CSV and validates the raw-field decode. Unit tests use synthetic parser-only fixtures.
- `.github/workflows/build-epss-diagnostic-kernel.yml` builds the MIUI `psyche` diagnostic kernel and uploads the AnyKernel ZIP/build log as an Actions artifact. Build completion and device boot testing remain pending until the workflow runs and the artifact is inspected.

This is a diagnostic stage, not the final stock-frequency restoration module. The real three EPSS tables and subsequent policy-limit analysis are required before any frequency-table modification is designed.

## 6. Safety rule

A ZIP passing CRC/integrity checks is not equivalent to a successful TWRP install or device test. Keep those statuses distinct. Every image change still requires static inspection, repack/re-extract verification, hash recording, and an explicit device-test decision.
