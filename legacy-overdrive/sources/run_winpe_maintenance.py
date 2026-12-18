"""WSL: temporary headless native-WinPE maintenance, not an OverDrive test.

The existing installed Windows is never booted in this machine. Network is off.
Run only while 86Box is stopped. The signed replacement is already in the PE.
"""
from pathlib import Path
import datetime, hashlib, json, subprocess, time
ROOT=Path('/mnt/c/Users/user/Downloads/windows7-overdrive-acpi')
OUT=ROOT/'work/winlogon-integration/maintenance'
DISK=ROOT/'vm/overdrive-256/disk.img'
ISO=OUT/'winpe-maintenance.iso'
OVERLAY=OUT/'repair-overlay.qcow2'
assert DISK.stat().st_size==21474754560
build=json.loads((OUT/'iso-build.json').read_text())
with ISO.open('rb') as stream:
    assert hashlib.file_digest(stream,'sha256').hexdigest()==build['sha256']
report_path=OUT/'run.json'
if report_path.exists():raise FileExistsError(report_path)
if OVERLAY.exists():raise FileExistsError(OVERLAY)
subprocess.run(['/usr/bin/qemu-img','create','-f','qcow2','-F','raw','-b',str(DISK),str(OVERLAY)],check=True)
command=['/usr/bin/qemu-system-i386','-machine','pc','-accel','tcg','-cpu','qemu32',
         '-m','768','-drive',f'file={OVERLAY},format=qcow2,if=ide,index=0,cache=writethrough',
         '-drive',f'file={OUT/"logdisk.img"},format=raw,if=ide,index=1,cache=writethrough',
         '-cdrom',str(ISO),'-boot','order=d,strict=on','-nic','none','-display','none',
         '-serial','file:'+str(OUT/'serial.log'),'-qmp',
         'unix:/tmp/overdrive-winlogon-maintenance-qmp.sock,server=on,wait=off','-no-reboot']
report=dict(started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            purpose='Native WinPE journal recovery and exact signed Winlogon file update only',
            installed_windows_booted_with_other_cpu=False,overdrive_config_modified=False,
            command=command,completed=False)
report_path.write_text(json.dumps(report,indent=2))
with (OUT/'qemu.log').open('wb') as log:
    process=subprocess.Popen(command,stdout=log,stderr=subprocess.STDOUT)
    report['qemu_pid']=process.pid
    report_path.write_text(json.dumps(report,indent=2))
    last=''
    try:
        while process.poll() is None:
            serial=(OUT/'serial.log').read_text(errors='replace') if (OUT/'serial.log').exists() else ''
            if serial!=last:
                print(serial[len(last):],end='',flush=True);last=serial
            time.sleep(2)
    except BaseException:
        # Do not kill a native NTFS maintenance session if the wrapper is interrupted.
        report['wrapper_interrupted_qemu_not_killed']=True
        report_path.write_text(json.dumps(report,indent=2))
        raise
    report.update(completed=True,exit_code=process.returncode,
                  finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    report_path.write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2),flush=True)
    if process.returncode:raise RuntimeError('QEMU maintenance failed; inspect log before any further writes')
