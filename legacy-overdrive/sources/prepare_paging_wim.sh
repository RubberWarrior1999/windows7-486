#!/bin/bash
set -euo pipefail
task_root=/mnt/c/Users/user/Downloads/windows7-overdrive-acpi
task_tools=/mnt/c/Users/user/Downloads/vista-overdrive-acpi/tools/root
export LD_LIBRARY_PATH="$task_tools/usr/lib/x86_64-linux-gnu"
task_wim="$task_tools/usr/bin/wimlib-imagex"
case "${1:-direct}" in
  direct) task_output="$task_root/work/paging" ;;
  standard) task_output="$task_root/work/paging-standard" ;;
  *) exit 2 ;;
esac
mkdir -p "$task_output/original"
"$task_wim" extract "$task_root/work/patched/boot.wim" 2 \
  /Windows/System32/wpeutil.exe \
  --no-acls --no-attributes --preserve-dir-structure --dest-dir="$task_output/original"
test ! -e "$task_output/boot.wim"
cp "$task_root/work/patched/boot.wim" "$task_output/boot.wim"
cat > "$task_output/winpeshl.ini" <<'EOF'
[LaunchApp]
AppPath = %SYSTEMROOT%\System32\odboot.exe
EOF
"$task_wim" update "$task_output/boot.wim" 2 <<EOF
add "$task_root/work/patched/odboot.exe" /Windows/System32/odboot.exe
add "$task_output/winpeshl.ini" /Windows/System32/winpeshl.ini
EOF
"$task_wim" verify "$task_output/boot.wim"
"$task_wim" extract "$task_output/boot.wim" 2 /Windows/System32/odboot.exe /Windows/System32/winpeshl.ini \
  --no-acls --no-attributes --preserve-dir-structure --dest-dir="$task_output/readback"
