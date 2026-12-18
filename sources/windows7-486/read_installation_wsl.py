"""Read only the owned VM's NTFS partitions; never mount, repair or write them."""
from pathlib import Path
import os,json,struct,subprocess,hashlib,sys,re
from datetime import datetime,timezone

def main():
    revision=sys.argv[1];assert revision in ['r3','r4','r95']
    root=Path('/mnt/c/Users/user/Downloads/windows7-486')
    work=root/revision;proof=json.loads((work/'trial-prepared.json').read_text())
    if revision=='r95':assert proof['cpu_changed_for_comparison'] and proof['cpu'].startswith('Pentium OverDrive')
    disk=work/'vm/disk.img';assert proof['blank_target_bytes']==disk.stat().st_size
    tools=Path('/mnt/c/Users/user/Downloads/vista-overdrive-acpi/tools/root/usr')
    env=dict(os.environ,LD_LIBRARY_PATH=str(tools/'lib/x86_64-linux-gnu'))
    out=work/'installed-readback';out.mkdir(exist_ok=True)
    # These tools only receive a kernel-enforced read-only loop device. Force
    # allows inspection of a scheduled-check volume; it does not repair it.
    force_read=['-f'] if '--force-read' in sys.argv else []
    manifest=json.loads((work/'components.json').read_text())['components']
    with disk.open('rb') as f:mbr=f.read(512)
    assert mbr[510:]==b'\x55\xaa'
    result={'observed_utc':datetime.now(timezone.utc).isoformat(),'read_only':True,'mounted':False,
        'live_snapshot_not_atomic':True,'disk':str(disk),'partitions':[],
        'scheduled_check_read_override':bool(force_read)}
    for index in range(4):
        e=mbr[446+index*16:462+index*16];lba,count=struct.unpack_from('<II',e,8)
        if e[4]!=7:continue
        offset=lba*512;size=count*512;assert offset>=1048576 and offset+size<=disk.stat().st_size
        with disk.open('rb') as f:f.seek(offset);expected=f.read(32768)
        assert expected[3:11]==b'NTFS    '
        loop=subprocess.check_output(['/usr/sbin/losetup','--find','--show','--read-only',
            '--offset',str(offset),'--sizelimit',str(size),str(disk)],text=True).strip()
        assert loop.startswith('/dev/loop') and loop[9:].isdigit()
        partition={'index':index,'active':e[0]==128,'offset':offset,'bytes':size,'files':[]}
        try:
            meta=json.loads(subprocess.check_output(['/usr/sbin/losetup','--json','--list',loop]))['loopdevices']
            assert len(meta)==1 and meta[0]['ro'] and meta[0]['offset']==offset
            assert meta[0]['back-file'] in [str(disk),str(disk).removeprefix('/mnt/c')]
            with open(loop,'rb') as f:assert f.read(32768)==expected
            listing=subprocess.run([str(tools/'bin/ntfsls'),*force_read,'-p','/',loop],env=env,capture_output=True,timeout=45)
            partition['root_listing']=listing.stdout.decode(errors='replace')[:8000] if listing.returncode==0 else None
            if (tools/'bin/ntfsinfo').exists():
                for label,arguments in [('volume',['-m']),('mft',['-i','0'])]:
                    info=subprocess.run([str(tools/'bin/ntfsinfo'),*force_read,*arguments,loop],env=env,capture_output=True,timeout=45)
                    partition[label+'_information']={'exit_code':info.returncode,'text':info.stdout.decode(errors='replace')[-14000:]}
                volume=partition['volume_information']['text'];mft=partition['mft_information']['text']
                def metric(pattern,text):
                    match=re.search(pattern,text);return int(match.group(1)) if match else None
                partition['metrics']={'free_clusters':metric(r'Free Clusters:\s*(\d+)',volume),
                    'volume_clusters':metric(r'Volume Size in Clusters:\s*(\d+)',volume),
                    'mft_bytes':metric(r'Dumping attribute \$DATA[\s\S]*?Data size:\s*(\d+)',mft)}
                bitmap=subprocess.run([str(tools/'bin/ntfscat'),*force_read,'-a','0xB0',loop,'/$MFT'],env=env,capture_output=True,timeout=45)
                if bitmap.returncode==0:
                    assert len(bitmap.stdout)<=1024*1024
                    partition['metrics']['mft_records_in_use']=sum(byte.bit_count() for byte in bitmap.stdout)
            paths={'/Boot/BCD':None,'/bootmgr':'BOOTMGR','/Windows/Boot/PCAT/bootmgr':'BOOTMGR',
                '/Windows/System32/config/BCD-Template':None,
                '/Windows/Panther/setupact.log':None,'/Windows/Panther/setuperr.log':None,
                '/$WINDOWS.~BT/Sources/Panther/setupact.log':None,
                '/Windows/System32/nt486krn.exe':'ntoskrnl.exe','/Windows/System32/hal486.dll':'halacpi.dll',
                '/Windows/System32/winload.exe':'winload.exe','/Windows/System32/ntdll.dll':'ntdll.dll',
                '/Windows/System32/ci.dll':'ci.dll',
                '/Windows/Panther/UnattendGC/setupact.log':None,'/Windows/Panther/UnattendGC/setuperr.log':None,
                '/Windows/System32/Sysprep/Panther/setupact.log':None,'/Windows/System32/Sysprep/Panther/setuperr.log':None,
                '/Windows/inf/setupapi.dev.log':None,'/Windows/setupact.log':None,'/Windows/setuperr.log':None,
                '/Windows/System32/spbcd.dll':None,'/Windows/System32/bcd.dll':None,
                '/Windows/System32/drivers/Wdf01000.sys':None,'/Windows/System32/drivers/ndis.sys':None,
                '/Windows/System32/drivers/ndiswan.sys':None,'/Windows/System32/drivers/tcpip.sys':None,
                '/Windows/System32/drivers/netio.sys':None,'/Windows/System32/drivers/fwpkclnt.sys':None,
                '/Windows/System32/oobe/windeploy.exe':None,'/Windows/System32/config/SYSTEM':None,
                '/Windows/System32/oobe/setup.exe':None,'/Windows/System32/oobe/Setup.exe':None,
                '/Windows/System32/nsisvc.dll':None,'/Windows/System32/msrpc.sys':None,
                '/Bootex.log':None,
                '/Windows/System32/winevt/Logs/Application.evtx':None,
                '/Windows/System32/winevt/Logs/System.evtx':None,
                '/Windows/System32/config/SAM':None,'/Windows/System32/config/SOFTWARE':None,
                '/Users/Default/NTUSER.DAT':None,**({f"/Users/{os.environ['WINDOWS7_GUEST_USER']}/NTUSER.DAT":None} if os.environ.get('WINDOWS7_GUEST_USER') else {}),
                '/W7AccountRepair.log':None,'/W7AccountRepair2.log':None,'/W7AccountService.log':None,
                '/Windows/System32/shacct.dll':None}
            for number,(path,component) in enumerate(paths.items()):
                p=subprocess.run([str(tools/'bin/ntfscat'),*force_read,loop,path],env=env,capture_output=True,timeout=45)
                row={'guest_path':path,'exit_code':p.returncode,'bytes':len(p.stdout)}
                if p.returncode==0:
                    assert len(p.stdout)<=(64 if path.endswith('/config/SOFTWARE') else 16)*1024*1024
                    name=f'p{index}-{number}-'+path.rsplit('/',1)[-1];(out/name).write_bytes(p.stdout)
                    row.update(saved=name,sha256=hashlib.sha256(p.stdout).hexdigest())
                    if component:row['matches_media']=row['sha256']==manifest[component]['sha256']
                    if path.lower().endswith('.log'):
                        encoding='utf-16' if p.stdout[:2] in [b'\xff\xfe',b'\xfe\xff'] else 'utf-8-sig'
                        decoded=p.stdout.decode(encoding,errors='replace')
                        row['snapshot_contains_nul']=chr(0) in decoded
                        lines=decoded.split(chr(0),1)[0].splitlines()
                        row['tail']=[s[:2000] for s in lines[-12:] if not any(x in s.lower() for x in ['password','productkey','product key'])
                            and '\ufffd' not in s and not any(ord(c)<32 and c!='\t' for c in s)]
                else:row['message']=p.stderr.decode(errors='replace')[-500:]
                partition['files'].append(row)
        finally:
            subprocess.run(['/usr/sbin/losetup','--detach',loop],check=True)
            partition['own_loop_detached']=True
        result['partitions'].append(partition)
    (out/'readback.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    with (out/'metrics-history.jsonl').open('a',encoding='utf-8') as history:
        history.write(json.dumps({'utc':result['observed_utc'],'partitions':[{'index':p['index'],**p.get('metrics',{})} for p in result['partitions']]})+'\n')
    if '--setup-summary' in sys.argv:
        files=[f for p in result['partitions'] if p['index']==1 for f in p['files']]
        act=next((f for f in files if f['guest_path']=='/Windows/Panther/setupact.log'),{})
        err=next((f for f in files if f['guest_path']=='/Windows/Panther/setuperr.log'),{})
        tail=act.get('tail',[]);progress=None
        for line in tail:
            match=re.search(r'Total = (\d+),\s*Complete = (\d+),\s*Progress = (\d+)%',line)
            if match:progress={'total':int(match[1]),'complete':int(match[2]),'percent':int(match[3])}
        print(json.dumps({'utc':result['observed_utc'],'read_only':True,'snapshot_not_atomic':True,
            'pnp_subphase':progress,'setup_error_bytes':err.get('bytes') if err.get('exit_code')==0 else None,
            'setup_log_bytes':act.get('bytes') if act.get('exit_code')==0 else None,
            'setup_log_read_error':act.get('message'),
            'setup_log_sha256':act.get('sha256'),'tail':tail}),flush=True)
    elif '--metrics' in sys.argv:
        print(json.dumps({'utc':result['observed_utc'],'partitions':[
            {'index':p['index'],**p.get('metrics',{}),'root':p.get('root_listing'),'present_files':[{'path':r['guest_path'],'bytes':r['bytes'],'matches_media':r.get('matches_media')} for r in p['files'] if r['exit_code']==0]}
            for p in result['partitions']]}),flush=True)
    elif '--compact' in sys.argv:
        print(json.dumps({'utc':result['observed_utc'],'partitions':[
            {'index':p['index'],'volume':p.get('volume_information'),'mft':p.get('mft_information'),
             'present_files':[{k:v for k,v in r.items() if k!='message'} for r in p['files'] if r['exit_code']==0]}
            for p in result['partitions']]}),flush=True)
    else:print(json.dumps(result),flush=True)

if __name__=='__main__':main()
