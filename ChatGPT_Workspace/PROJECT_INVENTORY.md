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

A read-only EPSS diagnostic kernel project is under `ChatGPT_Workspace/CPU_EPSS_LAB/`.

### 5.1 Exact source and device-tree cross-check

- Build source: `liyafe1997/kernel_xiaomi_sm8250_mod`, pinned commit `262e587588a28c250c8bb4cc11256840d3c67d8c`.
- This is the source revision named by the existing MIUI kernel ZIP in `Project_Snapdragon_Tools/MI12X/Kernel_MIUI_psyche_NoKernelSU_20260715_021211_anykernel3_262e5875.zip` (22,132,904 bytes).
- Cross-checked against Xiaomi's original `MiCode/Xiaomi_Kernel_OpenSource` and `MiCode/kernel_devicetree` branches `psyche-r-oss` and `munch-s-oss`: the Kona CPUFreq hardware block and CPU-to-domain mapping are identical. A public Munch/PitchKernel release reports its 2.8416 GHz PRIME ceiling as hardware-enforced by `qcom_cpufreq_hw_read_lut`; do not copy that Munch ceiling to the Mi 12X, whose saved table reaches 3.1872 GHz.
- Domain map: 0 LITTLE CPU0–3 at `0x18591000`; 1 BIG CPU4–6 at `0x18592000`; 2 PRIME CPU7 at `0x18593000`. Frequency LUT `+0x100`, voltage LUT `+0x200`, PERF_STATE `+0x320`, row stride 4 bytes.
- DTS sets `max_cores=4` for all domains. The qcom driver reads the hardware LUT and registers OPPs; no static frequency arrays are supplied in this DTS.

### 5.2 Saved Linux CPUFreq baseline

Reference CSV: `ChatGPT_Workspace/CPU_EPSS_LAB/reference/observed_cpufreq_opp_baseline.csv`.

The saved device logs already show all expected stock OPPs registered by Linux: 56 rows total — 17 LITTLE, 18 BIG, 21 PRIME.

- LITTLE / policy0: max `1,804,800 kHz`.
- BIG / policy4: max `2,419,200 kHz`.
- PRIME / policy7: max `3,187,200 kHz`.

The lower `scaling_max_freq` values are policy caps, not missing OPPs. One snapshot showed BIG 1,862,400 and PRIME 1,977,600; another showed BIG 1,670,400 and PRIME 1,632,000.

### 5.3 Thermal / userspace limit finding

In the second snapshot, `thermal-cpufreq-4` was at state 8/17 and `thermal-cpufreq-7` at 13/20. The pinned `drivers/thermal/cpu_cooling.c` maps ascending frequency tables with `index = max_level - state`:
- BIG: `17 - 8 = 9` → table row 9 = `1,670,400 kHz`.
- PRIME: `20 - 13 = 7` → table row 7 = `1,632,000 kHz`.

This exactly matches the observed policy maxima. The cooling device is the immediate mechanism, but the request source is not yet known: `cur_state` is writable, `cur_state_store()` sets `sysfs_cur_state_req`, and `thermal_cdev_update()` combines that userspace request with thermal-zone targets. A thermal daemon or tuning app can therefore request cooling directly. The original Xiaomi DTS has a 95°C pop-mem-step trip, while a separate sysfs snapshot showed 47.5°C; runtime trip values must be captured together with cdev states before assigning the request to a specific zone.

FKM's Battery/Power Saving profile explicitly lowers CPU frequencies. Disable that profile during the baseline capture; do not confuse its profile cap with the hardware OPP table.

The pinned qcom-cpufreq-hw source also applies a DCVSH limit: limits_mitigation_notify() reads REG_DOMAIN_STATE at 0x020 and calls sched_update_cpu_freq_min_max(); kernel/sched/walt.c updates thermal_cap_cpu and cluster->max_mitigated_freq. This is a transient WALT scheduler-capacity cap: the poll keeps it until the current frequency reaches the domain-state target, then restores the scheduler limit to cpuinfo_max_freq and re-enables the IRQ. It is not necessarily the persistent policy max. The collector reads dcvsh_freq_limit for CPU0/4/7; the final restorer must skip while this value is below cpuinfo_max_freq.

### 5.4 Full raw EPSS diagnostic kernel

- Overlay: `overlays/drivers/cpufreq/qcom-cpufreq-hw.c`.
- It performs a separate read-only pre-pass over every `lut_max_entries` row before the normal parser can stop at a duplicate frequency. It logs `EPSS_RAW` for every row in each domain, including rows after the driver's terminator. No EPSS register writes, synthetic OPPs, or voltage changes.
- Parser: `tools/parse_epss_dump.py`; unit tests: `tests/test_epss_parser.py`. It independently decodes raw frequency and voltage words, requires 40 rows/domain by default, and compares the raw frequency set against `reference/expected-stock-frequencies.json`.
- Baselines: `reference/expected-stock-frequencies.json` and `reference/observed_cpufreq_opp_baseline.csv`; detailed captured cdev/policy mapping: `reference/thermal_policy_snapshot.md`.
- Device collector: `tools/collect_cpufreq_state.sh`; records normal/boost OPP lists, policy caps, cooling-device states, thermal-zone trip points and cdev links, Android thermal service, power mode and relevant process list; it also samples scaling_cur_freq/scaling_max_freq/dcvsh_freq_limit 50 times at 200 ms intervals.
- Workflow: `.github/workflows/build-epss-diagnostic-kernel.yml`; MIUI-only build against the pinned source and Proton Clang 20210522.
- Installer hardening: device check enabled and allowlist restricted to exactly `device.name1=psyche`; `block=boot`, `is_slot_device=auto`, `flash_boot`; no DTBO or vendor_boot flashing. On the user's current slot A setup, it targets active `boot_a` without switching slots.
- Current correct full-raw build candidate: GitHub Actions run **#8**, ID `47578786242`. Parser tests, pinned source checkout and overlay assertions have passed; toolchain installation/build are in progress.
- Do not flash earlier artifacts: run #5 has the unshifted raw voltage-corner log field; run #6 has the corrected raw field but inherited the AnyKernel multi-device allowlist; run #7 failed during an interim workflow edit. Run #8 is the first candidate with both the corrected raw decode and psyche-only installer guard.
- The legacy `cpu-epss-probe` branch contains the earlier probe workflow/patch and research; its old patch also has the unshifted voltage-corner field. Its findings were copied into this main-branch lab; keep that branch as historical reference, not as the current install candidate.

### 5.5 Decision gate for the final module

Do not rewrite the EPSS OPP table: the saved sysfs lists already contain the full stock maxima. First collect all raw EPSS rows and one synchronized runtime snapshot with FKM power-saving disabled. The eventual module, if needed, should only restore a nonthermal userspace policy cap after all relevant cooling requests are clear; it must never force frequencies above an active thermal cooling state or disable thermal protection.

## 6. Safety rule

A ZIP passing CRC/integrity checks is not equivalent to a successful TWRP install or device test. Keep those statuses distinct. Every image change still requires static inspection, repack/re-extract verification, hash recording, and an explicit device-test decision.
