"""Prepare the captured CAS correction and restore original NSI for a real test."""
from media_common import *
from guest_hive import Hive
from prepare_setup_retry0 import logical_snapshot
import shutil

def main():
    assert REVISION=='r4'
    assert json.loads((R2/'trial-process.json').read_text())['pid']==json.loads((R2/'trial-stopped.json').read_text())['pid']
    fix=json.loads((R2/'user-cas-alignment-fix-build.json').read_text())['component']
    unit=json.loads((R2/'user-cas-alignment-candidate-tests.json').read_text());assert unit['status']=='pass' and len(unit['cases'])>=48
    ci=json.loads((R2/'ci-policy-tests-cas4.json').read_text());assert ci['status']=='pass' and ci['sha256']==fix['sha256']
    data=json.loads((R2/'installed-readback/readback.json').read_text());assert not (R2/'offline-cas4-recovery-plan.json').exists()
    files={f['guest_path']:f for p in data['partitions'] if p['index']==1 for f in p['files'] if f['exit_code']==0}
    system=files['/Windows/System32/config/SYSTEM'];source=R2/'installed-readback'/system['saved'];assert digest(source)==system['sha256']
    backup=R2/'hives/SYSTEM-before-cas4-recovery';target=R2/'hives/SYSTEM-cas4-recovery'
    assert not backup.exists() and not target.exists();shutil.copyfile(source,backup)
    key='Setup\\Status\\ChildCompletion';name='setup.exe'
    with Hive(backup) as hive:
        assert hive.get(key,name)==(4,struct.pack('<I',1))
        before_keys,before=logical_snapshot(hive);hive.put(key,name,4,bytes(4));hive.save(target)
    with Hive(target) as hive:after_keys,after=logical_snapshot(hive)
    assert before_keys==after_keys and before.keys()==after.keys()
    changed=[k for k in before if before[k]!=after[k]];assert changed==[(key,name)]
    original=R2/'diagnostics-nsi/original/nsisvc.dll';trace=json.loads((R2/'nsi-lock-trace-build.json').read_text())
    assert digest(original)==trace['source_sha256']
    assert files['/Windows/System32/nsisvc.dll']['sha256']==trace['sha256']
    assert files['/Windows/System32/nt486krn.exe']['sha256']=='95bac40dda79f7f059dbb9ee8ef989edd01bbe87ee3c83fa6d230374acab968d'
    writes=[]
    for guest,path in [('/Windows/System32/config/SYSTEM',target),('/Windows/System32/nt486krn.exe',Path(fix['path'])),('/Windows/System32/nsisvc.dll',original)]:
        writes.append({'guest_path':guest,'source':str(path),'sha256':digest(path),'expected_old_sha256':files[guest]['sha256']})
    record('offline-cas4-recovery-plan.json',{'generated_utc':now(),'disk':str(R2/'vm/disk.img'),'partition':1,'writes':writes,
        'keys_verified':len(before_keys),'values_verified':len(before),'only_hive_value_changed':key+'\\'+name,
        'hive_before':1,'hive_after':0,'completion_value_3_not_written':True,'original_nsi_restored':True,'private_nsi_trace_removed':True,
        'root_cause_evidence':'nsi-cas-fault-context.json','kernel_sha256':fix['sha256']})
    print(json.dumps({'prepared':True,'files':len(writes),'only_hive_change':'ChildCompletion 1->0','nsi_original':True}))

if __name__=='__main__':main()
