"""WSL: append guarded Winlogon updates to cached private WIMs, then verify.

Existing ISO and running VM files are not modified. The old ISO remains the
rollback source until the new ISO is built and independently read back.
"""
from pathlib import Path
import datetime, hashlib, json, os, subprocess

ROOT = Path('/mnt/c/Users/user/Downloads/windows7-overdrive-acpi')
TOOLS = ROOT.parent/'vista-overdrive-acpi/tools/root'
ENV = dict(os.environ, LD_LIBRARY_PATH=str(TOOLS/'usr/lib/x86_64-linux-gnu'))
WIM = str(TOOLS/'usr/bin/wimlib-imagex')
OUT = ROOT/'work/winlogon-integration'
report_path = OUT/'wim-integration.json'
audit = json.loads((OUT/'source-audit.json').read_text())
patch = json.loads((OUT/'patch.json').read_text())
signed = OUT/'winlogon.exe'
unsigned = OUT/'winlogon-unsigned.exe'
target_hash = hashlib.sha256(signed.read_bytes()).hexdigest()
assert hashlib.sha256(unsigned.read_bytes()).hexdigest() == patch['unsigned_sha256']
assert len(patch['isolated_execution_tests']) == 18
report = dict(started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
              patched_sha256=target_hash, images=[], completed=False,
              existing_iso_modified=False, running_vm_disk_modified=False,
              servicing_catalogs_updated=False, runtime_validated=False)
report_path.write_text(json.dumps(report, indent=2))
groups = {}
for row in audit:
    assert row['sha256'] == patch['source_sha256']
    groups.setdefault((row['image'], row['index']), []).append(row)
for (relative, index), rows in groups.items():
    image = ROOT/relative
    commands = []
    for number, row in enumerate(rows):
        before = OUT/'preflight'/row['label']/str(index)/str(number)
        before.mkdir(parents=True, exist_ok=True)
        subprocess.run([WIM, 'extract', str(image), str(index), row['path'],
                        '--dest-dir='+str(before), '--no-acls', '--no-attributes'],
                       env=ENV, check=True, stdout=subprocess.DEVNULL)
        got = list(before.iterdir())
        assert len(got) == 1 and hashlib.sha256(got[0].read_bytes()).hexdigest() in (patch['source_sha256'], target_hash)
        commands.append(f'add "{signed}" "{row["path"]}"')
    subprocess.run([WIM, 'update', str(image), str(index)],
                   input='\n'.join(commands)+'\n', text=True, env=ENV, check=True)
    verified = []
    for number, row in enumerate(rows):
        after = OUT/'readback'/row['label']/str(index)/str(number)
        after.mkdir(parents=True, exist_ok=True)
        subprocess.run([WIM, 'extract', str(image), str(index), row['path'],
                        '--dest-dir='+str(after), '--no-acls', '--no-attributes'],
                       env=ENV, check=True, stdout=subprocess.DEVNULL)
        got = list(after.iterdir())
        assert len(got) == 1 and hashlib.sha256(got[0].read_bytes()).hexdigest() == target_hash
        verified.append(row['path'])
    report['images'].append(dict(image=relative, index=index, verified_paths=verified))
    report_path.write_text(json.dumps(report, indent=2))
for relative in dict.fromkeys(row['image'] for row in audit):
    image = ROOT/relative
    subprocess.run([WIM, 'verify', str(image)], env=ENV, check=True)
    with image.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    for row in report['images']:
        if row['image'] == relative:
            row.update(wim_verified=True, wim_sha256=digest, wim_bytes=image.stat().st_size)
    report_path.write_text(json.dumps(report, indent=2))
report.update(completed=True, finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
report_path.write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2), flush=True)
