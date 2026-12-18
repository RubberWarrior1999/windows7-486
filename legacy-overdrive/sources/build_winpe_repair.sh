#!/bin/bash
set -euo pipefail
task_root=/mnt/c/Users/user/Downloads/windows7-overdrive-acpi
task_cross=/mnt/c/Users/user/Downloads/vista-overdrive-acpi/clean-lfh-20261007/cross/root
task_tools=/mnt/c/Users/user/Downloads/vista-overdrive-acpi/tools/root
export LD_LIBRARY_PATH="$task_tools/usr/lib/x86_64-linux-gnu"
task_out="$task_root/work/winlogon-integration/maintenance"
mkdir -p "$task_out"
"$task_cross/usr/lib/gcc/i686-w64-mingw32/13-win32/cc1" -quiet -Os -march=i486 -mno-sse -mno-sse2 -mno-mmx \
  -ffreestanding -fno-builtin -fno-stack-protector -fno-asynchronous-unwind-tables \
  -I "$task_cross/usr/share/mingw-w64/include" -I "$task_cross/usr/lib/gcc/i686-w64-mingw32/13-win32/include" \
  "$task_root/winpe_winlogon_repair.c" -o "$task_out/repair.s"
"$task_root/tools/cross/usr/bin/i686-w64-mingw32-as" "$task_out/repair.s" -o "$task_out/repair.o"
"$task_root/tools/cross/usr/bin/i686-w64-mingw32-ld" --subsystem windows:6.0 --entry '_entry@0' --disable-auto-import \
  -L "$task_cross/usr/i686-w64-mingw32/lib" "$task_out/repair.o" -lkernel32 -luser32 -ladvapi32 -o "$task_out/repair.exe"
if [ "${1:-new}" = refresh ]; then
  test -e "$task_out/boot.wim"
else
  test ! -e "$task_out/boot.wim"
  "$task_tools/usr/bin/wimlib-imagex" export "$task_root/work/source/sources/boot.wim" 2 "$task_out/boot.wim" --compress=LZX --threads=2
fi
printf '[LaunchApp]\r\nAppPath = %%SYSTEMROOT%%\\System32\\odwlrepair.exe\r\n' > "$task_out/winpeshl.ini"
"$task_tools/usr/bin/wimlib-imagex" update "$task_out/boot.wim" 1 <<EOF
add "$task_out/repair.exe" /Windows/System32/odwlrepair.exe
add "$task_out/winpeshl.ini" /Windows/System32/winpeshl.ini
EOF
"$task_tools/usr/bin/wimlib-imagex" info "$task_out/boot.wim" 1 --boot
"$task_tools/usr/bin/wimlib-imagex" verify "$task_out/boot.wim"
mkdir -p "$task_out/readback"
"$task_tools/usr/bin/wimlib-imagex" extract "$task_out/boot.wim" 1 /Windows/System32/odwlrepair.exe \
  --dest-dir="$task_out/readback" --no-acls --no-attributes
cmp "$task_out/repair.exe" "$task_out/readback/odwlrepair.exe"
