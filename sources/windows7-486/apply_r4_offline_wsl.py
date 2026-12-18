"""Write only three planned files in the stopped, disposable r4 NTFS clone.

Run in WSL as root. Mount through NTFS-3G (normal recovery), unmount cleanly,
and detach only loop devices allocated here. Never write the r3 parent disk.
"""
from pathlib import Path
import os,json,hashlib,struct,subprocess,tempfile,sys
from datetime import datetime,timezone

def digest(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
    root=Path('/mnt/c/Users/user/Downloads/windows7-486');comparison='--cpu-comparison' in sys.argv
    revision='r95' if comparison else 'r4';work=root/revision;disk=work/'vm/disk.img'
    assert disk.resolve()==root.resolve()/revision/'vm/disk.img'
    marker='--marker' in sys.argv;pristine='--pristine' in sys.argv or comparison;trace='--nsi-trace' in sys.argv
    assert not trace or (revision=='r4' and not comparison and not marker and not pristine)
    suffix='-nsi-trace' if trace else '-pristine' if pristine else '-marker' if marker else ''
    if (work/'trial-process.json').exists():
        assert json.loads((work/'trial-stopped.json').read_text())['pid']==json.loads((work/'trial-process.json').read_text())['pid']
    assert not (work/('offline-install-applied'+suffix+'.json')).exists(),'Do not repeat an applied edit'
    plan=json.loads((work/('offline-install-plan'+suffix+'.json')).read_text());proof=json.loads((work/'trial-prepared.json').read_text())
    if comparison:assert proof['cpu_changed_for_comparison'] and proof['cpu'].startswith('Pentium OverDrive')
    allowed={(0,'/Boot/BCD'),(1,'/Windows/System32/config/BCD-Template'),(1,'/Windows/System32/nt486krn.exe')}
    if trace:
        allowed.add((1,'/Windows/System32/nsisvc.dll'))
        diagnostic=json.loads((work/'nsi-trace-trial-prepared.json').read_text())
        assert diagnostic['target_sha256']==plan['source_parent_sha256']==proof['clone_before_patch_sha256']
        assert disk.stat().st_mtime_ns==diagnostic['target_mtime_ns'] and diagnostic['fresh_first_stage_parent']
    assert {(r['partition'],r['guest_path']) for r in plan['writes']}==allowed
    assert disk.stat().st_size==proof['blank_target_bytes']
    if pristine:
        clone=json.loads((work/'pristine-retry-prepared.json').read_text())
        assert clone['target_sha256']==proof['parent_disk_sha256']==proof['clone_before_patch_sha256']
        assert disk.stat().st_size==clone['bytes'] and disk.stat().st_mtime_ns==clone['target_mtime_ns']
    elif marker:assert json.loads((work/'offline-install-applied.json').read_text())['cleanly_unmounted']
    else:assert digest(disk)==proof['clone_before_patch_sha256']
    tools=root.parent/'vista-overdrive-acpi/tools/root/usr';env=dict(os.environ,LD_LIBRARY_PATH=str(tools/'lib/x86_64-linux-gnu'))
    with disk.open('rb') as f:mbr=f.read(512)
    assert mbr[510:]==b'\x55\xaa';results=[]
    for index in [0,1]:
        entry=mbr[446+index*16:462+index*16];lba,count=struct.unpack_from('<II',entry,8);assert entry[4]==7
        offset=lba*512;size=count*512;assert offset>=1048576 and offset+size<=disk.stat().st_size
        loop=subprocess.check_output(['/usr/sbin/losetup','--find','--show','--offset',str(offset),'--sizelimit',str(size),str(disk)],text=True).strip()
        assert loop.startswith('/dev/loop') and loop[9:].isdigit()
        try:
            meta=json.loads(subprocess.check_output(['/usr/sbin/losetup','--json','--list',loop]))['loopdevices']
            assert len(meta)==1 and not meta[0]['ro'] and meta[0]['offset']==offset
            assert meta[0]['back-file'] in [str(disk),str(disk).removeprefix('/mnt/c')]
            with tempfile.TemporaryDirectory(prefix='win7-r4-owned-') as tmp:
                mount=Path(tmp);mounted=False
                try:
                    subprocess.run([str(tools/'bin/ntfs-3g'),'-o','rw,big_writes,windows_names',loop,str(mount)],env=env,check=True,timeout=60)
                    mounted=True;assert os.path.ismount(mount)
                    for row in plan['writes']:
                        if row['partition']!=index:continue
                        source=Path('/mnt/c'+row['path'][2:].replace('\\','/'))
                        allowed_source=root/'r4' if comparison else work
                        assert source.resolve().is_relative_to(allowed_source.resolve()) and digest(source)==row['sha256']
                        target=mount/row['guest_path'].lstrip('/');assert target.resolve().is_relative_to(mount.resolve())
                        assert target.is_file() and digest(target)==row['expected_old_sha256']
                        content=source.read_bytes()
                        with target.open('wb') as f:f.write(content);f.flush();os.fsync(f.fileno())
                        assert digest(target)==row['sha256']
                        results.append({'partition':index,'guest_path':row['guest_path'],'sha256':row['sha256'],'verified':True})
                finally:
                    if mounted:subprocess.run(['/bin/umount',str(mount)],check=True,timeout=60)
        finally:subprocess.run(['/usr/sbin/losetup','--detach',loop],check=True)
    assert len(results)==len(allowed)
    (work/('offline-install-applied'+suffix+'.json')).write_text(json.dumps({'observed_utc':datetime.now(timezone.utc).isoformat(),
        'disk':str(disk),'writes':results,'cleanly_unmounted':True,'r3_parent_disk_written':False},indent=2)+'\n')
    print(json.dumps({'status':'pass','verified_writes':len(results),'r3_parent_preserved':True}),flush=True)
if __name__=='__main__':main()
