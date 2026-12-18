"""Promote the independently tested CPU admission correction through every WIM."""
from media_common import *
from wim_read import Wim
from build_wims import check

def main():
    admission=json.loads((R2/'admission-tests.json').read_text());assert admission['status']=='pass'
    plan=json.loads((R2/'media-plan.json').read_text())
    state=json.loads((R2/'wim-build.json').read_text());assert state['status']=='all_wims_integrated_verified'
    results=[];winre=None
    for row in sorted(state['wims'],key=lambda r:['winre','boot','install'].index(r['wim'])):
        path=Path(row['path']);assert digest(path)==row['sha256']
        images=[i for i in plan['images'] if i['wim']==row['wim']]
        for image in images:
            alias=next(o for o in image['operations'] if o['image_path'].lower()=='windows/system32/nt486krn.exe')
            commands=[f'add "{Path(alias["source"]).as_posix()}" "/{alias["image_path"]}"']
            if row['wim']=='install' and winre:
                extra={'image_path':plan['embedded_winre']['parent_path'],'source':winre['path'],
                    'sha256':winre['sha256'],'kind':'embedded_recovery_image'}
                image['operations'].append(extra)
                commands.append(f'add "{Path(extra["source"]).as_posix()}" "/{extra["image_path"]}"')
            command(['update',path,image['output_index'],'--check','--no-acls','--threads=2'],
                f'{row["wim"]}-{image["output_index"]}-admission','\n'.join(commands)+'\n')
            check(path,image['output_index'],image)
        command(['optimize',path,'--check','--threads=2'],row['wim']+'-final-optimize')
        command(['verify',path],row['wim']+'-final-verify')
        for image in images:check(path,image['output_index'],image)
        updated={**row,'sha256':digest(path),'bytes':path.stat().st_size,'admission_verified':True}
        results.append(updated)
        if row['wim']=='winre':winre=updated
        print(json.dumps({'final_wim':row['wim'],'integrity':'pass','private_kernel_checked':True}),flush=True)
    record('wim-build.json',{**state,'generated_utc':now(),'status':'final_wims_integrated_verified','wims':results,
        'admission_patch_verified':True,'embedded_winre_updated':bool(winre)})
    record('final-media-plan.json',plan)

if __name__=='__main__':main()
