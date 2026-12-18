#!/bin/bash
set -euo pipefail
task_root=/mnt/c/Users/user/Downloads/windows7-overdrive-acpi
task_tools=/mnt/c/Users/user/Downloads/vista-overdrive-acpi/tools/root
export LD_LIBRARY_PATH="$task_tools/usr/lib/x86_64-linux-gnu"
for task_pair in boot:1 boot:2 install:5; do
  task_kind=${task_pair%:*}
  task_index=${task_pair#*:}
  "$task_tools/usr/bin/wimlib-imagex" extract "$task_root/work/source/sources/$task_kind.wim" "$task_index" \
    /Windows/System32/config/BCD-Template --no-acls --no-attributes --preserve-dir-structure \
    --dest-dir="$task_root/work/components/$task_kind/$task_index"
done
