# SM8250-AC / Xiaomi Mi 12X (psyche) — EPSS CPUFreq lab

## Goal and safety boundary

This is the first diagnostic kernel stage for restoring the real stock CPU frequency tables on the Mi 12X. It is deliberately **read-only**. The kernel patch logs the exact EPSS frequency/voltage LUT words while the existing Qualcomm driver reads them. It does not write EPSS MMIO registers, invent OPPs, alter voltages, or change the driver's selected performance-state index.

The aim is to distinguish three possible fault locations:
1. Stock frequency rows are absent from the firmware-programmed EPSS LUT.
2. Rows exist in EPSS but are filtered/marked invalid by the Linux CPUFreq driver's LUT parser.
3. The CPUFreq table is complete, but a later thermal/DCVSH/vendor policy clamps the visible or effective maximum.

No write-capable CPU module will be built until this is established from real device data.

## Exact source base

This build is pinned to the exact upstream source revision used by the kernel archive already stored in this repository:

- Upstream: https://github.com/liyafe1997/kernel_xiaomi_sm8250_mod
- Branch at build time: `android15-lineage22-mod`
- Commit: `262e587588a28c250c8bb4cc11256840d3c67d8c`
- Source driver blob before diagnostic changes: `e1f1331fb7634487c9a13c86b1cd0546a520bf07`
- Matching local base archive: `Project_Snapdragon_Tools/MI12X/Kernel_MIUI_psyche_NoKernelSU_20260715_021211_anykernel3_262e5875.zip`

This avoids accidentally building against the unrelated `android14-stable-mod` source line. The upstream README identifies the pinned branch as LineageOS 22.1-based, supports `psyche`, and says its MIUI variant supports MIUI/HyperOS as well as Android 11–15. The diagnostic CI builds the MIUI variant for `psyche`.

## Cross-check against Xiaomi's original Mi 12X source

The custom build base is not the only evidence. Xiaomi's official open-source trees contain the original Mi 12X (psyche) Android R kernel and device tree:

