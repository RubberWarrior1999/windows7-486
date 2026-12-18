"""Read-only NTFS metadata examination of the preserved corrupt trial."""
from pathlib import Path
import os,json,struct,subprocess,re
from datetime import datetime,timezone


def main():
    work=Path('/mnt/c/Users/user/Downloads/windows7-486/r4')
    proof=json.loads((work/'temp-corruption-preserved.json').read_text(encoding='utf-8'))
    disk=work/'vm/disk-temp-corruption-preserved.img'
    assert disk.resolve()==work.resolve()/'vm/disk-temp-corruption-preserved.img'
    assert disk.stat().st_size==proof['bytes']
    before=(disk.stat().st_size,disk.stat().st_mtime_ns)
    with disk.open('rb') as f:mbr=f.read(512)
    assert mbr[510:]==b'\x55\xaa'
    entry=mbr[462:478];lba,count=struct.unpack_from('<II',entry,8);offset=lba*512;size=count*512
    assert entry[4]==7 and offset==105906176 and offset+size<=disk.stat().st_size
    tools=work.parent.parent/'vista-overdrive-acpi/tools/root/usr'
    env=dict(os.environ,LD_LIBRARY_PATH=str(tools/'lib/x86_64-linux-gnu'))
    loop=subprocess.check_output(['/usr/sbin/losetup','--find','--show','--read-only','--offset',str(offset),'--sizelimit',str(size),str(disk)],text=True).strip()
    assert re.fullmatch(r'/dev/loop\d+',loop)
    rows=[];out=work/'temp-corruption-evidence';assert out.is_dir()
    try:
        meta=json.loads(subprocess.check_output(['/usr/sbin/losetup','--json','--list',loop]))['loopdevices']
        assert len(meta)==1 and meta[0]['ro'] and meta[0]['offset']==offset
        assert meta[0]['back-file'] in [str(disk),str(disk).removeprefix('/mnt/c')]
        tasks=[('volume','ntfsinfo',['-m']),('windows','ntfsls',['-i','-l','-p','/Windows']),
            ('temp-info','ntfsinfo',['-F','/Windows/Temp']),('temp-list','ntfsls',['-i','-l','-p','/Windows/Temp']),
            ('system32-info','ntfsinfo',['-F','/Windows/System32']),('windows-info','ntfsinfo',['-F','/Windows'])]
        for label,tool,args in tasks:
            run=subprocess.run([str(tools/'bin'/tool),'-f',*args,loop],env=env,capture_output=True,timeout=60)
            stdout=run.stdout.decode(errors='replace');stderr=run.stderr.decode(errors='replace')
            (out/(label+'.stdout.txt')).write_text(stdout,encoding='utf-8');(out/(label+'.stderr.txt')).write_text(stderr,encoding='utf-8')
            rows.append({'label':label,'exit_code':run.returncode,'stdout_bytes':len(run.stdout),'stderr':stderr[-4000:]})
    finally:subprocess.run(['/usr/sbin/losetup','--detach',loop],check=True)
    assert before==(disk.stat().st_size,disk.stat().st_mtime_ns)
    result={'utc':datetime.now(timezone.utc).isoformat(),'backup_sha256':proof['sha256'],'disk_unchanged':True,
        'read_only_loop_verified':True,'mounted':False,'repaired':False,'results':rows}
    (work/'temp-corruption-ntfs-inspection.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result),flush=True)


if __name__=='__main__':main()
