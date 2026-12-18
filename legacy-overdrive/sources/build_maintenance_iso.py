"""Build a small stock WinPE maintenance CD, separate from the candidate ISO."""
from pathlib import Path
import argparse, hashlib, json, os, sys
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT/'tools/python'))
import pycdlib
OUT = ROOT/'work/winlogon-integration/maintenance'
OUT.mkdir(exist_ok=True)
parser = argparse.ArgumentParser()
parser.add_argument('--payload-header', action='store_true')
parser.add_argument('--refresh',action='store_true')
args = parser.parse_args()
if args.payload_header:
    items = [('original_payload', ROOT/'work/oobe-diagnosis/winlogon.exe',
              'be40e84a824cb201f9c54db4f860f3937630fda3423940d44fcf4ac5dff44271'),
             ('replacement_payload', OUT.parent/'winlogon.exe',
              'a75fd3213f5e8d2eddd3109bf9bf48bbd3f7a96862ae9e457c47b44cbd682692')]
    with (OUT.parent/'repair-payloads.h').open('x') as stream:
        for name, source, expected in items:
            data = source.read_bytes()
            assert hashlib.sha256(data).hexdigest() == expected
            stream.write('static const BYTE '+name+'[] = {\n')
            for offset in range(0, len(data), 24):
                stream.write(','.join(hex(x) for x in data[offset:offset+24])+',\n')
            stream.write('};\n')
    print('Exact original/signed payload header generated.')
    raise SystemExit
destination = OUT/'winpe-maintenance.iso'
if destination.exists():
    old=json.loads((OUT/'iso-build.json').read_text())
    with destination.open('rb') as stream:actual=hashlib.file_digest(stream,'sha256').hexdigest()
    if not args.refresh or actual!=old['sha256']:raise FileExistsError(destination)
stage=OUT/'winpe-maintenance-building.iso'
if stage.exists():raise FileExistsError(stage)
files = {'/BOOTMGR;1': ROOT/'work/source/bootmgr',
         '/SOURCES/BOOT.WIM;1': OUT/'boot.wim',
         '/BOOT/BCD;1': ROOT/'work/source/boot/bcd',
         '/BOOT/ETFSBOOT.COM;1': ROOT/'work/source/boot/etfsboot.com'}
for source in (ROOT/'work/iso-root/boot').rglob('*'):
    relative=source.relative_to(ROOT/'work/iso-root/boot')
    if source.is_file() and (source.name.lower()=='boot.sdi' or relative.parts[0].lower()=='fonts'):
        key = '/BOOT/'+source.relative_to(ROOT/'work/iso-root/boot').as_posix().upper()+';1'
        files[key] = source
assert any(key.endswith('/BOOT.SDI;1') for key in files)
iso = pycdlib.PyCdlib()
iso.new(interchange_level=3, vol_ident='ODWL_MAINTENANCE')
dirs = set()
for path in files:
    parent = Path(path).parent
    while parent.as_posix() != '/':
        dirs.add(parent.as_posix()); parent = parent.parent
for directory in sorted(dirs, key=lambda x: (x.count('/'), x)):
    iso.add_directory(iso_path=directory)
for name, source in files.items():
    iso.add_file(str(source), iso_path=name)
iso.add_eltorito('/BOOT/ETFSBOOT.COM;1', bootcatfile='/BOOT.CAT;1', boot_load_size=8, boot_info_table=False)
iso.write(str(stage));iso.close()
check = pycdlib.PyCdlib();check.open(str(stage))
with check.open_file_from_iso(iso_path='/SOURCES/BOOT.WIM;1') as stream:
    actual = hashlib.file_digest(stream, 'sha256').hexdigest()
with (OUT/'boot.wim').open('rb') as stream:
    assert actual == hashlib.file_digest(stream, 'sha256').hexdigest()
check.close()
os.replace(stage,destination)
with destination.open('rb') as stream:
    digest = hashlib.file_digest(stream, 'sha256').hexdigest()
report = dict(iso=str(destination), bytes=destination.stat().st_size, sha256=digest,
              winpe_wim_verified_inside_iso=True, stock_winpe_hal=True,
              target_overdrive_configuration_modified=False, contains_no_install_wim=True)
(OUT/'iso-build.json').write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))
