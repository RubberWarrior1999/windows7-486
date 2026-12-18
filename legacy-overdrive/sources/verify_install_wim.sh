#!/bin/bash
set -euo pipefail
task_root=/mnt/c/Users/user/Downloads/windows7-overdrive-acpi
task_tools=/mnt/c/Users/user/Downloads/vista-overdrive-acpi/tools/root
export LD_LIBRARY_PATH="$task_tools/usr/lib/x86_64-linux-gnu"
mkdir -p "$task_root/work/verify-install"
"$task_tools/usr/bin/wimlib-imagex" extract "$task_root/work/patched/install.wim" 1 \
    /Windows/System32/halacpi-tsc.dll /Windows/System32/halacpi.dll /Windows/System32/hal.dll \
    /Windows/System32/ntdll.dll /Windows/System32/config/SOFTWARE /Windows/System32/config/SYSTEM \
    /Windows/System32/config/BCD-Template \
    /Windows/System32/mcupdate_GenuineIntel.dll.overdrive-original \
    --preserve-dir-structure --no-acls --no-attributes \
    --dest-dir="$task_root/work/verify-install"
if "$task_tools/usr/bin/wimlib-imagex" dir "$task_root/work/patched/install.wim" 1 \
    /Windows/System32/mcupdate_GenuineIntel.dll; then
    echo 'Unexpected enabled microcode loader' >&2
    exit 1
fi
