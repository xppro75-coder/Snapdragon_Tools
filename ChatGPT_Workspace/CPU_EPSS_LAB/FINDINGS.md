# EPSS findings and implementation constraints

Audit date: 2026-12-06  
Target: Xiaomi Mi 12X / `psyche` / SM8250 / Snapdragon 870  
Kernel baseline: archived Mi 12X EPSS diagnostic capture; not an active kernel source or build target.

## 1. What the device tree actually provides

The SM8250 Kona DTS in the pinned kernel source declares three EPSS register windows:
- domain 0: `0x18591000`
- domain 1: `0x18592000`
- domain 2: `0x18593000`

The Xiaomi `psyche` DTS includes the common Xiaomi SM8250 definitions. The EPSS node uses `qcom,lut-row-size = <4>` and a three-domain register mapping. CPU nodes identify the domain through `qcom,freq-domain`.

The DTS does not provide a CPU frequency array for this EPSS driver. The frequency rows are read from the live hardware LUT at boot.

## 2. What the pinned Linux driver does

In `drivers/cpufreq/qcom-cpufreq-hw.c`:
- `REG_FREQ_LUT_TABLE` is at offset `0x100`.
- `REG_VOLT_LUT_TABLE` is at offset `0x200`.
- `REG_PERF_STATE` is at offset `0x320`.
- `qcom_cpufreq_hw_read_lut()` reads frequency and voltage words in 4-byte rows.
- It decodes the frequency from `src`, `lval`, and the clock rates, and decodes voltage/corner data from the voltage word.
- It calls `dev_pm_opp_add()` for each CPU in the frequency domain.
- CPUFreq's `target_index` and `fast_switch` paths write the selected row index to the performance-state register.

Consequences:
1. The physical LUT row index is part of the hardware contract.
2. A future CPUFreq table filter must not compact or reorder rows.
3. The CPUFreq frequency table and OPP table must remain consistent.
4. A table-only edit cannot create a new hardware clock rate if no corresponding EPSS row exists.
5. No code in this diagnostic patch writes to the EPSS LUT windows.

## 3. Review of the Danny Lin DT allowlist patch

The known patch adds `qcom,cpufreq-table-N` properties and checks whether a decoded hardware frequency is present in the allowlist. This is a *row filter*, not a hardware LUT reprogramming mechanism.

The patch's visible diff also leaves the existing `dev_pm_opp_add()` call after the filter branch. For a row marked `CPUFREQ_ENTRY_INVALID`, that can attempt to register an invalid frequency as an OPP. Do not transplant that patch unchanged. A corrected implementation must:
- preserve every hardware row index;
- mark disallowed CPUFreq entries invalid in place;
- skip OPP registration for disallowed rows;
- retain the original voltage/corner for every accepted hardware row;
- preserve the existing core-count/thermal special-row behavior;
- validate that every exposed CPUFreq entry has a matching OPP and valid hardware index.

## 4. Why the first test kernel is read-only

We do not yet have the exact raw 32-bit frequency and voltage words from all three Mi 12X EPSS domains in the project evidence. The existing sysfs lists provide the 56 decoded frequency values, but not the raw row words or voltage corners.

The read-only patch in `patches/0001-epss-read-only-lut-dump.patch` adds one `EPSS_RAW` log line per row read by the existing driver. It records:
- domain and row index;
- raw frequency and voltage words;
- decoded `src`, `lval`, core count;
- decoded frequency in kHz;
- decoded voltage in microvolts and voltage-corner field.

It does not change the driver's OPP logic, CPUFreq table, performance-state selection, or EPSS LUT.

## 5. Future implementation gate

Do not build a writable frequency-table module until the diagnostic dump has been boot-tested and all three domains have been decoded and reconciled against the 56 known `scaling_available_frequencies` values.

Any future module must first prove a safe, supported method for changing the actual EPSS frequency plan. A DT allowlist can restrict which existing rows Linux exposes; it cannot raise or invent hardware frequencies. The origin and programming stage of the live LUT must be established before considering firmware-level changes.

Forbidden in this project until independently proven safe:
- fabricated OPP rows or voltage values;
- writing guessed values to EPSS `+0x100`, `+0x200`, or other MMIO offsets;
- reordering/compacting the frequency table;
- flashing a diagnostic build without a separate device-test approval.

## 6. Existing 1.0.6 Alpha evidence and complete raw-dump patch

