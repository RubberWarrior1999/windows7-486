"""Archive the resolved DPMS diagnosis without changing the original kit."""
from pathlib import Path
import hashlib,json,zipfile
root=Path(__file__).resolve().parent
out=root/'documentation-windows7-20261021'
archive=out/'OOBE-DIAGNOSIS-SUPPLEMENT-20261021.zip'
if archive.exists():raise FileExistsError(archive)
entries={}
for name in ('DOCUMENTATION-ES-20261021.md','DOCUMENTATION-EN-20261021.md','implementation-status.json',
             'observe_ram.py','kernel_types.py','read_guest_ui.py','read_cpu_state.py','read_night_logs.py',
             'extract_oobe_diagnostics.py','extract_oobe_diagnostics.sh','resolve_oobe_stacks.py','preserve_oobe_diagnosis.py'):
    entries[name]=root/name
for source in root.glob('runtime-20261021-oobe*.json'):entries['evidence/'+source.name]=source
for source in out.glob('OOBE-*.md'):entries[source.name]=source
for parent in (root/'work/oobe-diagnosis',root/'work/cbs-20261021-154301'):
    for source in parent.rglob('*'):
        if source.is_file() and source.suffix.lower() in ('.json','.dll','.exe','.sys','.cpp','.log'):
            entries['evidence/'+source.relative_to(root/'work').as_posix()]=source
def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
manifest={name:{'bytes':path.stat().st_size,'sha256':digest(path)} for name,path in entries.items()}
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as target:
    for name,path in entries.items():target.write(path,name)
    target.writestr('MANIFEST-SHA256.json',json.dumps(manifest,indent=2))
    target.writestr('READ-ME-FIRST.txt','Supplement to WINDOWS7-RECONSTRUCTION-KIT-20261021.zip. Keep both archives and the patched ISO.\n'
        'Suplemento del kit principal: conservar ambos ZIP y la ISO parcheada.\n'
        'Black screen resolved: emulated monitor DPMS sleep, woken by physical user input. No Windows patch or reboot.\n'
        'Pantalla negra resuelta: ahorro DPMS del monitor, despertado con entrada fisica. Sin parche de Windows ni reinicio.\n'
        'Updated reports supersede the earlier interpretation of an OOBE wait. First desktop remains unvalidated.\n')
with zipfile.ZipFile(archive) as target:
    if target.testzip() is not None:raise ValueError('CRC failure')
    for name,meta in manifest.items():
        with target.open(name) as stream:actual=hashlib.file_digest(stream,'sha256').hexdigest()
        if actual!=meta['sha256']:raise ValueError('Hash mismatch: '+name)
verification={'archive':str(archive),'bytes':archive.stat().st_size,'sha256':digest(archive),'data_entries_verified':len(entries),
    'all_hashes_and_crc_passed':True,'original_kit_modified':False,'guest_repaired_or_restarted':False,
    'resolved_cause':'DPMS monitor sleep; physical user input restored the already prepared OOBE UI',
    'oobe_completed':False,'desktop_reached':False}
(out/'OOBE-SUPPLEMENT-VERIFIED.json').write_text(json.dumps(verification,indent=2),encoding='utf-8')
(out/(archive.name+'.sha256')).write_text(verification['sha256']+'  '+archive.name+'\n',encoding='ascii')
print(json.dumps(verification,indent=2))
