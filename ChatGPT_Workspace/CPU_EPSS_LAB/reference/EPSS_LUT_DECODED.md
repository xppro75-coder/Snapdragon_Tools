# EPSS LUT — decoded fields (derived reference)

**Device:** Xiaomi Mi 12X (psyche), Snapdragon 870 / SM8250  
**Source files:** [PRE](EPSS_PRE_REBOOT.txt), [POST](EPSS_POST_REBOOT.txt)  
**Kernel:** `4.19.325-20261206-262e5875-perf+`  
**Status:** derived interpretation; raw source files remain authoritative and unchanged.

## Decode rules from the diagnostic driver

| Field | Extraction / interpretation |
|---|---|
| `src` | `(freq_raw >> 30) & 0x3` |
| `lval` | `freq_raw & 0xff` |
| `core_count` | `(freq_raw >> 16) & 0x7` |
| `volt_uv` | `(volt_raw & 0xfff) * 1000` |
| `vc` | `(volt_raw >> 16) & 0x3f` |
| Frequency when `src != 0` | `xo_rate_hz * lval / 1000` (driver's runtime XO clock rate) |
| Frequency when `src == 0` | `cpu_hw_rate_hz / 1000` (alternate clock divided by `CLK_HW_DIV=2`) |

For the frequency column below, the XO-derived entries use 19.2 MHz, which reproduces the device's reported CPUFreq frequencies. The `src=0` LITTLE row uses 300 MHz, matching the LITTLE policy's first available frequency. The driver obtains both clock rates dynamically; capture logs did not separately record the numeric clock rates, so treat these as decoded/cross-checked values, not raw fields.

The voltage conversion is directly encoded in the driver. `vc` is kept as the driver's field name; its deeper hardware semantics are not assumed here.

## Working/unique raw tuples

Only the first occurrence of each distinct (freq_raw, volt_raw) tuple is shown. Repeated tail rows in the 40-row hardware window are padding/repeats and remain fully preserved in the original captures.

### LITTLE — domain 0, CPU0

| Row | freq_raw | volt_raw | src | lval | core_count | freq (kHz) | volt (µV) | vc |
|---:|---|---|---:|---:|---:|---:|---:|---:|
| 0 | `0x0004000f` | `0x00000238` | 0 | 15 | 4 | 300000 | 568000 | 0 |
| 1 | `0x40040015` | `0x00010238` | 1 | 21 | 4 | 403200 | 568000 | 1 |
| 2 | `0x4004001b` | `0x00020238` | 1 | 27 | 4 | 518400 | 568000 | 2 |
| 3 | `0x40040020` | `0x00030238` | 1 | 32 | 4 | 614400 | 568000 | 3 |
| 4 | `0x40040024` | `0x00040238` | 1 | 36 | 4 | 691200 | 568000 | 4 |
| 5 | `0x40040029` | `0x00050248` | 1 | 41 | 4 | 787200 | 584000 | 5 |
| 6 | `0x4004002e` | `0x00060250` | 1 | 46 | 4 | 883200 | 592000 | 6 |
| 7 | `0x40040033` | `0x00070258` | 1 | 51 | 4 | 979200 | 600000 | 7 |
| 8 | `0x40040038` | `0x00080268` | 1 | 56 | 4 | 1075200 | 616000 | 8 |
| 9 | `0x4004003d` | `0x00090274` | 1 | 61 | 4 | 1171200 | 628000 | 9 |
| 10 | `0x40040041` | `0x000a0280` | 1 | 65 | 4 | 1248000 | 640000 | 10 |
| 11 | `0x40040046` | `0x000b028c` | 1 | 70 | 4 | 1344000 | 652000 | 11 |
| 12 | `0x4004004a` | `0x000c0298` | 1 | 74 | 4 | 1420800 | 664000 | 12 |
| 13 | `0x4004004f` | `0x000d02a8` | 1 | 79 | 4 | 1516800 | 680000 | 13 |
| 14 | `0x40040054` | `0x000e02c0` | 1 | 84 | 4 | 1612800 | 704000 | 14 |
| 15 | `0x40040059` | `0x000f02dc` | 1 | 89 | 4 | 1708800 | 732000 | 15 |
| 16 | `0x4004005e` | `0x001002f8` | 1 | 94 | 4 | 1804800 | 760000 | 16 |

### GOLD — domain 1, CPU4

| Row | freq_raw | volt_raw | src | lval | core_count | freq (kHz) | volt (µV) | vc |
|---:|---|---|---:|---:|---:|---:|---:|---:|
| 0 | `0x40040025` | `0x0000024c` | 1 | 37 | 4 | 710400 | 588000 | 0 |
| 1 | `0x4004002b` | `0x00010264` | 1 | 43 | 4 | 825600 | 612000 | 1 |
| 2 | `0x40040031` | `0x00020278` | 1 | 49 | 4 | 940800 | 632000 | 2 |
| 3 | `0x40040037` | `0x0003028c` | 1 | 55 | 4 | 1056000 | 652000 | 3 |
| 4 | `0x4004003d` | `0x000402a0` | 1 | 61 | 4 | 1171200 | 672000 | 4 |
| 5 | `0x40040043` | `0x000502b0` | 1 | 67 | 4 | 1286400 | 688000 | 5 |
| 6 | `0x40040048` | `0x000602bc` | 1 | 72 | 4 | 1382400 | 700000 | 6 |
| 7 | `0x4004004d` | `0x000702d0` | 1 | 77 | 4 | 1478400 | 720000 | 7 |
| 8 | `0x40040052` | `0x000802e0` | 1 | 82 | 4 | 1574400 | 736000 | 8 |
| 9 | `0x40040057` | `0x000902f0` | 1 | 87 | 4 | 1670400 | 752000 | 9 |
| 10 | `0x4004005c` | `0x000a0304` | 1 | 92 | 4 | 1766400 | 772000 | 10 |
| 11 | `0x40040061` | `0x000b0320` | 1 | 97 | 4 | 1862400 | 800000 | 11 |
| 12 | `0x40040066` | `0x000c032c` | 1 | 102 | 4 | 1958400 | 812000 | 12 |
| 13 | `0x4004006b` | `0x000d0344` | 1 | 107 | 4 | 2054400 | 836000 | 13 |
| 14 | `0x40040070` | `0x000e0354` | 1 | 112 | 4 | 2150400 | 852000 | 14 |
| 15 | `0x40040075` | `0x000f036c` | 1 | 117 | 4 | 2246400 | 876000 | 15 |
| 16 | `0x4004007a` | `0x0010037c` | 1 | 122 | 4 | 2342400 | 892000 | 16 |
| 17 | `0x4004007e` | `0x00110390` | 1 | 126 | 4 | 2419200 | 912000 | 17 |

### PRIME — domain 2, CPU7

| Row | freq_raw | volt_raw | src | lval | core_count | freq (kHz) | volt (µV) | vc |
|---:|---|---|---:|---:|---:|---:|---:|---:|
| 0 | `0x4004002c` | `0x00000240` | 1 | 44 | 4 | 844800 | 576000 | 0 |
| 1 | `0x40040032` | `0x00010254` | 1 | 50 | 4 | 960000 | 596000 | 1 |
| 2 | `0x40040038` | `0x00020260` | 1 | 56 | 4 | 1075200 | 608000 | 2 |
| 3 | `0x4004003e` | `0x00030270` | 1 | 62 | 4 | 1190400 | 624000 | 3 |
| 4 | `0x40040044` | `0x0004027c` | 1 | 68 | 4 | 1305600 | 636000 | 4 |
| 5 | `0x40040049` | `0x0005028c` | 1 | 73 | 4 | 1401600 | 652000 | 5 |
| 6 | `0x4004004f` | `0x000602a0` | 1 | 79 | 4 | 1516800 | 672000 | 6 |
| 7 | `0x40040055` | `0x000702b0` | 1 | 85 | 4 | 1632000 | 688000 | 7 |
| 8 | `0x4004005b` | `0x000802c4` | 1 | 91 | 4 | 1747200 | 708000 | 8 |
| 9 | `0x40040061` | `0x000902d8` | 1 | 97 | 4 | 1862400 | 728000 | 9 |
| 10 | `0x40040067` | `0x000a02ec` | 1 | 103 | 4 | 1977600 | 748000 | 10 |
| 11 | `0x4004006c` | `0x000b02fc` | 1 | 108 | 4 | 2073600 | 764000 | 11 |
| 12 | `0x40040071` | `0x000c0320` | 1 | 113 | 4 | 2169600 | 800000 | 12 |
| 13 | `0x40040076` | `0x000d0328` | 1 | 118 | 4 | 2265600 | 808000 | 13 |
| 14 | `0x4004007b` | `0x000e033c` | 1 | 123 | 4 | 2361600 | 828000 | 14 |
| 15 | `0x40040080` | `0x000f0350` | 1 | 128 | 4 | 2457600 | 848000 | 15 |
| 16 | `0x40040085` | `0x00100368` | 1 | 133 | 4 | 2553600 | 872000 | 16 |
| 17 | `0x4004008a` | `0x00110380` | 1 | 138 | 4 | 2649600 | 896000 | 17 |
| 18 | `0x4004008f` | `0x00120394` | 1 | 143 | 4 | 2745600 | 916000 | 18 |
| 19 | `0x40040094` | `0x001303ac` | 1 | 148 | 4 | 2841600 | 940000 | 19 |
| 20 | `0x400300a6` | `0x00140400` | 1 | 166 | 3 | 3187200 | 1024000 | 20 |
| 21 | `0x400400a6` | `0x00150400` | 1 | 166 | 4 | 3187200 | 1024000 | 21 |

**Unique raw tuples: 57 total** — LITTLE 17, GOLD 18, PRIME 22. Correction to the earlier preliminary count: PRIME has 22 distinct raw pairs, because row 21 differs from row 20 in both `core_count` and `vc`, even though the decoded frequency and voltage are equal.

## PRIME special pair

| Row | freq_raw | volt_raw | core_count | freq (kHz) | volt (µV) | vc |
|---:|---|---|---:|---:|---:|---:|
| 20 | `0x400300a6` | `0x00140400` | 3 | 3187200 | 1024000 | 20 |
| 21 | `0x400400a6` | `0x00150400` | 4 | 3187200 | 1024000 | 21 |

These are not duplicates at the raw-record level. The driver's parser explicitly reads `core_count` and contains special handling for a transition where core count differs from the domain maximum. Preserve both records in any future table/patch logic; do not collapse them solely because frequency and voltage decode equally.

## Reboot comparison

PRE and POST captures contain 120 rows each and all 120 `freq_raw`/`volt_raw` pairs match exactly. The driver reads the EPSS MMIO LUT into an in-memory snapshot during initialization using `readl_relaxed()`; sysfs `cat` reads that saved snapshot.

## Important for future ZIP module

This document is a decoded reference only. It does **not** establish a safe method for writing EPSS hardware LUT registers. The current diagnostic overlay only reads and exposes the data. A future stock-table mechanism must be designed separately, preserving core-count semantics and validating the target driver's supported update path before any write is attempted.
