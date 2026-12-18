"""Validate a preserved SYSTEM hive and prepare a native Setup retry."""
from media_common import *
from guest_hive import Hive
from prepare_setup_retry0 import logical_snapshot,KEY,VALUE


def main():
    assert REVISION=='r4'
    stopped=json.loads((R2/'trial-stopped.json').read_text());process=json.loads((R2/'trial-process.json').read_text());assert stopped['pid']==process['pid']
    post=json.loads((R2/'post-chkdsk-preserved.json').read_text());assert post['vm_stopped_for_copy']
    inspection=json.loads((R2/'temp-cluster-owners-post-chkdsk-1428164.json').read_text());assert inspection['overlap_ranges_count']==0
    captured=R2/'post-chkdsk-evidence/installed-readback/p1-28-SYSTEM';assert captured.read_bytes()==b''
    source=R2/'temp-corruption-evidence/installed-readback/p1-28-SYSTEM';assert digest(source)=='868be0b32fee59bd04370a2126999826323a41ff80afec66048e95023a219863'
    target=R2/'hives/SYSTEM-post-chkdsk-recovery';assert not target.exists()
    with Hive(source) as hive:
        assert hive.get('Select','Current')==(4,struct.pack('<I',1))
        assert hive.get(KEY,VALUE)==(4,struct.pack('<I',1))
        before_keys,before=logical_snapshot(hive)
        hive.put(KEY,VALUE,4,bytes(4));hive.save(target)
    with Hive(target) as hive:
        after_keys,after=logical_snapshot(hive);assert hive.get(KEY,VALUE)==(4,bytes(4))
        assert hive.get('ControlSet001\\Control\\Session Manager','BootExecute')==(7,'autocheck autochk *\0\0'.encode('utf-16-le'))
    assert before_keys==after_keys and before.keys()==after.keys()
    changed=[k for k in before if before[k]!=after[k]];assert changed==[(KEY,VALUE)]
    raw=target.read_bytes();assert raw[:4]==b'regf' and raw[4:8]==raw[8:12]
    result={'generated_utc':now(),'partition':1,'guest_path':'/Windows/System32/config/SYSTEM','source':str(target),
        'source_sha256':digest(target),'source_bytes':len(raw),'preserved_hive_source':str(source),'preserved_hive_sha256':digest(source),
        'expected_old_sha256':sha(b''),'expected_old_bytes':0,'only_logical_value_changed':KEY+'\\'+VALUE,
        'hive_before':1,'hive_after':0,'keys_verified':len(before_keys),'values_verified':len(before),'completion_3_not_written':True,
        'post_chkdsk_disk_backup_sha256':post['sha256'],'clear_hive_header_sequences_equal':True,
        'log_files_to_preserve_by_rename':['SYSTEM.LOG1','SYSTEM.LOG2'],'kernel_and_bcd_unchanged':True,
        'installation_or_repair_outcome_validated':False}
    record('post-chkdsk-system-recovery-plan.json',result)
    print(json.dumps(result),flush=True)


if __name__=='__main__':main()
