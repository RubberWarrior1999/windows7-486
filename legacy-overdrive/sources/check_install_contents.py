import hashlib
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
folder=ROOT/'work/verify-install/Windows/System32'
checks=[]
for name in ['hal.dll','halacpi.dll','halacpi-tsc.dll']:
    assert digest(folder/name)==digest(ROOT/'work/patched/halacpi-tsc.dll')
    checks.append(name)
for name in ['SOFTWARE','SYSTEM','BCD-Template']:
    assert digest(folder/'config'/name)==digest(ROOT/'work/patched/hives/install/5'/name)
    checks.append('config/'+name)
original=next(p for p in (ROOT/'work/components/install/5').rglob('ntdll.dll') if p.stat().st_size)
assert digest(folder/'ntdll.dll')==digest(original)
checks.append('ntdll.dll unchanged')
assert digest(folder/'mcupdate_GenuineIntel.dll.overdrive-original')==digest(ROOT/'work/components/install/5/Windows/System32/mcupdate_GenuineIntel.dll')
result={'all_passed':True,'verified_files':checks,'microcode_preserved_under_original_suffix':True,
        'full_installation_completed':False}
(ROOT/'install-wim-content-verification.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result,indent=2))
