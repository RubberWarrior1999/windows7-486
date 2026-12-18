"""Add the explicit legacy CI option to private r4 BCD copies only."""
from media_common import *
from guest_hive import Hive
import copy

ELEMENT='12000030';OPTION='WIN7_486_CI_OFF'
def patch(source,label):
    directory=R2/'hives';directory.mkdir(exist_ok=True);target=directory/label
    assert not target.exists()
    with Hive(source) as h:
        before=h.snapshot();expected=copy.deepcopy(before);loaders=[]
        for guid,obj in before.items():
            if int.from_bytes(obj['type'][1],'little') not in [0x10200003,0x20200003]:continue
            prior=obj['elements'].get(ELEMENT,(1,b'\0\0'));assert prior[0]==1
            text=prior[1].decode('utf-16le').rstrip('\0')
            text=' '.join(token for token in text.split() if token.upper()!='DISABLE_INTEGRITY_CHECKS')
            tokens=text.upper().split();assert OPTION not in tokens
            value=(text+' '+OPTION).strip()+'\0';desired=(1,value.encode('utf-16le'))
            h.put('Objects\\'+guid+'\\Elements\\'+ELEMENT,'Element',*desired)
            expected[guid]['elements'][ELEMENT]=desired;loaders.append(guid)
        assert loaders;h.save(target)
    with Hive(target) as h:assert h.snapshot()==expected
    return {'path':str(target),'sha256':digest(target),'loaders':loaders,'only_expected_elements_changed':True}
def main():
    assert REVISION=='r4'
    plan=json.loads((R2/'media-plan.json').read_text());results=[]
    for image in plan['images']:
        for op in image['operations']:
            if op['image_path'].lower().endswith('/bcd-template'):
                label=f"{image['wim']}-{image['output_index']}-BCD-Template-marker"
                row=patch(op['source'],label);op.update(source=row['path'],sha256=row['sha256']);results.append(row)
    row=patch(plan['dvd_bcd']['path'],'DVD-BCD-marker');plan['dvd_bcd'].update(path=row['path'],sha256=row['sha256']);results.append(row)
    assert len(results)==5
    record('media-plan.json',plan);record('bcd-ci-option.json',{'generated_utc':now(),'element':ELEMENT,'option':OPTION,
        'stores':results,'references':['https://learn.microsoft.com/en-us/windows-hardware/drivers/devtest/bcdedit--set',
        'https://learn.microsoft.com/en-us/windows/security/operating-system-security/data-protection/bitlocker/bcd-settings-and-bitlocker'],
        'r3_failure_effective_options':' KERNEL=NT486KRN.EXE  HAL=HAL486.DLL  EXECUTE  NOEXECUTE=ALWAYSOFF  NOPAE  NUMPROC=1',
        'guest_only':True,'host_bcd_modified':False})
    print(json.dumps({'private_bcd_stores':len(results),'element':ELEMENT,'option':OPTION}),flush=True)
if __name__=='__main__':main()