The Library copy of `SDM_870_Stock_Tools_Psyche_CPU_EPSS_1.0.6_ALPHA.zip` contains a read-only report that independently confirms:
- LITTLE: 17 available frequencies;
- GOLD: 18 available frequencies;
- PRIME: 21 available frequencies;
- all three published sysfs tables match the saved 56-step baseline.

That report explicitly says `raw_epss_kernel_rows=NOT_EXPOSED` and `epss_raw_row_mapping=NOT_VERIFIED`. It is therefore a table-baseline confirmation, not a raw LUT capture.

The Library also contains `epss_lut_full_raw_dump.patch`. Its important design is a separate read-only pass over every `lut_max_entries` entry before the normal parser, so the duplicate-frequency terminator cannot hide tail rows. The current branch adapts that approach to the pinned kernel commit and labels each dump by its representative CPU (CPU0/LITTLE, CPU4/GOLD, CPU7/PRIME), which maps unambiguously to the three domains.

The driver uses a 4-byte stride from `qcom,lut-row-size = <4>`; each loop index is one 32-bit frequency word paired with one 32-bit voltage word. The probe logs every index separately, rather than grouping or skipping entries.

## 7. Firmware and cross-device investigation

### Mi 12X firmware dump currently available

The recovered firmware archives contain:
- `xbl_a.img` (8 MiB), `xbl_config_a.img` (about 8 MiB), `devcfg_a.img` (256 KiB);
- AOP, HYP, TZ, ABL, imagefv, QUPFW, multi-image and limits partitions.

The extraction report explicitly marks standalone `cpucp` and `uefi` images as not found. The Mi 12X partition map also has no separate `cpucp` by-name partition; it does list `vm-linux_a/b`, but their contents have not been recovered here.

A static string scan found:
- `CPUCPFW` inside `xbl_a.img` at file offset `0x667b8`;
- no literal `tgt_cpucp_config`, `cpucp`, `epss`, or the three EPSS base addresses in the extracted `devcfg_a` / `xbl_config_a` strings;
- AOP strings such as `SHRMFREQ` and `Frequency FSM`.

These are leads, not proof. The `CPUCPFW` string is an XBL image/resource label, not evidence that a standalone CPUCP binary was extracted. A plain string scan cannot rule out compressed, packed, or table-driven firmware configuration. We cannot yet attribute Mi 12X EPSS LUT programming to XBL, devcfg, AOP, or another firmware stage.

### Cross-device reference

The public PICO 4 / SM8250-family investigation provides a useful read-only EPSS probe example and discusses firmware initialization. Its raw tables, voltage corners, fused limits and maximum frequencies are for a different product and must not be copied to `psyche`. Treat its XBL/CPUCP conclusions as a research lead only until the Mi 12X raw dump and firmware payloads corroborate them.

## 8. Next evidence required

1. Build and review the complete 40-entry-per-domain diagnostic dump.
2. Boot-test only after reviewing the package and receiving explicit approval; collect all `EPSS_RAW` rows and the 56 sysfs lists.
3. Decode each row, including tail/duplicate rows, core-count bits, voltage and voltage-corner fields.
4. Recover `vm-linux_a/b` or other missing firmware payloads only if needed; inspect XBL embedded payloads and the multi-image containers.
5. Decide whether a future module can safely restore/filter Linux-visible tables, or whether changing actual hardware frequencies would require a firmware-controlled mechanism. No direct EPSS writes until the exact mechanism and register semantics are proven.


## 9. Updated policy and cross-device findings (2026-12-06)

### Saved Mi 12X CPUFreq table is already complete

The main-branch lab now preserves the exact sysfs baseline in:
- `reference/expected-stock-frequencies.json`
- `reference/observed_cpufreq_opp_baseline.csv`

The lists contain 17 LITTLE, 18 BIG and 21 PRIME rows (56 total), with maxima 1,804,800 / 2,419,200 / 3,187,200 kHz. The lower values seen in `scaling_max_freq` are runtime policy limits, not missing OPP rows.

### Cooling-state mapping explains the observed policy maxima

A saved runtime snapshot recorded:
- BIG cooling device: state 8/17; policy4 max 1,670,400 kHz.
- PRIME cooling device: state 13/20; policy7 max 1,632,000 kHz.

The pinned `drivers/thermal/cpu_cooling.c` maps ascending frequency tables with `index = max_level - cur_state`. Thus BIG row 9 and PRIME row 7 exactly reproduce those policy maxima.

