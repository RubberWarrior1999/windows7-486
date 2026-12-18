"""Read logs through our read-only loop device; do not mount or write NTFS."""
import json
import os
from pathlib import Path
import subprocess
import sys
import datetime

root = Path('/mnt/c/Users/user/Downloads/windows7-overdrive-acpi')
expected = str(root/'vm/overdrive-256/disk.img')
loop = '/dev/loop0'
if '--cbs' in sys.argv or '--oobe' in sys.argv:
    loop = subprocess.check_output(['/usr/sbin/losetup', '--find', '--show', '--read-only',
                                    '--offset', '1048576', '--sizelimit', '21471690752',
                                    expected], text=True).strip()
    if not loop.startswith('/dev/loop') or not loop[9:].isdigit():
        raise ValueError('Unexpected loop device name')
info = json.loads(subprocess.check_output(['/usr/sbin/losetup', '--json', '--list', loop]))['loopdevices']
# WSL's kernel records this DrvFS backing path without the /mnt/c mount prefix.
if (len(info) != 1 or info[0]['name'] != loop or not info[0]['ro'] or
        info[0]['offset'] != 1048576 or
        info[0]['back-file'] not in (expected, expected.removeprefix('/mnt/c'))):
    raise ValueError('Read-only loop does not match this experiment partition')
with open(expected, 'rb') as source, open(loop, 'rb') as partition:
    source.seek(1048576)
    expected_start = source.read(32768)
    if expected_start[3:11] != b'NTFS    ' or partition.read(32768) != expected_start:
        raise ValueError('Loop contents do not match the private guest NTFS')
tools = Path('/mnt/c/Users/user/Downloads/vista-overdrive-acpi/tools/root/usr')
env = dict(os.environ, LD_LIBRARY_PATH=str(tools/'lib/x86_64-linux-gnu'))
out = root/'work/night-20261021'
if '--cbs' in sys.argv or '--oobe' in sys.argv:
    out = root/'work'/('cbs-20261021-'+datetime.datetime.now(datetime.timezone.utc).strftime('%H%M%S'))
out.mkdir(exist_ok=True)
paths = ['/Windows/Panther/setupact.log', '/Windows/Panther/setuperr.log',
         '/$WINDOWS.~BT/Sources/Panther/setupact.log', '/$WINDOWS.~BT/Sources/Panther/setuperr.log',
         '/Windows/Panther/UnattendGC/setupact.log', '/Windows/ntbtlog.txt']
if '--cbs' in sys.argv:
    paths = ['/Windows/Logs/CBS/CBS.log', '/Windows/Panther/setupact.log', '/Windows/Panther/setuperr.log']
if '--oobe' in sys.argv:
    paths = ['/Windows/Panther/setupact.log','/Windows/Panther/setuperr.log',
             '/Windows/Panther/UnattendGC/setupact.log','/Windows/Panther/UnattendGC/setuperr.log',
             '/Windows/ntbtlog.txt']
report = []
try:
    for index, path in enumerate(paths):
        result = subprocess.run([str(tools/'bin/ntfscat'), loop, path], env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=45)
        item = {'path': path, 'exit_code': result.returncode, 'bytes': len(result.stdout),
                'stderr': result.stderr.decode(errors='replace')[:1500]}
        if result.returncode == 0:
            if len(result.stdout) > 16*1024*1024:
                raise ValueError('Unexpectedly large diagnostic log')
            destination = out/(str(index)+'-'+path.rsplit('/', 1)[-1])
            destination.write_bytes(result.stdout)
            encoding = 'utf-16' if result.stdout[:2] in (b'\xff\xfe', b'\xfe\xff') else 'utf-8-sig'
            lines = result.stdout.decode(encoding, errors='replace').splitlines()
            item.update(saved=str(destination), tail=lines[-12:])
        report.append(item)
finally:
    subprocess.run(['/usr/sbin/losetup', '--detach', loop], check=True)
(out/'logs-report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print(json.dumps(report, indent=2))
