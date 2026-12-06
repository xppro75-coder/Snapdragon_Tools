#!/usr/bin/env python3
"""Insert read-only raw EPSS LUT logging into the pinned Qualcomm cpufreq driver."""
from pathlib import Path

path = Path("kernel/drivers/cpufreq/qcom-cpufreq-hw.c")
source = path.read_text()
marker = "EPSS_LUT_RAW cpu=%u"
if marker in source:
    raise SystemExit("Refusing to instrument twice: EPSS_LUT_RAW already exists")

old_decl = "\tu32 vc;\n"
new_decl = "\tu32 vc, raw_freq, raw_volt;\n"
if source.count(old_decl) != 1:
    raise SystemExit("Unexpected driver layout: expected exactly one 'u32 vc;' declaration")
source = source.replace(old_decl, new_decl, 1)

anchor = "\tprev_cc = 0;\n\n\tfor (i = 0; i < lut_max_entries; i++) {"
if source.count(anchor) != 1:
    raise SystemExit("Unexpected driver layout: LUT loop anchor not unique")

dump = r"""
	/*
	 * Diagnostic-only: dump every raw EPSS LUT row before the normal
	 * cpufreq parser applies its duplicate-frequency termination rule.
	 * This loop only reads MMIO registers and emits log messages.
	 */
	for (i = 0; i < lut_max_entries; i++) {
		raw_freq = readl_relaxed(base_freq + i * lut_row_size);
		raw_volt = readl_relaxed(base_volt + i * lut_row_size);
		src = (raw_freq & GENMASK(31, 30)) >> 30;
		lval = raw_freq & GENMASK(7, 0);
		core_count = CORE_COUNT_VAL(raw_freq);
		volt = (raw_volt & GENMASK(11, 0)) * 1000;
		vc = raw_volt & GENMASK(21, 16);
		cur_freq = src ? c->xo_rate * lval / 1000 :
				c->cpu_hw_rate / 1000;
		dev_info(dev,
			 "EPSS_LUT_RAW cpu=%u row=%u raw_freq=0x%08x raw_volt=0x%08x src=%u lval=%u decoded_freq_khz=%u core_count=%u decoded_voltage_uv=%u vc=%u\n",
			 cpumask_first(&c->related_cpus), i, raw_freq, raw_volt,
			 src, lval, cur_freq, core_count, volt, vc);
	}

	"""
source = source.replace(anchor, dump + anchor, 1)
path.write_text(source)
print("Inserted read-only full-row EPSS LUT logger")
