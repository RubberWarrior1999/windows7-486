"""Read-only extraction from the retained clean second-stage checkpoint."""
from pathlib import Path
import os,json,subprocess,struct,hashlib
from datetime import datetime,timezone


def main():
    root=Path('/mnt/c/Users/user/Downloads/windows7-486');work=root/'r4';disk=work/'vm/disk-before-nsi-trace.img'
    assert disk.resolve()==root.resolve()/'r4/vm/disk-before-nsi-trace.img'
    before=(disk.stat().st_size,disk.stat().st_mtime_ns);assert before[0]==21474754560
    out=work/'second-phase-checkpoint-inputs';out.mkdir(exist_ok=True)
    with disk.open('rb') as f:mbr=f.read(512)
    entry=mbr[462:478];lba,count=struct.unpack_from('<II',entry,8);offset=lba*512;size=count*512
    assert mbr[510:]==b'\x55\xaa' and entry[4]==7 and offset==105906176 and offset+size<=before[0]
    tools=root.parent/'vista-overdrive-acpi/tools/root/usr';env=dict(os.environ,LD_LIBRARY_PATH=str(tools/'lib/x86_64-linux-gnu'))
    loop=subprocess.check_output(['/usr/sbin/losetup','--find','--show','--read-only','--offset',str(offset),'--sizelimit',str(size),str(disk)],text=True).strip()
    assert loop.startswith('/dev/loop') and loop[9:].isdigit();rows=[]
    try:
        info=json.loads(subprocess.check_output(['/usr/sbin/losetup','--json','--list',loop]))['loopdevices'];assert len(info)==1 and info[0]['ro'] and info[0]['offset']==offset
        assert info[0]['back-file'] in [str(disk),str(disk).removeprefix('/mnt/c')]
        for path in ['/Windows/System32/config/SYSTEM','/Windows/System32/nt486krn.exe','/Windows/System32/nsisvc.dll','/Windows/Panther/setupact.log']:
            raw=subprocess.check_output([str(tools/'bin/ntfscat'),'-f',loop,path],env=env,timeout=60);assert len(raw)<=16*1024*1024
            name=path.rsplit('/',1)[-1];(out/name).write_bytes(raw);rows.append({'guest_path':path,'file':name,'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)})
    finally:subprocess.run(['/usr/sbin/losetup','--detach',loop],check=True)
    assert before==(disk.stat().st_size,disk.stat().st_mtime_ns)
    result={'utc':datetime.now(timezone.utc).isoformat(),'source':str(disk),'source_not_written':True,'read_only_loop_verified':True,'files':rows}
    (work/'second-phase-checkpoint-inputs.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');print(json.dumps(result),flush=True)


if __name__=='__main__':main()
