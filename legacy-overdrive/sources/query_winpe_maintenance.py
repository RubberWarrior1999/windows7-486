"""Read-only QEMU maintenance diagnostics (status and CPU registers)."""
from pathlib import Path
import json,socket
OUT=Path('/mnt/c/Users/user/Downloads/windows7-overdrive-acpi/work/winlogon-integration/maintenance')
with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as connection:
    connection.settimeout(5)
    connection.connect('/tmp/overdrive-winlogon-maintenance-qmp.sock')
    stream=connection.makefile('rwb',buffering=0)
    def response():
        while True:
            data=json.loads(stream.readline())
            if 'return' in data or 'error' in data:return data
    greeting=json.loads(stream.readline())
    stream.write(b'{"execute":"qmp_capabilities"}\n');response()
    for command in [dict(execute='query-status'),dict(execute='query-blockstats'),
                    dict(execute='human-monitor-command',arguments={'command-line':'info registers'})]:
        stream.write(json.dumps(command).encode()+b'\n')
        print(json.dumps(response()),flush=True)
