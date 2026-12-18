"""Integrate all selected source copies into fresh, fully verified WIMs."""
from media_common import *
from wim_read import Wim

BUILD=MEDIA/'wims';BUILD.mkdir(exist_ok=True)

def check(path,index,image):
    with Wim(path) as w:
        h=w.image(index)
        for row in image['operations']:
            assert sha(w.read(h,row['image_path'],limit=512*1024*1024 if row['kind']=='embedded_recovery_image' else 64*1024*1024))==row['sha256'],row['image_path']
        renamed={r['source'] for r in image['renames']}
        for row in image['preserved']:
            if row['image_path'] not in renamed:
                assert sha(w.read(h,row['image_path']))==row['sha256'],row['image_path']
        for row in image['renames']:
            assert sha(w.read(h,row['target']))==row['sha256']
            try:w.stat(h,row['source'])
            except OSError as e:assert e.winerror in [2,3]
            else:raise AssertionError('Enabled microcode module remains')

def main():
    plan=json.loads((R2/'media-plan.json').read_text());assert plan['stage']=='ready'
    launcher=BIN/'486boot.exe';assert launcher.exists()
    boot2=next(i for i in plan['images'] if i['wim']=='boot' and i['output_index']==2)
    for image_path,source in [('Windows/System32/486boot.exe',launcher),('Windows/System32/winpeshl.ini',R2/'winpeshl.ini')]:
        boot2['operations'].append({'image_path':image_path,'source':str(source),'sha256':digest(source),'kind':'paging_bootstrap'})
    record('media-integration-plan.json',plan)
    results=[]
    previous=json.loads((R2/'wim-build.json').read_text()) if (R2/'wim-build.json').exists() else {'wims':[]}
    compact={r['wim'] for r in previous['wims'] if r['full_verify']=='pass' and digest(r['path'])==r['sha256']}
    for name in (['winre'] if any(i['wim']=='winre' for i in plan['images']) else [])+['boot','install']:
        images=[i for i in plan['images'] if i['wim']==name];source=Path(images[0]['source_wim']);target=BUILD/(name+'.wim')
        if not target.exists():
            command(['export',source,'all' if name=='boot' else images[0]['source_index'],target,
                '--compress=LZX','--check','--threads=2'],name+'-export')
        with target.open('rb') as f:header=f.read(208)
        assert struct.unpack_from('<I',header,0x2c)[0]==len(images)
        for image in images:
            index=image['output_index'];commands=[]
            for row in image['operations']:
                assert digest(row['source'])==row['sha256'],row['source']
                commands.append(f'add "{Path(row["source"]).as_posix()}" "/{row["image_path"]}"')
            with Wim(target) as w:
                h=w.image(index)
                for row in image['renames']:
                    try:raw=w.read(h,row['source'])
                    except OSError as e:
                        assert e.winerror in [2,3] and sha(w.read(h,row['target']))==row['sha256']
                    else:
                        assert sha(raw)==row['sha256']
                        commands.append(f'rename "/{row["source"]}" "/{row["target"]}"')
            script='\n'.join(commands)+'\n';(MEDIA/f'{name}-{index}.commands.txt').write_text(script,encoding='utf-8')
            command(['update',target,index,'--check','--no-acls','--threads=2'],f'{name}-{index}-update',script)
            check(target,index,image)
            print(json.dumps({'integrated_wim':name,'index':index,'verified_paths':len(image['operations'])+len(image['preserved'])}),flush=True)
        if name=='boot':command(['info',target,2,'--boot','--check'],'boot-index')
        command(['optimize',target,'--check',*(['--recompress','--compress=LZX:50','--threads=1'] if name=='boot' and name not in compact else ['--threads=2'])],name+'-optimize')
        command(['verify',target],name+'-verify')
        for image in images:check(target,image['output_index'],image)
        if name=='boot':
            with target.open('rb') as f:header=f.read(208)
            assert struct.unpack_from('<I',header,0x78)[0]==2
        result={'wim':name,'path':str(target),'sha256':digest(target),'bytes':target.stat().st_size,
            'indices':[i['output_index'] for i in images],'full_verify':'pass','all_operations_and_preserved_paths_verified':True}
        results.append(result);record('wim-build.json',{'generated_utc':now(),'status':'building','wims':results})
        print(json.dumps({'wim':name,'full_verify':'pass','bytes':result['bytes']}),flush=True)
        if name=='winre':
            install=next(i for i in plan['images'] if i['wim']=='install')
            install['operations'].append({'image_path':plan['embedded_winre']['parent_path'],
                'source':str(target),'sha256':result['sha256'],'kind':'embedded_recovery_image'})
    assert json.loads((R2/'admission-tests.json').read_text())['status']=='pass'
    record('final-media-plan.json',plan)
    record('wim-build.json',{'generated_utc':now(),'status':'final_wims_integrated_verified','wims':results,
        'source_wims_modified':False,'host_registry_modified':False,'boot_index':2,'install_edition':'Ultimate',
        'admission_patch_verified':True,'embedded_winre_updated':any(r['wim']=='winre' for r in results),
        'installation_runtime_validated':False})

if __name__=='__main__':main()
