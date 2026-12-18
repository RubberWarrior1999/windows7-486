#!/bin/bash
set -euo pipefail
task_root=/mnt/c/Users/user/Downloads/windows7-overdrive-acpi
exec /usr/bin/python3 "$task_root/extract_oobe_diagnostics.py"
