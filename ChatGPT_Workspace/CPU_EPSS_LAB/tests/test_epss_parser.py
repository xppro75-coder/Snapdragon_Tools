import unittest
from tools.parse_epss_dump import parse_lines, compare_baseline

def raw_line(domain=0, cpu=0, row=0, core_count=4, src=2, lval=100,
             freq_khz=1920000, volt_uv=850000, vc=7):
    fr = (src << 30) | (core_count << 16) | lval
    vr = (vc << 16) | (volt_uv // 1000)
    return (f"EPSS_RAW domain={domain} cpu={cpu} row={row} "
            f"freq_raw=0x{fr:08x} volt_raw=0x{vr:08x} "
            f"src={src} lval={lval} core_count={core_count} "
            f"freq_khz={freq_khz} volt_uv={volt_uv} vc={vc} "
            "xo_rate_hz=19200000 cpu_hw_rate_hz=0")

class EpssParserTests(unittest.TestCase):
    def test_decodes_full_raw_row(self):
        row = parse_lines([raw_line()])[0][0]
        self.assertTrue(row["freq_decode_ok"])
        self.assertTrue(row["volt_decode_ok"])
        self.assertEqual(row["driver_class"], "normal")
        self.assertEqual(row["freq_raw"], "0x80040064")

    def test_classifies_boost_flagged_row(self):
        row = parse_lines([raw_line(domain=1, cpu=4, core_count=2)])[1][0]
        self.assertEqual(row["driver_class"], "boost_flagged")

    def test_marks_duplicate_frequency_without_truncating(self):
        rows = parse_lines([
            raw_line(row=0, freq_khz=1920000),
            raw_line(row=1, freq_khz=1920000),
            raw_line(row=2, lval=105, freq_khz=2016000),
        ])[0]
        self.assertEqual(len(rows), 3)
        self.assertTrue(rows[1]["duplicate_prev"])

    def test_detects_raw_decode_mismatch(self):
        line = raw_line().replace("src=2", "src=1")
        self.assertFalse(parse_lines([line])[0][0]["freq_decode_ok"])

    def test_baseline_comparison_reports_missing_and_extra(self):
        rows = [{"freq_khz": 100}, {"freq_khz": 200}, {"freq_khz": 0}]
        result = compare_baseline(rows, [100, 150])
        self.assertEqual(result["missing"], [150])
        self.assertEqual(result["extra"], [200])
        self.assertFalse(result["match"])

if __name__ == "__main__":
    unittest.main()
