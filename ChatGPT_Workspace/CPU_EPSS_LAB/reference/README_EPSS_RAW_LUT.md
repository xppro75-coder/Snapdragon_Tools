# EPSS raw LUT capture — Xiaomi Mi 12X (psyche)

## Milestone

Read-only capture of the Qualcomm EPSS frequency/voltage LUT for all three CPU domains on Xiaomi Mi 12X (psyche, Snapdragon 870 / SM8250).

Two captures were collected around a normal reboot using the diagnostic kernel and compared row-by-row:
- LITTLE / domain 0 / CPU0
- GOLD / domain 1 / CPU4
- PRIME / domain 2 / CPU7

Each domain exposes 40 rows (120 rows total). PRE and POST contain identical `freq_raw` and `volt_raw` values across all 120 rows.

## Original capture files

- [EPSS_PRE_REBOOT.txt](EPSS_PRE_REBOOT.txt)
  - 5,871 bytes
  - SHA-256: `3b8784dc53ccb009fb330739e957fc9e25229922adef9c16561b43a68f54710f`
- [EPSS_POST_REBOOT.txt](EPSS_POST_REBOOT.txt)
  - 5,990 bytes
  - SHA-256: `62d376f97830ddda0de5714ed9ef301e4853f3a9d90e379c8237d22731bfd8fd`

These are preserved as raw source artifacts. Do not edit or normalize them; create decoded tables as separate derived files.

## Device and kernel

- Device: Xiaomi Mi 12X (psyche)
- SoC: Qualcomm Snapdragon 870 / SM8250
- Kernel: `4.19.325-20261206-262e5875-perf+`
- Driver: `qcom-cpufreq-hw`
- Device-tree compatible: `qcom,cpufreq-hw-epss`

## Exact acquisition method

The successful userspace read was through the diagnostic driver's read-only sysfs attributes, not through `dmesg` or `devmem`:

```sh
BASE="/sys/bus/platform/devices/18591000.qcom,cpufreq-hw"

cat "$BASE/epss_raw_lut_domain0"
cat "$BASE/epss_raw_lut_domain1"
cat "$BASE/epss_raw_lut_domain2"
```

Important distinction: `cat` reads the driver's in-memory snapshot. During driver initialization, the diagnostic code populates that snapshot from the EPSS MMIO LUT using `readl_relaxed()`. The sysfs read itself does not trigger a fresh MMIO read.

## Verified driver decoding fields

The diagnostic overlay currently extracts:
- `src = (freq_raw & GENMASK(31, 30)) >> 30`
- `lval = freq_raw & GENMASK(7, 0)`
- `core_count = (freq_raw & GENMASK(18, 16)) >> 16`
- `volt_uv = (volt_raw & GENMASK(11, 0)) * 1000`
- `vc = (volt_raw & GENMASK(21, 16)) >> 16`
- If `src != 0`: `freq_khz = xo_rate_hz * lval / 1000`
- If `src == 0`: `freq_khz = cpu_hw_rate_hz / 1000`

The PRIME row 20 record has a distinct core-count field:
- row 20: `freq_raw=0x400300a6`, `volt_raw=0x00140400`
- row 21: `freq_raw=0x400400a6`, `volt_raw=0x00150400`

Do not discard or modify this row. Its significance is interpreted by the driver's core-count logic and must be preserved in derived tables.

## Scope and safety

This is a read-only diagnostic capture. It does not itself write EPSS LUT registers, CPU frequencies, or voltages. These files are evidence/source data, not an installer or a validated method for changing hardware LUT contents.
