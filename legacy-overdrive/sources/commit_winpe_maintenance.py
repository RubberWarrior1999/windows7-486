"""WSL: preserve changed sectors, commit the successful maintenance overlay.

No commit occurs unless the native repair log reports exact payload/hard-link
success and QEMU has exited. The original sectors remain in a compact backup.
"""
from pathlib import Path
import datetime, hashlib, json, os, subprocess
ROOT=Path('/mnt/c/Users/user/Downloads/windows7-overdrive-acpi')
OUT=ROOT/'work/winlogon-integration/maintenance'
DISK=ROOT/'vm/overdrive-256/disk.img'
OVERLAY=OUT/'repair-overlay.qcow2'
BACKUP=OUT/'original-sectors.bin'
MANIFEST=OUT/'sector-backup.json'
JOURNAL=OUT/'commit.json'

def execute(*args):
    return subprocess.check_output(list(map(str,args)),text=True)

def main():
    run=json.loads((OUT/'run.json').read_text())
    assert run['completed'] and run['exit_code']==0
    native_log=(OUT/'guest-repair.log').read_text()
    assert 'SUCCESS_SIGNED_PAYLOAD_BOTH_PATHS_AND_HARD_LINKS_VERIFIED' in native_log
    assert 'REQUEST_NATIVE_WINPE_SHUTDOWN' in native_log and 'FAIL_' not in native_log
    if BACKUP.exists() or MANIFEST.exists() or JOURNAL.exists():
        raise FileExistsError('Maintenance commit/backup already exists')
    chain=json.loads(execute('/usr/bin/qemu-img','info','--backing-chain','--output=json',OVERLAY))
    assert len(chain)==2 and chain[0]['format']=='qcow2' and chain[1]['format']=='raw'
    assert Path(chain[1]['filename']).resolve()==DISK.resolve()
    assert chain[0]['virtual-size']==chain[1]['virtual-size']==DISK.stat().st_size==21474754560
    subprocess.run(['/usr/bin/qemu-img','check','-f','qcow2',str(OVERLAY)],check=True)
    mapping=json.loads(execute('/usr/bin/qemu-img','map','--output=json',OVERLAY))
    ranges=[dict(start=row['start'],length=row['length']) for row in mapping if row['depth']==0]
    assert ranges and sum(row['length'] for row in ranges)<=512*1024*1024
    end=0
    for row in ranges:
        assert row['start']>=end and row['start']%512==row['length']%512==0
        end=row['start']+row['length'];assert end<=DISK.stat().st_size
    with DISK.open('rb') as source,BACKUP.open('xb') as backup:
        for row in ranges:
            source.seek(row['start']);row['backup_offset']=backup.tell()
            digest=hashlib.sha256();remaining=row['length']
            while remaining:
                block=source.read(min(remaining,1024*1024))
                assert block;backup.write(block);digest.update(block);remaining-=len(block)
            row['sha256']=digest.hexdigest()
        backup.flush();os.fsync(backup.fileno())
    with BACKUP.open('rb') as backup:
        for row in ranges:
            backup.seek(row['backup_offset']);digest=hashlib.sha256();remaining=row['length']
            while remaining:
                block=backup.read(min(remaining,1024*1024));assert block;digest.update(block);remaining-=len(block)
            assert digest.hexdigest()==row['sha256']
    manifest=dict(disk=str(DISK),disk_bytes=DISK.stat().st_size,backup=str(BACKUP),
                  backup_bytes=BACKUP.stat().st_size,backup_verified=True,ranges=ranges)
    MANIFEST.write_text(json.dumps(manifest,indent=2))
    report=dict(started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                native_repair_success_verified=True,original_sector_backup_verified=True,
                backup_bytes=BACKUP.stat().st_size,write_pending=True,completed=False)
    JOURNAL.write_text(json.dumps(report,indent=2))
    try:
        subprocess.run(['/usr/bin/qemu-img','commit','-d','-f','qcow2',str(OVERLAY)],check=True)
        subprocess.run(['/usr/bin/qemu-img','compare','-f','qcow2','-F','raw',str(OVERLAY),str(DISK)],check=True)
        os.sync()
        report.update(completed=True,write_pending=False,overlay_and_disk_identical=True,
                      finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    except BaseException:
        report['rollback_attempted']=True
        with BACKUP.open('rb') as backup,DISK.open('r+b') as target:
            for row in ranges:
                backup.seek(row['backup_offset']);target.seek(row['start']);remaining=row['length']
                while remaining:
                    block=backup.read(min(remaining,1024*1024));assert block;target.write(block);remaining-=len(block)
            target.flush();os.fsync(target.fileno())
        report.update(write_pending=False,original_sectors_restored=True)
        JOURNAL.write_text(json.dumps(report,indent=2))
        raise
    JOURNAL.write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
