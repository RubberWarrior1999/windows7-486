#!/bin/bash
set -euo pipefail
task_root=/mnt/c/Users/user/Downloads/windows7-overdrive-acpi
task_cross=/mnt/c/Users/user/Downloads/vista-overdrive-acpi/clean-lfh-20261007/cross/root
export LD_LIBRARY_PATH=/mnt/c/Users/user/Downloads/vista-overdrive-acpi/tools/root/usr/lib/x86_64-linux-gnu
"$task_cross/usr/lib/gcc/i686-w64-mingw32/13-win32/cc1" -quiet -Os -march=i486 -mno-sse -mno-sse2 -mno-mmx \
  -ffreestanding -fno-builtin -fno-stack-protector -fno-asynchronous-unwind-tables \
  -I "$task_cross/usr/share/mingw-w64/include" \
  -I "$task_cross/usr/lib/gcc/i686-w64-mingw32/13-win32/include" \
  "$task_root/odboot.c" -o "$task_root/work/patched/odboot.s"
"$task_root/tools/cross/usr/bin/i686-w64-mingw32-as" "$task_root/work/patched/odboot.s" -o "$task_root/work/patched/odboot.o"
"$task_root/tools/cross/usr/bin/i686-w64-mingw32-ld" --subsystem windows:6.0 --entry '_entry@0' --disable-auto-import \
  -L "$task_cross/usr/i686-w64-mingw32/lib" "$task_root/work/patched/odboot.o" \
  -lkernel32 -luser32 -o "$task_root/work/patched/odboot.exe"
