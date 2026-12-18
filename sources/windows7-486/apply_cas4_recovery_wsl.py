"""Apply exactly the three reviewed guest-file replacements to stopped r4."""
from pathlib import Path
import json,subprocess,os,tempfile,hashlib,struct
from datetime import datetime,timezone

def digest(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def main():
    root=Path('/mnt/c/Users/user/Downloads/windows7-486');work=root/'r4';disk=work/'vm/disk.img'
    assert disk.resolve()==root.resolve()/'r4/vm/disk.img'
    assert json.loads((work/'trial-process.json').read_text())['pid']==json.loads((work/'trial-stopped.json').read_text())['pid']
    out=work/'offline-cas4-recovery-applied.json';assert not out.exists()
    plan=json.loads((work/'offline-cas4-recovery-plan.json').read_text());assert plan['partition']==1
    expected={'/Windows/System32/config/SYSTEM','/Windows/System32/nt486krn.exe','/Windows/System32/nsisvc.dll'}
    assert {r['guest_path'] for r in plan['writes']}==expected and plan['original_nsi_restored']
    with disk.open('rb') as f:mbr=f.read(512)
    entry=mbr[462:478];lba,count=struct.unpack_from('<II',entry,8);offset=lba*512;size=count*512
    assert mbr[510:]==b'\x55\xaa' and entry[4]==7 and offset==105906176 and offset+size<=disk.stat().st_size
    tools=root.parent/'vista-overdrive-acpi/tools/root/usr';env=dict(os.environ,LD_LIBRARY_PATH=str(tools/'lib/x86_64-linux-gnu'))
    loop=subprocess.check_output(['/usr/sbin/losetup','--find','--show','--offset',str(offset),'--sizelimit',str(size),str(disk)],text=True).strip()
    assert loop.startswith('/dev/loop') and loop[9:].isdigit();results=[]
    try:
        meta=json.loads(subprocess.check_output(['/usr/sbin/losetup','--json','--list',loop]))['loopdevices'];assert len(meta)==1 and not meta[0]['ro'] and meta[0]['offset']==offset
        assert meta[0]['back-file'] in [str(disk),str(disk).removeprefix('/mnt/c')]
        with tempfile.TemporaryDirectory(prefix='win7-r4-cas4-') as temp:
            mount=Path(temp);mounted=False
            try:
                subprocess.run([str(tools/'bin/ntfs-3g'),'-o','rw,big_writes,windows_names',loop,str(mount)],env=env,check=True,timeout=60);mounted=True
                assert os.path.ismount(mount);checked=[]
                for row in plan['writes']:
                    source=Path('/mnt/c'+row['source'][2:].replace('\\','/'));target=mount/row['guest_path'].lstrip('/')
                    assert source.resolve().is_relative_to(work.resolve()) and target.resolve().is_relative_to(mount.resolve())
                    assert digest(source)==row['sha256'] and digest(target)==row['expected_old_sha256']
                    checked.append((row,source,target))
                for row,source,target in checked:
                    with target.open('wb') as f:f.write(source.read_bytes());f.flush();os.fsync(f.fileno())
                    assert digest(target)==row['sha256'];results.append({'guest_path':row['guest_path'],'sha256':row['sha256'],'verified':True})
            finally:
                if mounted:subprocess.run(['/bin/umount',str(mount)],check=True,timeout=60)
    finally:subprocess.run(['/usr/sbin/losetup','--detach',loop],check=True)
    out.write_text(json.dumps({'generated_utc':datetime.now(timezone.utc).isoformat(),'writes':results,'cleanly_unmounted':True,
        'original_nsi_restored':True,'host_registry_modified':False,'r3_parent_written':False},indent=2),encoding='utf-8')
    print(json.dumps({'applied':True,'verified_files':len(results),'nsi_original':True}))

if __name__=='__main__':main()
