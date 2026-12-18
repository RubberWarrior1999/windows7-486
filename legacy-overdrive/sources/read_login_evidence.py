"""WSL: bounded read-only extraction of Application/System event logs and WER listing."""
import datetime,json,os,subprocess
from pathlib import Path
root=Path('/mnt/c/Users/user/Downloads/windows7-overdrive-acpi')
expected=str(root/'vm/overdrive-256/disk.img')
tools=Path('/mnt/c/Users/user/Downloads/vista-overdrive-acpi/tools/root/usr')
env=dict(os.environ,LD_LIBRARY_PATH=str(tools/'lib/x86_64-linux-gnu'))
out=root/'work'/('login-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d-%H%M%S'))
out.mkdir(exist_ok=False)
loop=subprocess.check_output(['/usr/sbin/losetup','--find','--show','--read-only','--offset','1048576','--sizelimit','21471690752',expected],text=True).strip()
report=[]
try:
    info=json.loads(subprocess.check_output(['/usr/sbin/losetup','--json','--list',loop]))['loopdevices']
    assert len(info)==1 and info[0]['ro'] and info[0]['offset']==1048576 and info[0]['back-file'] in (expected,expected.removeprefix('/mnt/c'))
    for name in ('Application','System','Security','Microsoft-Windows-Winlogon%4Operational','Microsoft-Windows-User Profile Service%4Operational','Microsoft-Windows-TerminalServices-LocalSessionManager%4Operational'):
        result=subprocess.run([str(tools/'bin/ntfscat'),loop,'/Windows/System32/winevt/Logs/'+name+'.evtx'],env=env,capture_output=True,timeout=45)
        if len(result.stdout)>16*1024*1024:raise ValueError('Unexpectedly large event log')
        if result.returncode==0:(out/(name+'.evtx')).write_bytes(result.stdout)
        report.append({'name':name,'exit_code':result.returncode,'bytes':len(result.stdout),'stderr':result.stderr.decode(errors='replace')[:1000]})
    for folder in ('/ProgramData/Microsoft/Windows/WER/ReportArchive','/ProgramData/Microsoft/Windows/WER/ReportQueue'):
        result=subprocess.run([str(tools/'bin/ntfsls'),'-l','-p',folder,loop],env=env,capture_output=True,timeout=30)
        text=result.stdout.decode(errors='replace');(out/(folder.rsplit('/',1)[-1]+'.txt')).write_text(text)
        report.append({'path':folder,'exit_code':result.returncode,'listing':text[-6000:],'stderr':result.stderr.decode(errors='replace')[:1000]})
finally:subprocess.run(['/usr/sbin/losetup','--detach',loop],check=True)
(out/'report.json').write_text(json.dumps(report,indent=2))
print(json.dumps({'output':str(out),'evidence':report},indent=2))