The cooling device's `cur_state` sysfs attribute is writable. `cur_state_store()` sets `sysfs_cur_state_req`; `thermal_cdev_update()` combines that request with thermal-zone instance targets. A nonzero cooling state can therefore originate from a thermal-zone trip or from a userspace thermal/tuning request. It is not sufficient to assume a temperature trip was crossed.

A separate snapshot showed thermal_zone28 as `pop-mem-step` at 47.5°C, while the original Xiaomi DTS has a 95°C trip for that zone. The captures are not simultaneous and the active MIUI DTB may differ. A synchronized capture of trip-point temperatures, cdev links and cdev states is required.

FKM Battery/Power Saving mode is known to lower CPU frequencies. Disable it for a clean stock-policy capture. Do not force the CPUFreq max above an active cooling state or clear cooling-device requests.

### Munch comparison

The official Xiaomi `psyche-r-oss` and `munch-s-oss` Kona CPUFreq nodes have the same three EPSS register windows, LUT stride and CPU-to-domain mapping. A public Munch/PitchKernel release reports a 2,841,600 kHz PRIME ceiling as enforced by `qcom_cpufreq_hw_read_lut`, not software-adjustable. Its published tuning script changes schedutil `hispeed_freq`, not the EPSS LUT or `scaling_max_freq`.

This supports a device-/firmware-specific EPSS LUT difference despite identical base DTS mapping. Do not copy Munch's 2.8416 GHz ceiling to the Mi 12X; the saved Mi 12X CPUFreq baseline reaches 3.1872 GHz.

### Current main-branch diagnostic implementation

The main branch now has a separate read-only pre-pass that emits `EPSS_RAW` for every row in each domain, including tail rows after the normal duplicate-frequency terminator. The raw voltage-corner field is correctly shifted before logging. The parser independently decodes both frequency and voltage words, requires 40 rows per domain by default, and compares the observed raw frequencies against the saved 56-step baseline.

The current kernel build is a MIUI-only, boot-partition-only AnyKernel package with a `psyche` device guard. It uses `is_slot_device=auto`, does not call DTBO flashing, and does not replace vendor_boot. A first packaging-validation build succeeded but had an unshifted raw voltage-corner log field; do not use that artifact. The corrected build is the current test candidate.

### Final module gate

Do not rewrite the EPSS LUT or invent OPPs. First boot-test the corrected read-only probe, capture all three raw tables and one synchronized runtime policy/thermal snapshot with FKM power saving disabled. Only if the capture proves a separate nonthermal userspace policy cap remains after all cooling requests are clear should a guarded policy-restorer module be considered.


### PICO 4 / Snapdragon XR2 cross-check

A public PICO 4 investigation on SM8250 independently confirms the EPSS register windows and SRC/CORE_COUNT/LVAL plus voltage-index/value bitfields. It is useful as a read-only format cross-check, not as a Mi 12X baseline. Its probe groups four adjacent words for display; the pinned Mi 12X Xiaomi driver reads base + i × lut_row_size, and its DTS property is 4, so the Mi 12X parser must follow the 4-byte stride. The PICO 4's 2.8416 GHz PRIME ceiling must not be copied to the Mi 12X, whose saved sysfs baseline reaches 3.1872 GHz. No PICO 4 perf-state write experiment will be reproduced.


### DCVSH and WALT scheduler cap (pinned Mi 12X source)

The exact Mi 12X kernel source shows an active DCVSH limit path. qcom-cpufreq-hw.c reads REG_DOMAIN_STATE at offset 0x020, converts its low 8-bit value to a frequency using the domain XO rate, then calls sched_update_cpu_freq_min_max(). kernel/sched/walt.c applies that limit to thermal_cap_cpu and cluster->max_mitigated_freq, then calls walt_cpus_capacity_changed().

Therefore DCVSH is not merely a passive notifier on this kernel: it applies a WALT scheduler-capacity cap, although it does not directly write the EPSS PERF_STATE register. The read-only dcvsh_freq_limit sysfs attribute exposes the resulting limit; the updated collector captures it for CPU0, CPU4 and CPU7.

The saved user logs do not contain these values. They must be captured together with scaling_max_freq, cpuinfo_max_freq and cooling-device states. A future policy-restorer must skip if dcvsh_freq_limit is below cpuinfo_max_freq, even if the cooling-device state is zero. The PICO 4 report's claim that its DCVSH poll only records/notifies is not used as evidence for the Mi 12X path; the pinned Xiaomi source is authoritative here.
