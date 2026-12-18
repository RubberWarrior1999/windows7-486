"""Apply the one verified SYSTEM-hive replacement to the stopped r4 VM only."""
from pathlib import Path
import json,subprocess,os,tempfile,hashlib,struct
from datetime import datetime,timezone

def digest(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def main():
    root=Path('/mnt/c/Users/user/Downloads/windows7-486');work=root/'r4';disk=work/'vm/disk.img'
    assert disk.resolve()==root.resolve()/'r4/vm/disk.img'
    assert json.loads((work/'trial-process.json').read_text())['pid']==json.loads((work/'trial-stopped.json').read_text())['pid']
    report=work/'offline-setup-retry0-applied.json';assert not report.exists()
    plan=json.loads((work/'offline-setup-retry0-plan.json').read_text());assert plan['partition']==1 and plan['guest_path']=='/Windows/System32/config/SYSTEM'
    source=Path('/mnt/c'+plan['source'][2:].replace('\\','/'));assert source.resolve().is_relative_to((work/'hives').resolve())
    assert digest(source)==plan['sha256']
    with disk.open('rb') as f:mbr=f.read(512)
    entry=mbr[462:478];lba,count=struct.unpack_from('<II',entry,8);assert mbr[510:]==b'\x55\xaa' and entry[4]==7
    offset=lba*512;size=count*512;assert offset==105906176 and offset+size<=disk.stat().st_size
    tools=root.parent/'vista-overdrive-acpi/tools/root/usr';env=dict(os.environ,LD_LIBRARY_PATH=str(tools/'lib/x86_64-linux-gnu'))
    loop=subprocess.check_output(['/usr/sbin/losetup','--find','--show','--offset',str(offset),'--sizelimit',str(size),str(disk)],text=True).strip()
    assert loop.startswith('/dev/loop') and loop[9:].isdigit()
    try:
        meta=json.loads(subprocess.check_output(['/usr/sbin/losetup','--json','--list',loop]))['loopdevices'];assert len(meta)==1 and not meta[0]['ro'] and meta[0]['offset']==offset
        assert meta[0]['back-file'] in [str(disk),str(disk).removeprefix('/mnt/c')]
        with tempfile.TemporaryDirectory(prefix='win7-r4-retry0-') as temp:
            mount=Path(temp);mounted=False
            try:
                subprocess.run([str(tools/'bin/ntfs-3g'),'-o','rw,big_writes,windows_names',loop,str(mount)],env=env,check=True,timeout=60);mounted=True
                assert os.path.ismount(mount);target=mount/'Windows/System32/config/SYSTEM'
                assert target.resolve().is_relative_to(mount.resolve()) and digest(target)==plan['expected_old_sha256']
                with target.open('wb') as f:f.write(source.read_bytes());f.flush();os.fsync(f.fileno())
                assert digest(target)==plan['sha256']
            finally:
                if mounted:subprocess.run(['/bin/umount',str(mount)],check=True,timeout=60)
    finally:subprocess.run(['/usr/sbin/losetup','--detach',loop],check=True)
    report.write_text(json.dumps({'observed_utc':datetime.now(timezone.utc).isoformat(),'disk':str(disk),'guest_path':plan['guest_path'],
        'sha256':plan['sha256'],'verified':True,'cleanly_unmounted':True,'host_registry_modified':False,'r3_parent_modified':False},indent=2)+'\n')
    print(json.dumps({'status':'applied_and_verified','guest_file':'SYSTEM','purpose':'retry actual Setup child; not mark success'}),flush=True)

if __name__=='__main__':main()
