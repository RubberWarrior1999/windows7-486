"""Inventory the supplied ISO and extract immutable input files; never edit it."""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'tools' / 'python'))
import pycdlib


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def main():
    source = Path(sys.argv[1]).resolve(strict=True)
    destination = ROOT / 'work' / 'source'
    destination.mkdir(parents=True, exist_ok=True)
    iso = pycdlib.PyCdlib()
    iso.open(str(source))
    records = []
    namespace = 'udf_path' if iso.has_udf() else 'iso_path'
    for directory, subdirs, files in iso.walk(**{namespace: '/'}):
        for name in files:
            path = directory.rstrip('/') + '/' + name
            records.append(path)
    wanted = {'/SOURCES/BOOT.WIM;1', '/SOURCES/INSTALL.WIM;1',
              '/SOURCES/WINSETUP.DLL;1', '/SOURCES/SETUP.EXE;1',
              '/BOOTMGR;1', '/BOOT/BCD;1', '/BOOT/ETFSBOOT.COM;1',
              '/SOURCES/EI.CFG;1', '/AUTOUNATTEND.XML;1'}
    extracted = []
    for path in records:
        if path.upper().split(';')[0] + ';1' not in wanted:
            continue
        target = destination / path.lstrip('/').split(';')[0].lower()
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            raise FileExistsError(target)
        iso.get_file_from_iso(str(target), **{namespace: path})
        extracted.append({'iso_path': path, 'path': str(target),
                          'bytes': target.stat().st_size, 'sha256': sha(target)})
    report = {'source_iso': str(source), 'bytes': source.stat().st_size,
              'sha256': sha(source), 'files': records, 'extracted': extracted,
              'source_modified': False, 'namespace': namespace}
    (ROOT / 'source-inventory.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    iso.close()
    print(json.dumps({k: report[k] for k in ['source_iso', 'bytes', 'sha256', 'extracted']}, indent=2))


if __name__ == '__main__':
    main()
