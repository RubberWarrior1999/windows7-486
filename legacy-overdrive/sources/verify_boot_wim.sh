#!/bin/bash
set -euo pipefail
task_root=/mnt/c/Users/user/Downloads/windows7-overdrive-acpi
task_tools=/mnt/c/Users/user/Downloads/vista-overdrive-acpi/tools/root
export LD_LIBRARY_PATH="$task_tools/usr/lib/x86_64-linux-gnu"
for task_index in 1 2; do
  mkdir -p "$task_root/work/verify-boot/$task_index"
  "$task_tools/usr/bin/wimlib-imagex" extract "$task_root/work/patched/boot.wim" "$task_index" \
    /Windows/System32/halacpi-tsc.dll /Windows/System32/halacpi.dll /Windows/System32/hal.dll \
    /Windows/System32/ntdll.dll /Windows/System32/config/SOFTWARE /Windows/System32/config/SYSTEM \
    /Windows/System32/config/BCD-Template '/sources/winsetup.dll' \
    --nullglob --preserve-dir-structure --no-acls --no-attributes \
    --dest-dir="$task_root/work/verify-boot/$task_index"
done
