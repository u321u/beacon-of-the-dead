# full-quality builds, one Blender at a time; stops if free memory is under 2 GB. sh build_v4.sh ironhide ammo ...
for k in "$@"; do
  f=$(powershell -NoProfile -Command "[int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1024)" | tr -d '\r')
  [ "$f" -lt 2048 ] && { echo "STOPPED before $k: $f MB free"; exit 1; }
  s=$(date +%s); "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python make_machines_v4.py -- $k --size 2048 --samples 6 > perk_machines/v4_$k.log 2>&1
  grep -q PERK_OK perk_machines/v4_$k.log || { echo "FAILED $k"; grep -E "Error|line [0-9]+" perk_machines/v4_$k.log | tail -4; exit 1; }
  echo "$(grep PERK_OK perk_machines/v4_$k.log | cut -c1-160) $(( $(date +%s) - s ))s"
done
