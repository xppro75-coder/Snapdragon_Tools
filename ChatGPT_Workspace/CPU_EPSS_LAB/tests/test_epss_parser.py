import unittest
from tools.parse_epss_dump import parse_lines

class EpssParserTests(unittest.TestCase):
    def test_decodes_raw_fields_and_normal_class(self):
        # Synthetic parser fixture only; not device OPP or frequency data.
        fr = (2 << 30) | (4 << 16) | 100
        vr = (7 << 16) | 850
        line = (f"EPSS_LUT domain=0 index=0 freq_raw=0x{fr:08x} "
                f"volt_raw=0x{vr:08x} src=2 lval=100 core_count=4 "
                "freq_khz=1920000 volt_uv=850000 vc=7 "
                "xo_rate_hz=19200000 cpu_hw_rate_hz=0")
        row = parse_lines([line])[0][0]
        self.assertTrue(row["freq_decode_ok"])
        self.assertTrue(row["volt_decode_ok"])
        self.assertEqual(row["driver_class"], "normal")
        self.assertEqual(row["freq_raw"], f"0x{fr:08x}")

    def test_classifies_boost_flagged_row(self):
        fr = (2 << 30) | (2 << 16) | 100
        vr = (7 << 16) | 850
        line = (f"EPSS_LUT domain=1 index=0 freq_raw=0x{fr:08x} "
                f"volt_raw=0x{vr:08x} src=2 lval=100 core_count=2 "
                "freq_khz=1920000 volt_uv=850000 vc=7 "
                "xo_rate_hz=19200000 cpu_hw_rate_hz=0")
        self.assertEqual(parse_lines([line])[1][0]["driver_class"], "boost_flagged")

    def test_detects_raw_decode_mismatch(self):
        line = ("EPSS_LUT domain=2 index=0 freq_raw=0x80040064 "
                "volt_raw=0x00070352 src=1 lval=100 core_count=4 "
                "freq_khz=1920000 volt_uv=850000 vc=7 "
                "xo_rate_hz=19200000 cpu_hw_rate_hz=0")
        self.assertFalse(parse_lines([line])[2][0]["freq_decode_ok"])

if __name__ == "__main__":
    unittest.main()
