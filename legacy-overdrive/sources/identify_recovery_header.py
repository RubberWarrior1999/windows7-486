"""WSL: read just the installed WinRE WIM header through a read-only loop."""
from pathlib import Path
import datetime,json,os,struct,subprocess,uuid
ROOT=Path('/mnt/c/Users/user/Downloads/windows7-overdrive-acpi')
TOOLS=ROOT.parent/'vista-overdrive-acpi/tools/root/usr'
ENV=dict(os.environ,LD_LIBRARY_PATH=str(TOOLS/'lib/x86_64-linux-gnu'))
disk=ROOT/'vm/overdrive-256/disk.img'
path='/Recovery/13dfe082-c264-11f1-8231-a6b04a391022/Winre.wim'
loop=subprocess.check_output(['/usr/sbin/losetup','--find','--show','--read-only','--offset','1048576',
    '--sizelimit','21471690752',str(disk)],text=True).strip()
try:
    info=json.loads(subprocess.check_output(['/usr/sbin/losetup','--json','--list',loop]))['loopdevices'][0]
    assert info['ro'] and info['offset']==1048576
    proc=subprocess.Popen([str(TOOLS/'bin/ntfscat'),loop,path],env=ENV,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        header=proc.stdout.read(208)
        assert len(header)==208 and header[:8]==b'MSWIM\0\0\0'
    finally:
        proc.terminate();proc.communicate(timeout=10)
    report={'observed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'read_only':True,
        'path':path,'header_bytes_read':len(header),'guid':str(uuid.UUID(bytes_le=header[24:40])),
        'image_count':struct.unpack_from('<I',header,44)[0]}
    scan=json.loads((ROOT/'work/testsigning-off-20261021/boot-source.json').read_text(encoding='utf-8-sig'))
    report['header_guid_present_in_live_guest_ram']=any(x['header_bytes']==208 and x['guid']==report['guid'] for x in scan['wim_headers'])
    (ROOT/'work/testsigning-off-20261021/recovery-source-confirmed.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
finally:subprocess.run(['/usr/sbin/losetup','--detach',loop],check=True)
