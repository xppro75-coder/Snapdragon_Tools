#!/system/bin/sh
# Read-only collector for the EPSS diagnostic kernel.
# Run as root. This script does not write to any device node or register.

OUT="${1:-/sdcard/Download/EPSS_Probe_0.1}"
mkdir -p "$OUT" || exit 1

{
    echo "=== DEVICE ==="
    getprop ro.product.device
    getprop ro.build.fingerprint
    getprop ro.boot.slot_suffix
    echo
    echo "=== KERNEL ==="
    uname -a
    cat /proc/version
    echo
    echo "=== CPUFREQ AVAILABLE TABLES (kHz) ==="
    for cpu in 0 4 7; do
        f="/sys/devices/system/cpu/cpu${cpu}/cpufreq/scaling_available_frequencies"
        echo "CPU${cpu}:"
        if [ -r "$f" ]; then cat "$f"; else echo "MISSING: $f"; fi
    done
    echo
    echo "=== CPUFREQ POLICY LIMITS (kHz; informational only) ==="
    for policy in 0 4 7; do
        d="/sys/devices/system/cpu/cpufreq/policy${policy}"
        echo "POLICY${policy}"
        for n in scaling_min_freq scaling_max_freq cpuinfo_min_freq cpuinfo_max_freq; do
            [ -r "$d/$n" ] && printf '%s=' "$n" && cat "$d/$n"
        done
    done
    echo
    echo "=== EPSS RAW LUT LOG ==="
    dmesg | grep -E 'EPSS_(RAW|DUMP_)' || true
} > "$OUT/epss_probe.txt"

sha256sum "$OUT/epss_probe.txt" > "$OUT/SHA256SUMS"
echo "Saved read-only probe report: $OUT/epss_probe.txt"
