# Snapdragon 870 EPSS research — read-only probe

Target: Xiaomi Mi 12X (`psyche`), SM8250 / Snapdragon 870  
Kernel source: `liyafe1997/kernel_xiaomi_sm8250_mod`  
Pinned source commit: `262e587588a28c250c8bb4cc11256840d3c67d8c`  
Source branch at audit: `android15-lineage22-mod`

## Objective

Build a diagnostic kernel that records the three live EPSS frequency/voltage LUTs exactly as the Qualcomm driver reads them. This is the evidence-gathering stage before designing any CPU table override module.

**This patch is read-only with respect to EPSS registers.** It adds boot-log output only. It does not write the LUT windows, alter the performance-state index, add synthetic OPPs, or change the CPU frequency table policy.

The unmodified driver continues its normal operation: it reads the LUT and writes the selected row index to the performance-state register when CPUFreq requests a transition.

## Hardware map confirmed in the kernel DTS

| Domain | CPUs | Base | Frequency LUT | Voltage LUT | Performance-state index |
|---|---|---:|---:|---:|---:|
| 0 | 0–3 LITTLE | `0x18591000` | `+0x100` | `+0x200` | `+0x320` |
| 1 | 4–6 GOLD | `0x18592000` | `+0x100` | `+0x200` | `+0x320` |
| 2 | 7 PRIME | `0x18593000` | `+0x100` | `+0x200` | `+0x320` |

The DTS sets `qcom,lut-row-size = <4>`. The driver decodes the frequency word using `src`, `lval`, and the XO/alternate clock rates; voltage is decoded from the voltage word. The patch logs both original 32-bit words and the driver's decoded values.

## Known CPUFreq baseline from EPSS Probe 0.8

These are the previously observed `scaling_available_frequencies` values in kHz, not fabricated OPPs and not raw MMIO words.

### LITTLE — CPU0, 17 values

`300000 403200 518400 614400 691200 787200 883200 979200 1075200 1171200 1248000 1344000 1420800 1516800 1612800 1708800 1804800`

### GOLD — CPU4, 18 values

`710400 825600 940800 1056000 1171200 1286400 1382400 1478400 1574400 1670400 1766400 1862400 1958400 2054400 2150400 2246400 2342400 2419200`

### PRIME — CPU7, 21 values

`844800 960000 1075200 1190400 1305600 1401600 1516800 1632000 1747200 1862400 1977600 2073600 2169600 2265600 2361600 2457600 2553600 2649600 2745600 2841600 3187200`

Total: **56 reported stock frequency steps**.

The user's earlier runtime policy observations included a 1670400 kHz cap on policy4. Do not confuse a runtime `scaling_max_freq` cap (for example from a power-saving profile) with the underlying available-frequency table.

## Patch behavior

At boot, a separate read-only pass walks all `lut_max_entries` entries in each domain before the normal CPUFreq parser runs. This includes tail rows after the normal parser would stop at its duplicate-frequency terminator. Each 4-byte entry emits one line, and the dump header records both clock rates used by the driver's decoder:

`EPSS_DUMP_BEGIN cpu=N entries=N stride=N xo_rate=N cpu_hw_rate=N`, then `EPSS_RAW cpu=N row=N freq_raw=0x........ volt_raw=0x........ src=N lval=N core_count=N freq_khz=N volt_uv=N vc=N` for every row. Representative CPUs map to domains: CPU0 → LITTLE/domain 0, CPU4 → GOLD/domain 1, CPU7 → PRIME/domain 2.

The log is emitted before the driver's existing core-count/boost-row handling. The diagnostic pass does not change row data or the driver's table entries. The original CPUFreq parser runs afterward without modification.

## Build and verification

The GitHub Actions workflow in `.github/workflows/epss-probe-build.yml`:
1. checks out the exact upstream kernel commit above;
2. applies `patches/0001-epss-read-only-lut-dump.patch`;
3. builds the `psyche_defconfig` Image and DTBs using the kernel project's Proton Clang toolchain;
4. uses the upstream `build.sh psyche` path to create the MIUI NoKernelSU AnyKernel3 ZIP, then uploads it with the raw Image, DTB bundle, config and hashes.

A successful build is **not** a device boot test. The workflow produces a flashable, boot-only diagnostic AnyKernel3 ZIP. The source build places DTB at `kernels/dtb`; the upstream AnyKernel3 script's move of that file to its root `dtb` path is commented out. The final ZIP removes `kernels/dtb` entirely anyway, so no DTB can be flashed and the installed `vendor_boot_a` GPU table remains untouched. The package script enables the AnyKernel3 device check for `psyche`, uses `block=boot`, `is_slot_device=auto` and `slot_select=active`, so it can only resolve the current active slot and cannot redirect to the inactive slot. The workflow does not install or flash it. Do not flash it until the CI artifact, SHA-256, package contents and partition targets have been reviewed and the device test is explicitly approved.

## Next analysis gate

After the probe is boot-tested, collect:
- all `EPSS_RAW` lines from dmesg;
- `scaling_available_frequencies` for CPU0, CPU4 and CPU7;
- the kernel build fingerprint and image SHA-256.

Decode all three raw LUTs, preserve row indices and voltage-corner information, and reconcile the decoded rows against the 56-value sysfs baseline. Only then design a table override. No guessed LUT offsets, synthetic OPPs, or direct EPSS MMIO writes are permitted.
