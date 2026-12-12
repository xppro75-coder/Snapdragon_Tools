# SDM870 EPSS kernel audit — 2026-12-06

Target: Xiaomi Mi 12X (psyche), Snapdragon 870 / SM8250, MIUI Android 13.
Purpose: establish a source-backed path toward a test kernel and a safe CPU-frequency-table module. This is an audit note, not a claim that a kernel has been built or flashed.

## Reference scope

This is a historical EPSS driver audit retained for its register-map and raw-data context.
It is not an active build recipe and does not identify the source used for the current kernel.
The active kernel base is Voyager:
`logic10492/Kernel_Xiaomi_sm8250_S`, pinned to
`89ed53f357747e364f3e5018259b108971ddfdd3`.

Use Voyager's own CPUFreq, thermal and DCVSH source as the authority for all current
implementation decisions. The archived register and decoding observations must be
revalidated against that source before they are used to change runtime behavior.

## Confirmed source facts

1. The device tree inherits the common Kona CPU topology. In `kona.dtsi`, CPUs 0–3 use frequency domain 0, CPUs 4–6 use domain 1, and CPU7 uses domain 2. Each CPU's `qcom,freq-domain` phandle supplies the domain index and maximum core count.
2. The shared frequency controller node is declared as `compatible = "qcom,cpufreq-hw-epss"`. It maps three MMIO windows:
   - domain0: `0x18591000`, size `0x1000`
   - domain1: `0x18592000`, size `0x1000`
   - domain2: `0x18593000`, size `0x1000`
3. The node declares clocks `xo` and `alternate`, `qcom,lut-row-size = <4>`, and `qcom,skip-enable-check`.
4. In `qcom-cpufreq-hw.c`, the EPSS register layout uses offsets:
   - enable: `0x000`
   - frequency LUT: `0x100`
   - voltage LUT: `0x200`
   - performance-state index: `0x320`
   - cycle counter: `0x3c4`
   - domain state: `0x020`
   - interrupt enable/clear/status: `0x304 / 0x308 / 0x30c`
5. The driver reads frequency and voltage LUT rows directly from MMIO using `readl_relaxed()`. For each row it decodes source bits [31:30], an 8-bit value [7:0], and core-count bits [18:16]. Frequency is derived from either XO rate times the row value or the alternate hardware clock rate. Voltage comes from the voltage LUT's low 12 bits, multiplied by 1000.
6. The driver builds the cpufreq table from those hardware LUT rows, filters entries according to core-count rules, and registers OPPs through `dev_pm_opp_add()`. The frequency table is therefore not simply a static list in the psyche-specific DTS.
7. The performance-state transition path writes the selected table index to the EPSS performance-state register. This is a hardware control interface, not a writable sysfs OPP list.
8. `psyche_defconfig` enables `CONFIG_CPU_FREQ`, `CONFIG_ARM_QCOM_CPUFREQ_HW`, `CONFIG_ENERGY_MODEL`, thermal CPU support, and the platform's other required components.

## Engineering consequences

- Editing a generic DTS `opp-table` alone is not yet demonstrated to replace the active EPSS hardware LUT. The inspected driver constructs its table from MMIO.
- A robust module must not blindly write the EPSS MMIO windows. Those registers are hardware-owned control/status state; changing them without a documented safe programming protocol risks instability.
- The next kernel experiment should be **read-only instrumentation first**: expose a diagnostic snapshot of all three raw frequency LUT and voltage LUT windows, with domain identity, raw words, decoded fields, and the resulting cpufreq entries. No register writes.
- Compare that kernel snapshot against the user's on-device EPSS Probe output and the 56 observed stock frequency values. This will establish whether all three domain LUTs, their filtering rules, and the user-visible policies (0, 4, 7) line up.
- Only after the read-only path is validated should we design a controlled table-override interface. It must validate domain, row count, monotonicity, duplicate rows, core-count fields, voltage pairing, thermal/boost semantics, and safe bounds before any change to a software-visible table. Whether the hardware itself can accept a changed LUT remains unproven.

## Current build status

- Source audit performed from GitHub.
- No test kernel has been compiled in this environment.
- No kernel image or boot/vendor_boot partition has been modified.
- No device write or flash has been performed.

## Next tasks

1. Pin the exact source branch commit and record toolchain/build instructions.
2. Inspect the complete EPSS probe path, DT binding, and all consumers of the generated cpufreq table.
3. Design a read-only EPSS dump patch behind a dedicated Kconfig option, disabled by default.
4. Prepare a reproducible build workflow (GitHub Actions or external ARM64 build runner) using the exact psyche defconfig and required toolchain.
5. Validate the diagnostic kernel against live device output before designing any override functionality.
