# Mi 12X CPUFreq / cooling snapshot

Source log: logs3terminal.txt, uploaded 2026-12-05 15:38 UTC. This is a captured device state, not a specification.

## CPUFreq policies

| Policy | CPUs | scaling_min_freq | scaling_max_freq | cpuinfo_max_freq |
|---|---|---:|---:|---:|
| policy0 | CPU0–3 | 691,200 | 1,804,800 | 1,804,800 |
| policy4 | CPU4–6 | 710,400 | 1,670,400 | 2,419,200 |
| policy7 | CPU7 | 844,800 | 1,632,000 | 3,187,200 |

The separate saved sysfs baseline contains 17 LITTLE, 18 BIG and 21 PRIME OPP rows. See [observed_cpufreq_opp_baseline.csv](observed_cpufreq_opp_baseline.csv).

## Cooling devices

| Cooling device | Type | cur_state | max_state |
|---|---|---:|---:|
| cooling_device0 | thermal-cpufreq-0 | 0 | 16 |
| cooling_device1 | thermal-cpufreq-4 | 8 | 17 |
| cooling_device2 | thermal-cpufreq-7 | 13 | 20 |
| cooling_device3 | cpufreq-hw-7 | 0 | 1 |

The runtime thermal-zone link dump maps:
- thermal_zone28 cdev0 → cooling_device1 (thermal-cpufreq-4)
- thermal_zone28 cdev1 → cooling_device2 (thermal-cpufreq-7)

## Exact state-to-frequency match

The archived diagnostic capture's cooling-state mapping corresponds to an index in the ascending CPUFreq table using:

index = max_level - cur_state

- BIG: 18 OPPs → max_level 17; state 8 → index 9 → 1,670,400 kHz.
- PRIME: 21 OPPs → max_level 20; state 13 → index 7 → 1,632,000 kHz.

These values exactly match the captured policy max limits. The hardware OPP tables are present; the lower policy maxima are being applied through the cooling devices.

## Important source-of-request caveat

The archived diagnostic kernel exposed cooling-device cur_state as read/write. thermal_sysfs.c stores writes in sysfs_cur_state_req; thermal_helpers.c combines that request with thermal-zone instance targets. Therefore a nonzero cdev state can come from a thermal-zone request or a userspace request from a thermal daemon/tuning app. It does not by itself prove a temperature trip was crossed.

A separate earlier snapshot showed thermal_zone28 as pop-mem-step at 47.5°C. The original Xiaomi DTS has a 95°C trip for pop-mem-step. These were not simultaneous captures, and the active MIUI DTB may differ. Collect runtime trip-point values, cdev links and cdev states together before identifying the writer.

**Scope and safety:** this is a historical device snapshot, not Voyager's current runtime state. Preserve Voyager's own thermal and DCVSH logic. Do not force scaling_max_freq=cpuinfo_max_freq while the relevant cooling device is nonzero. Do not clear cur_state or disable thermal controls as part of the stock-frequency module. A future policy-restorer may act only after thermal/manual cooling requests have cleared and a separate nonthermal cap is proven.
