#!/bin/bash
set -euo pipefail
task_root=/mnt/c/Users/user/Downloads/windows7-overdrive-acpi
task_tools=/mnt/c/Users/user/Downloads/vista-overdrive-acpi/tools/root
export LD_LIBRARY_PATH="$task_tools/usr/lib/x86_64-linux-gnu"
task_wim="$task_tools/usr/bin/wimlib-imagex"
test ! -e "$task_root/work/patched/boot.wim"
test ! -e "$task_root/work/patched/install.wim"
"$task_wim" export "$task_root/work/source/sources/boot.wim" all "$task_root/work/patched/boot.wim" --compress=LZX --threads=2
"$task_wim" export "$task_root/work/source/sources/install.wim" 5 "$task_root/work/patched/install.wim" --compress=LZX --threads=2
for task_pair in boot:1 boot:2 install:5; do
  task_kind=${task_pair%:*}
  task_index=${task_pair#*:}
  task_output_index=$task_index
  if [ "$task_kind" = install ]; then task_output_index=1; fi
  task_commands="$task_root/work/patched/$task_kind-$task_index-update.txt"
  cat > "$task_commands" <<EOF
add "$task_root/work/patched/halacpi-tsc.dll" /Windows/System32/halacpi.dll
add "$task_root/work/patched/halacpi-tsc.dll" /Windows/System32/hal.dll
add "$task_root/work/patched/halacpi-tsc.dll" /Windows/System32/halacpi-tsc.dll
add "$task_root/work/patched/hives/$task_kind/$task_index/SOFTWARE" /Windows/System32/config/SOFTWARE
add "$task_root/work/patched/hives/$task_kind/$task_index/SYSTEM" /Windows/System32/config/SYSTEM
add "$task_root/work/patched/hives/$task_kind/$task_index/BCD-Template" /Windows/System32/config/BCD-Template
rename /Windows/System32/mcupdate_GenuineIntel.dll /Windows/System32/mcupdate_GenuineIntel.dll.overdrive-original
EOF
  if [ "$task_kind:$task_index" = boot:2 ]; then
    printf 'add "%s" /sources/winsetup.dll\n' "$task_root/work/patched/boot2/winsetup.dll" >> "$task_commands"
  fi
  "$task_wim" update "$task_root/work/patched/$task_kind.wim" "$task_output_index" < "$task_commands"
done
"$task_wim" info "$task_root/work/patched/boot.wim" 2 --boot
"$task_wim" verify "$task_root/work/patched/boot.wim"
"$task_wim" verify "$task_root/work/patched/install.wim"
"$task_wim" info "$task_root/work/patched/boot.wim" --xml > "$task_root/work/patched/boot-info.xml"
"$task_wim" info "$task_root/work/patched/install.wim" --xml > "$task_root/work/patched/install-info.xml"
