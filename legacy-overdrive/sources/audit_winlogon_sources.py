"""WSL, read-only: enumerate/extract every Winlogon payload in current WIMs."""
from pathlib import Path
import hashlib, json, os, subprocess

ROOT = Path('/mnt/c/Users/user/Downloads/windows7-overdrive-acpi')
TOOLS = ROOT.parent / 'vista-overdrive-acpi/tools/root'
ENV = dict(os.environ, LD_LIBRARY_PATH=str(TOOLS/'usr/lib/x86_64-linux-gnu'))
WIM = str(TOOLS/'usr/bin/wimlib-imagex')
OUT = ROOT/'work/winlogon-integration'
OUT.mkdir(exist_ok=True)
rows = []
for label, relative, indices in [
    ('install', 'work/patched/install.wim', [1]),
    ('boot-base', 'work/patched/boot.wim', [1, 2]),
    ('boot-standard', 'work/paging-standard/boot.wim', [1, 2]),
]:
    image = ROOT/relative
    for index in indices:
        listing = subprocess.check_output([WIM, 'dir', str(image), str(index)], env=ENV, text=True)
        matches = [line.strip() for line in listing.splitlines()
                   if line.strip().startswith('/') and line.strip().lower().endswith('/winlogon.exe')]
        if not matches:
            raise ValueError(f'No Winlogon in {label}/{index}')
        for number, path in enumerate(matches):
            destination = OUT/'originals'/label/str(index)/str(number)
            destination.mkdir(parents=True, exist_ok=True)
            subprocess.run([WIM, 'extract', str(image), str(index), path,
                            '--dest-dir='+str(destination), '--no-acls', '--no-attributes'],
                           env=ENV, check=True, stdout=subprocess.DEVNULL)
            files = [p for p in destination.iterdir() if p.is_file()]
            if len(files) != 1:
                raise ValueError('Ambiguous extraction')
            binary = files[0]
            row = dict(label=label, image=relative, index=index, path=path,
                       extracted=binary.relative_to(ROOT).as_posix(), bytes=binary.stat().st_size,
                       sha256=hashlib.sha256(binary.read_bytes()).hexdigest())
            rows.append(row)
            print(json.dumps(row), flush=True)
(OUT/'source-audit.json').write_text(json.dumps(rows, indent=2))
