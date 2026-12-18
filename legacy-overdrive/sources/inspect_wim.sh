#!/bin/bash
set -euo pipefail
task_root=/mnt/c/Users/user/Downloads/windows7-overdrive-acpi
task_tools=/mnt/c/Users/user/Downloads/vista-overdrive-acpi/tools/root
export LD_LIBRARY_PATH="$task_tools/usr/lib/x86_64-linux-gnu"
task_wim="$task_tools/usr/bin/wimlib-imagex"
mkdir -p "$task_root/work/components"
for task_kind in boot install; do
    "$task_wim" info "$task_root/work/source/sources/$task_kind.wim" --xml > "$task_root/work/$task_kind-info.xml"
done
for task_index in 1 2; do
    mkdir -p "$task_root/work/components/boot/$task_index"
    "$task_wim" extract "$task_root/work/source/sources/boot.wim" "$task_index" \
      '/Windows/System32/hal*.dll' '/Windows/System32/ntdll.dll' \
      '/Windows/System32/ntoskrnl.exe' '/Windows/System32/ntkrnlpa.exe' \
      '/Windows/System32/mcupdate_GenuineIntel.dll' \
      '/Windows/System32/config/SOFTWARE' '/Windows/System32/config/SYSTEM' \
      '/Windows/System32/winpeshl.ini' '/sources/winsetup.dll' \
      --nullglob --preserve-dir-structure --no-acls --no-attributes \
      --dest-dir="$task_root/work/components/boot/$task_index"
done
mkdir -p "$task_root/work/components/install/5"
"$task_wim" extract "$task_root/work/source/sources/install.wim" 5 \
  '/Windows/System32/hal*.dll' '/Windows/System32/ntdll.dll' \
  '/Windows/System32/ntoskrnl.exe' '/Windows/System32/ntkrnlpa.exe' \
  '/Windows/System32/mcupdate_GenuineIntel.dll' \
  '/Windows/System32/config/SOFTWARE' '/Windows/System32/config/SYSTEM' \
  '/Windows/System32/DriverStore/FileRepository/hal.inf*/hal*.dll' \
  '/Windows/winsxs/x86_microsoft-windows-ntdll_*/ntdll.dll' \
  --nullglob --preserve-dir-structure --no-acls --no-attributes \
  --dest-dir="$task_root/work/components/install/5"
