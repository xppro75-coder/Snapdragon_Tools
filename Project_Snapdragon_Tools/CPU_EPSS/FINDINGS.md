# EPSS findings and implementation constraints

Audit date: 2026-12-06  
Target: Xiaomi Mi 12X / `psyche` / SM8250 / Snapdragon 870  
Kernel baseline: `liyafe1997/kernel_xiaomi_sm8250_mod` at `262e587588a28c250c8bb4cc11256840d3c67d8c`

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
