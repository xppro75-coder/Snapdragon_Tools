#!/system/bin/sh
# Read-only Mi 12X CPUFreq/EPSS state collector.
OUT="/sdcard/epss_cpu_state.txt"
[ -n "$1" ] && OUT="$1"
exec >"$OUT" 2>&1

echo "=== DEVICE ==="
date
uname -a
getprop ro.product.device
getprop ro.build.fingerprint
getprop ro.boot.slot_suffix
cat /proc/cmdline 2>/dev/null

echo
echo "=== CPUFREQ POLICIES (normal + boost tables) ==="
for p in /sys/devices/system/cpu/cpufreq/policy*; do
    [ -d "$p" ] || continue
    echo
    echo "### $p"
    for a in related_cpus affected_cpus scaling_driver scaling_governor \
        scaling_available_frequencies scaling_boost_frequencies \
        cpuinfo_min_freq cpuinfo_max_freq scaling_min_freq scaling_max_freq \
        scaling_cur_freq; do
        if [ -r "$p/$a" ]; then
            echo "[$a]"
            cat "$p/$a"
        fi
    done
done

echo
echo "=== DCVSH LIMIT ATTRIBUTES (if exposed) ==="
for c in 0 4 7; do
    f="/sys/devices/system/cpu/cpu$c/cpufreq/dcvsh_freq_limit"
    if [ -r "$f" ]; then
        echo "cpu$c: $(cat "$f")"
    fi
done

echo
echo "=== THERMAL ZONES ==="
for z in /sys/class/thermal/thermal_zone*; do
    [ -d "$z" ] || continue
    echo "### $z"
    [ -r "$z/type" ] && cat "$z/type"
    [ -r "$z/temp" ] && cat "$z/temp"
done

echo
echo "=== EPSS / CPUFREQ KERNEL LOG ==="
dmesg 2>&1 | grep -E 'EPSS_LUT|qcom-cpufreq-hw|CPUFREQ-HW|dcvsh|Skip: Index'
echo
echo "=== END ==="
echo "Saved: $OUT"
