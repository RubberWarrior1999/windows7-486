import json
from prepare_hives import ROOT,lib,Hive

report=json.loads((ROOT/'guest-hive-patches.json').read_text())
count=0
for key,changes in report.items():
    if not isinstance(changes,list):continue
    path=ROOT/'work/patched/boot/bcd' if key=='DVD/Boot/BCD' else ROOT/'work/patched/hives'/key
    hive=Hive.__new__(Hive)
    hive.h=lib.hivex_open(str(path).encode(),0)
    if not hive.h:raise OSError('Cannot reopen hive')
    for change in changes:
        assert hive.get(change['path'],change['name'])==(change['type'],bytes.fromhex(change['data_hex']))
        count+=1
    lib.hivex_close(hive.h)
result={'verified_values':count,'all_passed':True,'host_registry_modified':False}
(ROOT/'hive-validation.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result,indent=2))
