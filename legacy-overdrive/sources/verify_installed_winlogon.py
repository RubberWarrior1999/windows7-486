"""WSL: verify committed native repair, payload hashes, hard links and clean NTFS."""
from pathlib import Path
import datetime, hashlib, json, os, re, subprocess
ROOT=Path('/mnt/c/Users/user/Downloads/windows7-overdrive-acpi')
TOOLS=ROOT.parent/'vista-overdrive-acpi/tools/root/usr'
ENV=dict(os.environ,LD_LIBRARY_PATH=str(TOOLS/'lib/x86_64-linux-gnu'))
DISK=ROOT/'vm/overdrive-256/disk.img'
OUT=ROOT/'work/winlogon-integration/maintenance'
expected='a75fd3213f5e8d2eddd3109bf9bf48bbd3f7a96862ae9e457c47b44cbd682692'
commit_path=OUT/('commit-native.json' if (OUT/'commit-native.json').exists() else 'commit.json')
commit=json.loads(commit_path.read_text())
assert commit['completed'] and (commit.get('modified_ranges_readback_verified') or commit.get('overlay_and_disk_identical'))
loop=subprocess.check_output(['/usr/sbin/losetup','--find','--show','--offset','1048576',
    '--sizelimit','21471690752',str(DISK)],text=True).strip()
report=dict(observed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),files=[],
            disk_readback_verified=False,ntfs_clean_probe_passed=False)
try:
    info=json.loads(subprocess.check_output(['/usr/sbin/losetup','--json','--list',loop]))['loopdevices']
    assert len(info)==1 and info[0]['offset']==1048576 and info[0]['back-file'] in (str(DISK),str(DISK).removeprefix('/mnt/c'))
    probe=subprocess.run([str(TOOLS/'bin/ntfs-3g.probe'),'--readwrite',loop],env=ENV,capture_output=True)
    report['ntfs_probe_exit_code']=probe.returncode
    assert probe.returncode==0,(probe.stdout+probe.stderr).decode(errors='replace')
    report['ntfs_clean_probe_passed']=True
    paths=['/Windows/System32/winlogon.exe','/Windows/winsxs/x86_microsoft-windows-winlogon_31bf3856ad364e35_6.1.7601.17514_none_71ca6b0233339500/winlogon.exe']
    for number,path in enumerate(paths):
        data=subprocess.check_output([str(TOOLS/'bin/ntfscat'),loop,path],env=ENV)
        digest=hashlib.sha256(data).hexdigest();assert digest==expected
        metadata=subprocess.check_output([str(TOOLS/'bin/ntfsinfo'),'-F',path,loop],env=ENV,text=True)
        inode=int(re.search(r'Dumping Inode (\d+)',metadata)[1])
        links=int(re.search(r'Number of Hard Links:\s*(\d+)',metadata)[1])
        security=int(re.search(r'Security ID:\s*(\d+)',metadata)[1])
        assert (inode,links,security)==(19501,2,451)
        (OUT/f'installed-after-{number}.exe').write_bytes(data)
        (OUT/f'installed-after-{number}.log').write_text(metadata)
        report['files'].append(dict(path=path,bytes=len(data),sha256=digest,inode=inode,
                                   hard_links=links,security_id=security))
    report['disk_readback_verified']=True
finally:
    subprocess.run(['/usr/sbin/losetup','--detach',loop],check=True)
    (OUT/'installed-verification.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
