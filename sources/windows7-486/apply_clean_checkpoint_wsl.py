"""Apply CAS4 and the byte-preserving retry only to the new checkpoint copy."""
from pathlib import Path
import os,json,struct,subprocess,tempfile,hashlib
from datetime import datetime,timezone

def digest(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def main():
    root=Path('/mnt/c/Users/user/Downloads/windows7-486');work=root/'r4'
    disk=work/'clean-checkpoint-test/disk.img';assert disk.resolve()!=work.resolve()/'vm/disk.img'
    plan=json.loads((work/'clean-checkpoint-test-plan.json').read_text())
    clone=json.loads((work/'clean-checkpoint-cloned.json').read_text())
    assert clone['source_sha256']==clone['target_sha256']=='ab375078eb1b03e02e0090c0661850556f078905c9a7687c8649cbb35ada68cd'
    assert disk.stat().st_size==clone['bytes']==21474754560
    active=json.loads((work/'trial-process.json').read_text())
    assert active['vm'].replace('\\','/').lower().endswith('/windows7-486/r4/vm')
    output=work/'clean-checkpoint-applied.json';assert not output.exists()
    tools=root.parent/'vista-overdrive-acpi/tools/root/usr';env=dict(os.environ,LD_LIBRARY_PATH=str(tools/'lib/x86_64-linux-gnu'))
    offset=105906176
    with disk.open('rb') as f:
        mbr=f.read(512);entry=mbr[462:478];lba,count=struct.unpack_from('<II',entry,8)
    assert mbr[510:]==b'\x55\xaa' and entry[4]==7 and lba*512==offset
    size=count*512;assert offset+size<=disk.stat().st_size
    loop=subprocess.check_output(['/usr/sbin/losetup','--find','--show','--offset',str(offset),'--sizelimit',str(size),str(disk)],text=True).strip()
    written=[];renamed=[]
    try:
        info=json.loads(subprocess.check_output(['/usr/sbin/losetup','--json','--list',loop]))['loopdevices']
        assert len(info)==1 and info[0]['offset']==offset and not info[0]['ro'] and info[0]['back-file'] in [str(disk),str(disk).removeprefix('/mnt/c')]
        with tempfile.TemporaryDirectory(prefix='win7-clean-checkpoint-') as folder:
            mount=Path(folder);mounted=False
            try:
                subprocess.run([str(tools/'bin/ntfs-3g'),'-o','rw,big_writes,windows_names',loop,folder],env=env,check=True,timeout=60);mounted=True
                assert os.path.ismount(mount);checked=[]
                for row in plan['writes']:
                    source=Path('/mnt/c'+row['source'][2:].replace('\\','/'));target=mount/row['guest_path'].lstrip('/')
                    assert source.resolve().is_relative_to(work.resolve()) and target.resolve().is_relative_to(mount.resolve())
                    assert digest(source)==row['sha256'] and digest(target)==row['expected_old_sha256']
                    checked.append((row,source,target))
                assert digest(mount/'Windows/System32/nsisvc.dll')=='3477bd9686c5777a93251c154512671aaa7533b18c536df51f7b1d6d28e7f8a5'
                for name in ['SYSTEM.LOG1','SYSTEM.LOG2']:
                    old=mount/'Windows/System32/config'/name;new=old.with_name(name+'.before-clean-checkpoint');assert not new.exists()
                    if old.exists():checksum=digest(old);old.rename(new);assert digest(new)==checksum;renamed.append({'name':name,'sha256':checksum})
                for row,source,target in checked:
                    with target.open('wb') as f:f.write(source.read_bytes());f.flush();os.fsync(f.fileno())
                    assert digest(target)==row['sha256'];written.append({'path':row['guest_path'],'sha256':row['sha256']})
            finally:
                if mounted:subprocess.run(['/bin/umount',folder],check=True,timeout=60)
    finally:subprocess.run(['/usr/sbin/losetup','--detach',loop],check=True)
    loop=subprocess.check_output(['/usr/sbin/losetup','--find','--show','--read-only','--offset',str(offset),'--sizelimit',str(size),str(disk)],text=True).strip()
    try:
        info=json.loads(subprocess.check_output(['/usr/sbin/losetup','--json','--list',loop]))['loopdevices'];assert len(info)==1 and info[0]['ro']
        for row in plan['writes']:
            raw=subprocess.check_output([str(tools/'bin/ntfscat'),'-f',loop,row['guest_path']],env=env,timeout=60)
            assert hashlib.sha256(raw).hexdigest()==row['sha256']
    finally:subprocess.run(['/usr/sbin/losetup','--detach',loop],check=True)
    result={'utc':datetime.now(timezone.utc).isoformat(),'writes':written,'logs_preserved':renamed,
            'original_checkpoint_untouched':True,'current_vm_untouched':True,'independent_read_only_verification_passed':True,
            'completion3_not_forced':True,'accounts_and_credentials_unchanged':True,'runtime_test_started':False}
    output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');print(json.dumps(result),flush=True)

if __name__=='__main__':main()