- Kernel: [MiCode/Xiaomi_Kernel_OpenSource, branch psyche-r-oss](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/tree/psyche-r-oss), branch commit `23687c38279551b4a92ad0b20e132964c334cbb6`.
- Original driver: `drivers/cpufreq/qcom-cpufreq-hw.c`, blob `e19c434044d17ebbd9d2f852a5bbf1d9b359186e`.
- Device tree: [MiCode/kernel_devicetree, branch psyche-r-oss](https://github.com/MiCode/kernel_devicetree/tree/psyche-r-oss), branch commit `740e3cadc4b5d4acfb2850846d3f8cb534c7243a`.
- Original Kona DTS: `qcom/kona.dtsi`, blob `3497919fe01af33db0f3f39b42d488dceb07e822`.
- Binding: `bindings/cpufreq/cpufreq-qcom-hw.txt`, blob `1208f624a6e71605cf32efb5208a0d43ca127118`.

The Xiaomi driver independently confirms the same frequency/voltage LUT offsets, `CORE_COUNT_VAL` bits 18:16, `dev_pm_opp_add()` registration, normal/boost/skip classification, and the conditional DCVSH interrupt path. The original Xiaomi DTS confirms the three domains and `max_cores=4` assignments. This validates that the diagnostic patch is observing the real Mi 12X hardware path, not a guessed OPP model.

The separate Xiaomi `qcom-cpufreq-hw-debug.c` file is not a raw LUT dumper: it exposes PERF_STATE/cycle-counter/status registers and has trace-control write operations. We are not enabling or using that write-capable trace interface; the lab's driver overlay only adds read-side logging around the existing LUT reads.

## EPSS layout verified in the pinned source

In `arch/arm64/boot/dts/vendor/qcom/kona.dtsi`:

| Domain | CPUs | MMIO base | Frequency LUT | Voltage LUT | PERF_STATE |
|---|---|---:|---:|---:|---:|
| 0 — LITTLE | CPU0–CPU3 | `0x18591000` | `+0x100` | `+0x200` | `+0x320` |
| 1 — BIG | CPU4–CPU6 | `0x18592000` | `+0x100` | `+0x200` | `+0x320` |
| 2 — PRIME | CPU7 | `0x18593000` | `+0x100` | `+0x200` | `+0x320` |

The device tree assigns CPU0–3 to domain 0, CPU4–6 to domain 1, and CPU7 to domain 2. LUT row size is 4 bytes. The driver decodes `src`, `lval`, and `core_count`; voltage words provide `volt_uv` and `vc`. It calls `dev_pm_opp_add()` from the values it reads and stops on its existing duplicate-frequency termination condition.

Detailed source, firmware and implementation findings are preserved in [FINDINGS.md](FINDINGS.md). The canonical sysfs baseline is also stored as [expected-stock-frequencies.json](reference/expected-stock-frequencies.json) for automated raw-LUT comparison.

## Diagnostic kernel behavior

Overlay: `overlays/drivers/cpufreq/qcom-cpufreq-hw.c`.

The overlay is the full driver file copied from the pinned commit, with a small read-only diagnostic addition:
- enabled by default for `qcom,cpufreq-hw-epss`;
- can be disabled with kernel parameter `epss_dump_lut=0`;
- runs a separate pre-pass before the normal OPP parser and reads every row up to `lut_max_entries` in all three domains;
- emits `EPSS_RAW` records with domain, CPU, row index, raw frequency/voltage words, decoded fields, calculated kHz/uV, XO rate and alternate CPU hardware rate;
- continues through rows after the normal parser's first duplicate-frequency terminator.


No EPSS register write was added. Existing CPUFreq control flow is otherwise unchanged.

## Build in GitHub Actions

Workflow: `.github/workflows/build-epss-diagnostic-kernel.yml`.

It fetches the pinned upstream commit, copies the overlay over `drivers/cpufreq/qcom-cpufreq-hw.c`, downloads the Proton Clang toolchain specified by upstream `build.sh`, then runs `bash build.sh psyche`. The MIUI AnyKernel ZIP and build log are uploaded as a GitHub Actions artifact.

This CI artifact is a diagnostic test kernel only. It has not been declared device-tested or production-safe merely because compilation succeeds. Inspect the artifact and boot compatibility before any installation. The build uses the upstream AnyKernel packaging, then hardens the installer for `psyche` by enabling its device check. The packaged installer targets `boot` with `is_slot_device=auto`, so it resolves the currently booted slot (the user's current setup is slot A) and does not switch slots. It does not flash `dtbo` or the separate `vendor_boot`; the kernel image is installed to the active boot slot. The package is verified to contain no top-level `dtb` file, so AnyKernel's automatic vendor_boot path is not activated.

## Collect all three raw tables

After booting the diagnostic kernel, capture the kernel ring buffer:

```sh
su -c 'dmesg | grep EPSS_RAW' > /sdcard/epss_lut_dmesg.txt
```

If `dmesg` is restricted, use the available kernel log collector or `logcat -b kernel`. Preserve the complete output for domains 0, 1 and 2. The EPSS_RAW pre-pass captures every row before the kernel ring buffer is overwritten; it includes rows beyond the first repeated-frequency terminator.

Decode on a computer or Python environment:

```sh
python3 tools/parse_epss_dump.py epss_lut_dmesg.txt --out-dir epss_decoded
python3 -m unittest discover -s tests -v
```

The parser reads the full `EPSS_RAW` pre-pass, writes one CSV per domain and a JSON summary, independently decodes both raw bitfields, verifies domain-to-CPU mapping (0→CPU0, 1→CPU4, 2→CPU7), contiguous row indices and 40 rows per domain by default. It also checks that every saved sysfs OPP appears in the raw dump and reports extra raw frequencies; `--expected-rows` and `--baseline` can be overridden for another DTS/device. It also derives the driver's row class from the pinned DTS value `max_cores=4`: `normal`, `skip_pair_candidate` (`core_count=3`), or `boost_flagged` (other counts). These classes explain how the driver distinguishes normal, skip-pair and boost-flagged rows. The saved Mi 12X sysfs baseline already contains all 56 stock OPPs in its available-frequency tables; the boost list is still captured for completeness, but missing boost entries are not the observed cause of the current policy caps. Unit tests use explicitly synthetic parser fixtures; they are not CPU OPP data.

## Driver behavior discovered in the pinned source

The pinned `kona.dtsi` assigns `max_cores=4` to all three domains. In `qcom_cpufreq_hw_read_lut()` the driver applies this exact classification:

- `core_count == 4`: normal OPP row.
- `core_count == 3`: sets the special `skip_data` high/low-temperature index pair.
- Any other `core_count`: marks the row with `CPUFREQ_BOOST_FREQ`.

The driver advertises both `scaling_available_frequencies` and `scaling_boost_frequencies`. The two lists must be captured together; reading only the normal list or `scaling_max_freq` can hide higher entries that are still present in the hardware LUT.

The pinned source's `cpufreq_hw` node has no `interrupts` property. Therefore this particular build does not wire the driver's optional DCVSH IRQ/polling limit path, and its `dcvsh_freq_limit` sysfs attribute is not expected to appear. The collector still checks for it because the active MIUI device tree may differ from the source tree. The thermal `cpu7-notify` cooling path is separate and depends on the driver's `skip_data` detection.

## Capture the live CPUFreq policy state

The kernel dump gives the hardware LUT. We must also capture what Linux exports after parsing. The driver exposes separate normal and boost lists, so collect both; `scaling_max_freq` alone is not the OPP table.

Read-only Android collector: `tools/collect_cpufreq_state.sh`.

Run from a root shell:

```sh
su -c 'sh /sdcard/collect_cpufreq_state.sh /sdcard/epss_cpu_state.txt'
```

The script records every policy's `scaling_available_frequencies`, `scaling_boost_frequencies`, `cpuinfo_max_freq`, current min/max, every thermal cooling device's `cur_state`/`max_state`, thermal-zone trip temperatures/types, cooling-device link trip/upper/lower limits, thermal-zone-to-cooling-device links, optional `dcvsh_freq_limit`, thermal zone readings, device fingerprint and EPSS kernel log. It does not write to CPUFreq, thermal, EPSS or boot partitions.

## DCVSH / WALT scheduler limit path in the pinned Mi 12X source

A further active limit path exists in the exact kernel source. In `drivers/cpufreq/qcom-cpufreq-hw.c`, `limits_mitigation_notify()` reads the low 8 bits of `REG_DOMAIN_STATE` (offset `0x020`), converts that value to kHz using the domain XO rate, and calls `sched_update_cpu_freq_min_max()`. The `dcvsh_freq_limit` sysfs attribute reports the resulting limit.

This is not a write to EPSS PERF_STATE, but it is not merely a passive log/notifier either. In `kernel/sched/walt.c`, `sched_update_cpu_freq_min_max()` updates per-CPU `thermal_cap_cpu`, the cluster's `max_mitigated_freq`, and calls `walt_cpus_capacity_changed()`. DCVSH therefore applies an active WALT scheduler-capacity cap while mitigation is in progress. The poll keeps that cap until `qcom_cpufreq_hw_get()` reaches the domain-state target; it then restores the scheduler limit to `cpuinfo_max_freq` and re-enables the interrupt. So this is a transient hardware-mitigation cap, not necessarily the persistent policy maximum seen in the saved logs. The collector reads `dcvsh_freq_limit` for CPU0, CPU4 and CPU7 to catch active events and compare them with policy maxima and cooling-device states.

The saved logs did not include those sysfs values, so this path remains to be measured on the Mi 12X. A safe restorer must skip changes whenever the DCVSH limit is below the policy's `cpuinfo_max_freq`, just as it skips while cooling-device states are nonzero.

## What the saved device logs already establish

The full observed sysfs baseline is preserved as [`reference/observed_cpufreq_opp_baseline.csv`](reference/observed_cpufreq_opp_baseline.csv): 56 rows total — 17 LITTLE, 18 BIG and 21 PRIME. Maxima are 1,804,800 / 2,419,200 / 3,187,200 kHz. This CSV is the Linux CPUFreq OPP list from the saved device log, not the raw EPSS register dump; it is the comparison target for the diagnostic kernel's full raw dump.

The saved policy snapshots show the full stock OPP lists already registered:
- policy0: cpuinfo_max_freq=1804800, scaling_max_freq=1804800.
- policy4: cpuinfo_max_freq=2419200, while scaling_max_freq was observed at 1670400 (another snapshot: 1862400).
- policy7: cpuinfo_max_freq=3187200, while scaling_max_freq was observed at 1632000 (another snapshot: 1977600).

The same device snapshot recorded thermal-cpufreq-4 at cooling state 8/17 and thermal-cpufreq-7 at 13/20, with policy4 capped at 1,670,400 kHz and policy7 at 1,632,000 kHz. This is an exact match for the pinned kernel's `drivers/thermal/cpu_cooling.c`: for ascending frequency tables it selects `idx = max_level - state`. BIG has 18 entries, so `17 - 8 = 9`, and policy4 row 9 is 1,670,400 kHz. PRIME has 21 entries, so `20 - 13 = 7`, and policy7 row 7 is 1,632,000 kHz. The thermal-zone link dump maps thermal_zone28's two cooling links to those CPUFreq cooling devices. In a separate snapshot, thermal_zone28 was identified as pop-mem-step at 47.5°C; the original Xiaomi DTS sets that zone's trip to 95°C. The captures were not simultaneous, and the active MIUI DTB may differ. Also, cooling-device `cur_state` is read/write: `cur_state_store()` sets `sysfs_cur_state_req`, and `thermal_cdev_update()` combines that userspace request with thermal-zone targets. Thus the nonzero state may come from a thermal-zone trip or a userspace request by a thermal daemon/tuning app. A synchronized capture of runtime trip points, cdev links and cdev states is required to identify the requester.

Do not build an OPP-rewriting module: the stock OPP tables are already present. A future policy-restorer must not force scaling_max_freq to cpuinfo_max_freq while any relevant cooling-device state is nonzero, and must not clear cooling_device/cur_state. First disable FKM Battery/Power Saving for the baseline capture. If the synchronized snapshot later shows all cooling-device requests clear, dcvsh_freq_limit equal to cpuinfo_max_freq, but scaling_max_freq still below cpuinfo_max_freq, then identify the remaining PowerHAL/userspace writer and build a guarded restorer for that specific nonthermal cap.

## Next decision gate

Once the real tables are collected:
1. Compare every raw row against the driver's accepted CPUFreq table and the live policy frequencies.
2. Determine whether expected stock rows are present in hardware LUT but filtered by the parser, or absent from EPSS entirely.
3. Trace post-initialization clamps: DCVSH/thermal notifications, vendor limits, scheduler min/max updates and userspace policy writers.
4. Patch only the proven layer; then verify `scaling_available_frequencies`, `cpuinfo_max_freq`, `scaling_max_freq`, actual transitions and thermal behavior.

Preserve the user's measured Mi 12X PRIME reference of **3,187,200 kHz**. Do not substitute the POCO F4 `munch` ceiling of 2,841,600 kHz; those are different device configurations.


A second SM8250 reference is the PICO 4 / Snapdragon XR2 read-only EPSS probe. It independently supports the register map and raw SRC/CORE_COUNT/LVAL and voltage-index/value bitfields. Its probe groups four adjacent words and decodes only word0 for its summary row; that does not establish the Mi 12X row stride or justify its reported base-row/interpolation interpretation. The pinned Mi 12X Xiaomi driver and its DTS property use a 4-byte stride, so we follow that exact implementation rather than copying PICO 4's grouping or its 2.8416 GHz device ceiling. Details: [PICO 4 SM8250 cross-check](reference/pico4_sm8250_crosscheck.md).

## Cross-device check: POCO F4 / munch

The official Xiaomi device-tree branches `psyche-r-oss` and `munch-s-oss` have the same Kona CPUFreq hardware block: three EPSS domains at `0x18591000/0x18592000/0x18593000`, 4-byte LUT rows, the same `qcom,freq-domain` IDs and `max_cores=4` assignments. The full DTS files differ, but the CPUFreq block and CPU-to-domain mapping are identical.

A public Munch/PitchKernel release reports a PRIME ceiling of 2,841,600 kHz and explicitly attributes it to `qcom_cpufreq_hw_read_lut` as a hardware-enforced ceiling, not a software-adjustable OPP cap ([release notes](https://github.com/Ritz-byte/kernel_xiaomi_munch/releases), [project changelog](https://github.com/Ritz-byte/kernel_xiaomi_munch/blob/main/CHANGELOG.md)). Its [tuning script](https://github.com/Ritz-byte/kernel_xiaomi_munch/blob/main/PitchKernel/anykernel-vendor/patch/pitchkernel_cpufreq.sh) sets schedutil `hispeed_freq` to 1,497,600 (LITTLE), 1,670,400 (BIG) and 2,419,200 kHz (PRIME); it does not write `scaling_max_freq`, rewrite the EPSS LUT or add OPPs. Those are governor ramp targets, not the stock OPP ceilings.

This supports a device-/firmware-specific EPSS LUT difference between Munch and Mi 12X despite the same base DTS mapping. Do not copy Munch's 2.8416 GHz ceiling as the Mi 12X target; the Mi 12X's saved CPUFreq table already reaches 3.1872 GHz on PRIME.

## Comparative external reference (not a device baseline)

The community repository [PixelOSPluss/research-sm8250](https://github.com/PixelOSPluss/research-sm8250) independently documents the same EPSS-driven SM8250 CPUFreq architecture and lists example OPPs for Snapdragon 865/865+. Its Prime ceiling differs from this Mi 12X's observed 3,187,200 kHz, so those lists are comparison material only and must not be copied into the Mi 12X module. The original Linux SM8250 CPUFreq support series also documents the EPSS register offsets and 4-byte LUT row layout: [LKML patch series](https://lore.kernel.org/lkml/20200908075716.30357-1-manivannan.sadhasivam%40linaro.org/).

Thermal cooling implementation reference: [pinned cpu_cooling.c](https://github.com/liyafe1997/kernel_xiaomi_sm8250_mod/blob/262e587588a28c250c8bb4cc11256840d3c67d8c/drivers/thermal/cpu_cooling.c) — `get_state_freq()` maps the cooling state to the descending index for ascending CPUFreq tables, and `cpufreq_set_cur_state()` calls `cpufreq_update_policy()`.

Sysfs cooling request references: [thermal_sysfs.c](https://github.com/liyafe1997/kernel_xiaomi_sm8250_mod/blob/262e587588a28c250c8bb4cc11256840d3c67d8c/drivers/thermal/thermal_sysfs.c) and [thermal_helpers.c](https://github.com/liyafe1997/kernel_xiaomi_sm8250_mod/blob/262e587588a28c250c8bb4cc11256840d3c67d8c/drivers/thermal/thermal_helpers.c). The sysfs `cur_state` request is independent of the thermal-zone targets and is combined with them by the thermal core.

FKM note: the official Franco Kernel Manager strings describe its Battery/Power Saving profile as lowering CPU frequencies and tuning governors. For a clean stock-policy capture, disable that profile before collecting; do not confuse its profile limits with the EPSS OPP table. See [FKM profile strings](https://github.com/franciscofranco/FK-Kernel-Manager-IssuesAndFeatureRequest/blob/master/strings.xml) and [Google Play feature description](https://play.google.com/store/apps/details?id=com.franco.kernel).
