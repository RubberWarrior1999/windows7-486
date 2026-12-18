"""Read-only installed-volume preflight; never mounts or writes the guest disk."""
from pathlib import Path
import datetime, hashlib, json, os, subprocess
ROOT = Path('/mnt/c/Users/user/Downloads/windows7-overdrive-acpi')
TOOLS = ROOT.parent/'vista-overdrive-acpi/tools/root/usr'
ENV = dict(os.environ, LD_LIBRARY_PATH=str(TOOLS/'lib/x86_64-linux-gnu'))
DISK = ROOT/'vm/overdrive-256/disk.img'
OUT = ROOT/'work/winlogon-integration/installed-preflight'
OUT.mkdir(exist_ok=True)
paths = ['/Windows/System32/winlogon.exe',
         '/Windows/winsxs/x86_microsoft-windows-winlogon_31bf3856ad364e35_6.1.7601.17514_none_71ca6b0233339500/winlogon.exe']
loop = subprocess.check_output(['/usr/sbin/losetup', '--find', '--show', '--read-only',
    '--offset', '1048576', '--sizelimit', '21471690752', str(DISK)], text=True).strip()
report = dict(observed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
              guest_disk_written=False, files=[])
try:
    info = json.loads(subprocess.check_output(['/usr/sbin/losetup', '--json', '--list', loop]))['loopdevices']
    assert len(info) == 1 and info[0]['ro'] and info[0]['offset'] == 1048576
    assert info[0]['back-file'] in (str(DISK), str(DISK).removeprefix('/mnt/c'))
    result = subprocess.run([str(TOOLS/'bin/ntfsinfo'), '-m', loop], env=ENV, capture_output=True)
    (OUT/'volume-info.log').write_bytes(result.stdout+result.stderr)
    report['volume_info_exit_code'] = result.returncode
    for number, path in enumerate(paths):
        result = subprocess.run([str(TOOLS/'bin/ntfscat'), loop, path], env=ENV, capture_output=True, check=True)
        original = OUT/f'original-{number}.exe'
        if original.exists() and original.read_bytes() != result.stdout:
            raise ValueError('Preserved original differs; refusing overwrite')
        original.write_bytes(result.stdout)
        digest = hashlib.sha256(result.stdout).hexdigest()
        assert digest == 'be40e84a824cb201f9c54db4f860f3937630fda3423940d44fcf4ac5dff44271'
        report['files'].append(dict(path=path, bytes=len(result.stdout), sha256=digest))
        info_result = subprocess.run([str(TOOLS/'bin/ntfsinfo'), '-F', path, loop], env=ENV, capture_output=True)
        (OUT/f'file-info-{number}.log').write_bytes(info_result.stdout+info_result.stderr)
finally:
    subprocess.run(['/usr/sbin/losetup', '--detach', loop], check=True)
(OUT/'report.json').write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))
