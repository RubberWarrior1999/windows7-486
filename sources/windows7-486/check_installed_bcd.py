"""Read private extracted BCD copies; never open the host BCD or edit a hive."""
from media_common import *
from guest_hive import Hive
from media_plan import LOADER

def main():
    assert REVISION in ['r3','r4']
    report_path=R2/'installed-readback/readback.json';readback=json.loads(report_path.read_text())
    expected_policy=dict(LOADER)
    if REVISION=='r4':expected_policy['12000030']=(1,'WIN7_486_CI_OFF\0'.encode('utf-16le'))
    results=[]
    for partition in readback['partitions']:
        for file in partition['files']:
            if file['exit_code'] or not file['guest_path'].lower().endswith(('/boot/bcd','/bcd-template')):continue
            path=report_path.parent/file['saved'];assert digest(path)==file['sha256']
            with Hive(path) as hive:objects=hive.snapshot()
            loaders=[]
            for guid,obj in objects.items():
                if int.from_bytes(obj['type'][1],'little') not in [0x10200003,0x20200003]:continue
                checks={element:obj['elements'].get(element)==desired for element,desired in expected_policy.items()}
                loaders.append({'guid':guid,'checks':checks,'all_expected_values_present':all(checks.values())})
            results.append({'partition':partition['index'],'path':file['guest_path'],'sha256':file['sha256'],
                'loaders':loaders,'all_loader_policies_present':bool(loaders) and all(row['all_expected_values_present'] for row in loaders)})
    boot_stores=[row for row in results if row['path'].lower()=='/boot/bcd']
    record('installed-bcd-check.json',{'observed_utc':now(),'read_only':True,'live_snapshot_not_atomic':True,
        'stores':results,'generated_boot_store_present':bool(boot_stores),
        'status':'pass' if boot_stores and all(row['all_loader_policies_present'] for row in results) else 'not_yet_complete'})
    print(json.dumps(results),flush=True)

if __name__=='__main__':main()
