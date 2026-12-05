#!/system/bin/sh
# Read-only Mi 12X CPUFreq/EPSS and thermal state collector.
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
echo
echo "=== ANDROID POWER / THERMAL SERVICE ==="
settings get global low_power 2>/dev/null
dumpsys thermalservice 2>/dev/null | head -n 250
ps -A 2>/dev/null | grep -iE 'thermal|powerhal|power-hal|franco|fkm' || true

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
echo "=== THERMAL COOLING DEVICE STATES ==="
for c in /sys/class/thermal/cooling_device*; do
    [ -d "$c" ] || continue
    echo "### $c"
    for a in type cur_state max_state min_state; do
        [ -r "$c/$a" ] && echo "$a=$(cat "$c/$a")"
    done
done

echo
echo "=== THERMAL ZONE TO COOLING DEVICE LINKS ==="
for z in /sys/class/thermal/thermal_zone*; do
    [ -d "$z" ] || continue
    for l in "$z"/cdev*; do
        [ -L "$l" ] || continue
        echo "$(basename "$z") -> $(readlink "$l")"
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
echo "=== DCVSH / WALT TRANSIENT LIMIT SAMPLES (50 x 200ms) ==="
i=0
while [ "$i" -lt 50 ]; do
    ts="$(date +%s)"
    for c in 0 4 7; do
        p="/sys/devices/system/cpu/cpu$c/cpufreq"
        cur="<missing>"
        max="<missing>"
        dcvsh="<missing>"
        [ -r "$p/scaling_cur_freq" ] && cur="$(cat "$p/scaling_cur_freq")"
        [ -r "$p/scaling_max_freq" ] && max="$(cat "$p/scaling_max_freq")"
        [ -r "$p/dcvsh_freq_limit" ] && dcvsh="$(cat "$p/dcvsh_freq_limit")"
        echo "sample=$i epoch_s=$ts cpu=$c scaling_cur_freq=$cur scaling_max_freq=$max dcvsh_freq_limit=$dcvsh"
    done
    i=$((i + 1))
    sleep 0.2
done

echo
echo "=== THERMAL ZONES / TRIP POINTS / COOLING MAPS ==="
for z in /sys/class/thermal/thermal_zone*; do
    [ -d "$z" ] || continue
    echo "### $z"
    for a in type temp policy mode; do
        [ -r "$z/$a" ] && echo "$a=$(cat "$z/$a")"
    done
    for f in "$z"/trip_point_*_temp "$z"/trip_point_*_type; do
        [ -r "$f" ] && echo "$(basename "$f")=$(cat "$f")"
    done
    for l in "$z"/cdev*; do
        [ -L "$l" ] || continue
        echo "link $(basename "$l") -> $(readlink "$l")"
        for a in trip_point upper_limit lower_limit weight; do
            [ -r "$l/$a" ] && echo "  $a=$(cat "$l/$a")"
        done
    done
done

echo
echo "=== EPSS / CPUFREQ KERNEL LOG ==="
dmesg 2>&1 | grep -E 'EPSS_RAW|EPSS_LUT|qcom-cpufreq-hw|CPUFREQ-HW|dcvsh|Skip: Index'
echo
echo "=== END ==="
echo "Saved: $OUT"
