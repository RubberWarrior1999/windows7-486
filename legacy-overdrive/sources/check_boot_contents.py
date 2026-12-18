import hashlib
import json
import struct
from pathlib import Path
ROOT=Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


checks=[]
for index in (1,2):
    folder=ROOT/f'work/verify-boot/{index}/Windows/System32'
    for name in ['halacpi-tsc.dll','hal.dll','halacpi.dll']:
        assert digest(folder/name)==digest(ROOT/'work/patched/halacpi-tsc.dll')
        checks.append(f'boot/{index}/{name}')
    assert digest(folder/'ntdll.dll')==digest(ROOT/f'work/components/boot/{index}/Windows/System32/ntdll.dll')
    checks.append(f'boot/{index}/ntdll.dll unchanged')
    for name in ['SOFTWARE','SYSTEM','BCD-Template']:
        assert digest(folder/'config'/name)==digest(ROOT/f'work/patched/hives/boot/{index}'/name)
        checks.append(f'boot/{index}/config/{name}')
assert digest(ROOT/'work/verify-boot/2/sources/winsetup.dll')==digest(ROOT/'work/patched/boot2/winsetup.dll')
with (ROOT/'work/patched/boot.wim').open('rb') as stream: header=stream.read(208)
assert header[:8]==b'MSWIM\0\0\0'
assert struct.unpack_from('<I',header,120)[0]==2
result={'verified_files':checks,'winsetup_in_boot2_verified':True,
        'boot_index':2,'all_passed':True,'ntdll_binary_patch_applied':False}
(ROOT/'boot-wim-content-verification.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result,indent=2))
