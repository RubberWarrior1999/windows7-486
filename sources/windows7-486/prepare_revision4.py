"""Seed r4 from the preserved r3 first-stage media and failure evidence."""
from media_common import *
import shutil

def main():
    assert REVISION=='r4' and not (R2/'components.json').exists()
    prior=ROOT/'r3';copied=[]
    failure=json.loads((prior/'process1-failure-analysis.json').read_text(encoding='utf-8'))
    assert failure['parameters']==['0xc0000428','0x3','0x0','0x0']
    for name in ['components.json','clock-components.json','global-ud.json','global-ud-provenance.json',
        'timer-tests.json','trap-tests.json','signature-tests.json','direct-cx8-tests.json',
        'admission-tests.json','hal-tsc-tests.json','hal-tsc-correction.json','media-plan.json',
        'bootstrap.json','source-wims.json','ram-patch.json','helper-provenance.json']:
        shutil.copyfile(prior/name,R2/name);copied.append(name)
    for name in ['486boot.c','build-bootstrap.sh','winpeshl.ini']:shutil.copyfile(prior/name,R2/name)
    shutil.copyfile(prior/'bin/486boot.exe',BIN/'486boot.exe')
    state=json.loads((prior/'wim-build.json').read_text());assert state['status']=='final_wims_integrated_verified'
    (MEDIA/'wims').mkdir(exist_ok=True)
    for row in state['wims']:
        source=Path(row['path']);assert digest(source)==row['sha256']
        target=MEDIA/'wims'/source.name;assert not target.exists()
        shutil.copyfile(source,target);assert digest(target)==row['sha256'];row['path']=str(target)
    record('wim-build.json',state)
    record('revision-parent.json',{'generated_utc':now(),'parent':'r3','copied_manifests':copied,
        'parent_iso':json.loads((prior/'iso.json').read_text())['sha256'],'parent_failure':failure,'parent_media_preserved':True})
    print(json.dumps({'revision':REVISION,'parent':'r3','parent_media_preserved':True}),flush=True)
if __name__=='__main__':main()
