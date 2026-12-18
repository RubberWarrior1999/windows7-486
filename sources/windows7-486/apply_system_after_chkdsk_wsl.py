"""Restore only the verified SYSTEM hive on the stopped, backed-up r4 disk."""
from pathlib import Path
import json,subprocess,os,tempfile,hashlib,struct
from datetime import datetime,timezone


def digest(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def main():
    root=Path('/mnt/c/Users/user/Downloads/windows7-486');work=root/'r4';disk=work/'vm/disk.img'
    assert disk.resolve()==root.resolve()/'r4/vm/disk.img'
    process=json.loads((work/'trial-process.json').read_text());assert process['pid']==json.loads((work/'trial-stopped.json').read_text())['pid']
    out=work/'post-chkdsk-system-recovery-applied.json';assert not out.exists()
    plan=json.loads((work/'post-chkdsk-system-recovery-plan.json').read_text());assert plan['partition']==1 and plan['expected_old_bytes']==0 and plan['hive_after']==0
    backup=json.loads((work/'post-chkdsk-preserved.json').read_text());assert backup['sha256']==plan['post_chkdsk_disk_backup_sha256']
    source=Path('/mnt/c'+plan['source'][2:].replace('\\','/'));assert source.resolve().is_relative_to((work/'hives').resolve())
    assert digest(source)==plan['source_sha256']
    with disk.open('rb') as f:mbr=f.read(512)
    entry=mbr[462:478];lba,count=struct.unpack_from('<II',entry,8);offset=lba*512;size=count*512
    assert mbr[510:]==b'\x55\xaa' and entry[4]==7 and offset==105906176 and offset+size<=disk.stat().st_size
    tools=root.parent/'vista-overdrive-acpi/tools/root/usr';env=dict(os.environ,LD_LIBRARY_PATH=str(tools/'lib/x86_64-linux-gnu'))
    loop=subprocess.check_output(['/usr/sbin/losetup','--find','--show','--offset',str(offset),'--sizelimit',str(size),str(disk)],text=True).strip()
    assert loop.startswith('/dev/loop') and loop[9:].isdigit();renamed=[]
    try:
        meta=json.loads(subprocess.check_output(['/usr/sbin/losetup','--json','--list',loop]))['loopdevices']
        assert len(meta)==1 and not meta[0]['ro'] and meta[0]['offset']==offset and meta[0]['back-file'] in [str(disk),str(disk).removeprefix('/mnt/c')]
        with tempfile.TemporaryDirectory(prefix='win7-r4-system-recovery-') as temp:
            mount=Path(temp);mounted=False
            try:
                subprocess.run([str(tools/'bin/ntfs-3g'),'-o','rw,big_writes,windows_names',loop,str(mount)],env=env,check=True,timeout=60);mounted=True
                assert os.path.ismount(mount)
                config=mount/'Windows/System32/config';target=config/'SYSTEM';assert target.resolve().is_relative_to(mount.resolve())
                assert target.stat().st_size==0 and digest(target)==plan['expected_old_sha256']
                logs=[]
                for name in plan['log_files_to_preserve_by_rename']:
                    assert name in ['SYSTEM.LOG1','SYSTEM.LOG2']
                    old=config/name;new=config/(name+'.before-post-chkdsk-restore');assert not new.exists()
                    if old.exists():logs.append((old,new,digest(old),old.stat().st_size))
                # A clean Offreg-saved hive must start without stale transaction
                # logs from the zero-length hive. Keep those files by renaming.
                for old,new,checksum,length in logs:
                    old.rename(new);assert digest(new)==checksum
                    renamed.append({'old':old.name,'preserved':new.name,'sha256':checksum,'bytes':length})
                with target.open('wb') as f:f.write(source.read_bytes());f.flush();os.fsync(f.fileno())
                assert digest(target)==plan['source_sha256']
            finally:
                if mounted:subprocess.run(['/bin/umount',str(mount)],check=True,timeout=60)
    finally:subprocess.run(['/usr/sbin/losetup','--detach',loop],check=True)
    # Reopen through an independent read-only path after the clean unmount.
    loop=subprocess.check_output(['/usr/sbin/losetup','--find','--show','--read-only','--offset',str(offset),'--sizelimit',str(size),str(disk)],text=True).strip()
    try:
        meta=json.loads(subprocess.check_output(['/usr/sbin/losetup','--json','--list',loop]))['loopdevices'];assert len(meta)==1 and meta[0]['ro']
        raw=subprocess.check_output([str(tools/'bin/ntfscat'),loop,plan['guest_path']],env=env,timeout=60)
        assert hashlib.sha256(raw).hexdigest()==plan['source_sha256'];(work/'hives/SYSTEM-post-chkdsk-readback').write_bytes(raw)
    finally:subprocess.run(['/usr/sbin/losetup','--detach',loop],check=True)
    result={'utc':datetime.now(timezone.utc).isoformat(),'guest_path':plan['guest_path'],'sha256':plan['source_sha256'],
        'bytes':len(raw),'logs_preserved':renamed,'cleanly_unmounted':True,'independent_read_only_readback_verified':True,
        'host_registry_modified':False,'r3_written':False,'kernel_or_bcd_written':False,'completion_3_not_written':True}
    out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');print(json.dumps(result),flush=True)


if __name__=='__main__':main()
