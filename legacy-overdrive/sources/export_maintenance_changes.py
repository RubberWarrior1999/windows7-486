"""WSL: export only qcow2-owned virtual extents after a verified rollback.

The failed full-image comparison touched an unchanged sparse region. This
exports the bounded modified regions for native Windows application/readback.
"""
from pathlib import Path
import hashlib,json,subprocess
ROOT=Path('/mnt/c/Users/user/Downloads/windows7-overdrive-acpi')
OUT=ROOT/'work/winlogon-integration/maintenance'
OVERLAY=OUT/'repair-overlay.qcow2'
backup=json.loads((OUT/'sector-backup.json').read_text())
failure=json.loads((OUT/'commit.json').read_text())
assert failure.get('original_sectors_restored') and not failure['completed']
mapping=json.loads(subprocess.check_output(['/usr/bin/qemu-img','map','--output=json',str(OVERLAY)],text=True))
ranges=[(row['start'],row['length']) for row in mapping if row['depth']==0]
assert ranges==[(row['start'],row['length']) for row in backup['ranges']]
assert max(start+length for start,length in ranges)<12993953792
destination=OUT/'changed-extents'
destination.mkdir(exist_ok=True)
rows=[]
for number,(start,length) in enumerate(ranges):
    output=destination/f'{number:03}.bin'
    if output.exists():raise FileExistsError(output)
    options=f'driver=raw,offset={start},size={length},file.driver=qcow2,file.file.driver=file,file.file.filename={OVERLAY}'
    subprocess.run(['/usr/bin/qemu-img','dd','--image-opts','if='+options,
                    'of='+str(output),'bs=65536','count='+str(length//65536)],check=True,
                   stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    assert output.stat().st_size==length
    rows.append(dict(start=start,length=length,file=output.name,
                     sha256=hashlib.sha256(output.read_bytes()).hexdigest()))
(OUT/'changed-extents.json').write_text(json.dumps(dict(total_bytes=sum(length for start,length in ranges),ranges=rows),indent=2))
print(json.dumps(dict(exported_ranges=len(rows),total_bytes=sum(length for start,length in ranges))))
