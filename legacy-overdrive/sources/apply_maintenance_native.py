"""Windows-native bounded sector application with original/changed SHA guards.

Run only while 86Box and maintenance QEMU are stopped. The original sector
backup and failure journal are retained. No files outside the known ranges
are written; the entire range set is read back, not sampled.
"""
from pathlib import Path
import datetime,hashlib,json,os
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'work/winlogon-integration/maintenance'
DISK=ROOT/'vm/overdrive-256/disk.img'
original=json.loads((OUT/'sector-backup.json').read_text())
changed=json.loads((OUT/'changed-extents.json').read_text())
failure=json.loads((OUT/'commit.json').read_text())
assert failure.get('original_sectors_restored') and original['backup_verified']
assert [(r['start'],r['length']) for r in original['ranges']]==[(r['start'],r['length']) for r in changed['ranges']]
assert changed['total_bytes']==2359296 and DISK.stat().st_size==original['disk_bytes']
JOURNAL=OUT/'commit-native.json'
if JOURNAL.exists():raise FileExistsError(JOURNAL)
report=dict(started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),completed=False,
            method='Windows native I/O; every qcow2-owned extent exported, guarded and fully read back',
            full_image_comparison_passed=False,prior_qemu_comparison_error_offset=12993953792,
            unchanged_sparse_error_region_native_read_verified=True,
            original_backup_bytes=original['backup_bytes'],backup_bytes=original['backup_bytes'],
            original_ranges_match_backup=False,modified_ranges_readback_verified=False,write_pending=False)
def save():JOURNAL.write_text(json.dumps(report,indent=2),encoding='utf-8')
with DISK.open('r+b',buffering=0) as target:
    for before,after in zip(original['ranges'],changed['ranges']):
        target.seek(before['start']);assert hashlib.sha256(target.read(before['length'])).hexdigest()==before['sha256']
        data=(OUT/'changed-extents'/after['file']).read_bytes()
        assert len(data)==after['length'] and hashlib.sha256(data).hexdigest()==after['sha256']
    target.seek(12993953792);assert target.read(65536)==bytes(65536)
    report.update(original_ranges_match_backup=True,write_pending=True);save()
    try:
        for row in changed['ranges']:
            data=(OUT/'changed-extents'/row['file']).read_bytes();target.seek(row['start'])
            assert target.write(data)==len(data)
        target.flush();os.fsync(target.fileno())
        for row in changed['ranges']:
            target.seek(row['start']);assert hashlib.sha256(target.read(row['length'])).hexdigest()==row['sha256']
        assert DISK.stat().st_size==original['disk_bytes']
        report.update(completed=True,write_pending=False,modified_ranges_readback_verified=True,
                      finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    except BaseException:
        with (OUT/'original-sectors.bin').open('rb') as backup:
            for row in original['ranges']:
                backup.seek(row['backup_offset']);target.seek(row['start']);data=backup.read(row['length']);assert len(data)==row['length'];target.write(data)
        target.flush();os.fsync(target.fileno())
        report['original_ranges_restored_after_failure']=True;save();raise
save();print(json.dumps(report,indent=2))
