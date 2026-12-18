"""Seed a separate revision without changing the failed r2 evidence/media."""
from media_common import *
import shutil

def main():
    assert REVISION=='r3' and not (R2/'components.json').exists()
    prior=ROOT/'r2';copied=[]
    for name in ['components.json','clock-components.json','global-ud.json','global-ud-provenance.json',
                 'timer-tests.json','trap-tests.json','signature-tests.json','direct-cx8-tests.json',
                 'admission-tests.json','media-plan.json','bootstrap.json','source-wims.json',
                 'ram-patch.json','helper-provenance.json']:
        shutil.copyfile(prior/name,R2/name);copied.append(name)
    for name in ['486boot.c','build-bootstrap.sh','winpeshl.ini']:
        shutil.copyfile(prior/name,R2/name)
    shutil.copyfile(prior/'bin/486boot.exe',BIN/'486boot.exe')
    state=json.loads((prior/'wim-build.json').read_text());assert state['status']=='final_wims_integrated_verified'
    (MEDIA/'wims').mkdir(exist_ok=True)
    for row in state['wims']:
        source=Path(row['path']);assert digest(source)==row['sha256']
        target=MEDIA/'wims'/source.name;assert not target.exists()
        shutil.copyfile(source,target);assert digest(target)==row['sha256'];row['path']=str(target)
    record('wim-build.json',state)
    record('revision-parent.json',{'generated_utc':now(),'parent':'r2','copied_manifests':copied,
        'parent_iso':json.loads((prior/'iso.json').read_text())['sha256'],
        'parent_failure':json.loads((prior/'runtime-state.json').read_text()),'parent_media_preserved':True})
    print(json.dumps({'revision':REVISION,'parent_media_preserved':True}),flush=True)

if __name__=='__main__':main()
