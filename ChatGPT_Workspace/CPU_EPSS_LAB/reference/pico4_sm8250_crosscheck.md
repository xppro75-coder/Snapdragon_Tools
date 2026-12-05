# SM8250 / Snapdragon XR2 PICO 4 EPSS cross-check

Source: public repository [hhhbwc/pico4-cpu-dvfs-investigation](https://github.com/hhhbwc/pico4-cpu-dvfs-investigation), especially its read-only probe source and 2026-09-09 report.

## What is useful for Mi 12X

The PICO 4 is also Qualcomm SM8250 / Kona. Its read-only probe independently documents the same register windows:
- frequency LUT at base + 0x100
- voltage LUT at base + 0x200
- perf-state at base + 0x320
- domain windows 0x18591000 / 0x18592000 / 0x18593000

It uses the same bitfield interpretation found in the Xiaomi driver:
- frequency word: SRC bits 31:30, CORE_COUNT bits 18:16, LVAL bits 7:0
- voltage word: voltage index/corner in bits 21:16 and voltage value in bits 11:0
- voltage value is multiplied by 1000 to obtain microvolts
- duplicate frequency is treated as the boost/end marker
- the clock formula is equivalent to 19.2 MHz × LVAL / 1000 for the relevant source path

This is a useful independent cross-check of the raw bitfield decoding and register map.

## Important difference: LUT row stride

Do not copy the PICO 4 probe's four-word grouping into the Mi 12X parser.

For the pinned Mi 12X Xiaomi kernel source, qcom_cpufreq_hw_read_lut() reads:
base_freq + i * lut_row_size and base_volt + i * lut_row_size.

The Mi 12X device-tree property is qcom,lut-row-size = <4>, so this source interprets it as a 4-byte stride: one 32-bit frequency word and one 32-bit voltage word per loop index. The Mi 12X raw pre-pass therefore logs each 32-bit LUT entry individually, for up to 40 entries per domain.

The PICO 4 probe source instead defines a 16-byte ROW_WORD_LEN, prints four adjacent words together, and decodes only word0 for its summary row. That grouping does not establish that the Xiaomi driver uses a 16-byte stride, and its reported count of base rows versus interpolated midpoints must not be transferred to Mi 12X. The pinned Mi 12X source reads each successive 32-bit word at the 4-byte stride. Our Mi 12X implementation follows that exact source and its DTS property.

## What must not be copied

The PICO 4 report observes a PRIME maximum of 2,841,600 kHz and no higher LVAL in that device's table. That is not the Mi 12X target: the saved Mi 12X CPUFreq baseline contains 3,187,200 kHz on PRIME. The PICO 4 is a cross-device format reference, not a replacement baseline.

The PICO 4 repository also documents a speculative perf-state write attempt. We will not reproduce that experiment. The Mi 12X investigation remains read-only: no EPSS perf-state writes, no voltage-register writes, no synthetic OPPs and no hardware-clamp modification. The PICO 4 report's interpretation of registers 0x34c/0x3c0 as active hardware clamps is device-specific and internally needs separate validation; it is not treated as proof of the Mi 12X throttle path. Its statement that DCVSH polling only records/notifies is also not transferred: the pinned Mi 12X source calls sched_update_cpu_freq_min_max(), and WALT applies a transient scheduler cap until the requested frequency is reached.

## Conclusion

The PICO 4 source is useful for validating the EPSS word fields and the general SM8250 register map. Its device-specific 2.8416 GHz ceiling and its four-word display grouping are not to be transferred to Mi 12X. The Mi 12X raw dump must be decoded using the pinned Xiaomi driver's 4-byte stride and the Mi 12X sysfs baseline.
