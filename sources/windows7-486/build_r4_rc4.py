"""Build RC4 in a new workspace from frozen RC3 WIMs plus the captured CAS fix."""
from media_common import *
from build_wims import check
import argparse,shutil

def main():
    assert REVISION=='r4'
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--build-revision',default='r96');parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    assert re.fullmatch(r'r[2-9][0-9]*',args.build_revision) and args.build_revision not in ['r2','r3','r4','r95']
    work=ROOT/args.build_revision;output=args.output.resolve();assert not work.exists() and not output.exists() and output.parent.is_dir()
    old=json.loads((R2/'iso.json').read_text());assert old['sha256']=='e2f189c1ee9a62ff13f2464474a49cc555f03ada394365445c5ffa1547d1f2b1'
    fix=json.loads((R2/'user-cas-alignment-fix-build.json').read_text())['component'];assert digest(fix['path'])==fix['sha256']
    for name in ['user-cas-alignment-candidate-tests.json','ci-policy-tests-cas4.json']:assert json.loads((R2/name).read_text())['status']=='pass'
    source=json.loads((R2/'wim-build.json').read_text());assert source['status']=='final_wims_integrated_verified'
    parent=json.loads((R2/'components.json').read_text());parent_sha=parent['components']['ntoskrnl.exe']['sha256'];parent['components']['ntoskrnl.exe']=fix
    work.mkdir();media=work/'media';build=media/'wims';build.mkdir(parents=True)
    (work/'components.json').write_text(json.dumps(parent,indent=2),encoding='utf-8')
    for name in ['bootstrap.json','media-plan.json','admission-tests.json']:shutil.copyfile(R2/name,work/name)
    plan=json.loads((R2/'final-media-plan.json').read_text());changed=[]
    for image in plan['images']:
        for op in image['operations']:
            if op['sha256']==parent_sha:
                assert op['image_path'].lower()=='windows/system32/nt486krn.exe'
                op.update(source=fix['path'],sha256=fix['sha256']);changed.append((image['wim'],image['output_index'],op['image_path']))
    assert len(changed)==4
    def run_wim(arguments,label,script=None):
        with (media/(label+'.stdout.txt')).open('wb') as out,(media/(label+'.stderr.txt')).open('wb') as err:
            run=subprocess.run([str(WIMEXE),*map(str,arguments)],input=script.encode('utf-8') if script else None,stdout=out,stderr=err,timeout=3600)
        if run.returncode:raise RuntimeError(label+': '+(media/(label+'.stderr.txt')).read_text(errors='replace')[-2000:])
    results=[];wims={w['wim']:w for w in source['wims']}
    for name in ['winre','boot','install']:
        origin=Path(wims[name]['path']);target=build/(name+'.wim');before=(origin.stat().st_size,origin.stat().st_mtime_ns)
        assert digest(origin)==wims[name]['sha256'];shutil.copyfile(origin,target);assert digest(target)==wims[name]['sha256']
        assert before==(origin.stat().st_size,origin.stat().st_mtime_ns)
        images=[i for i in plan['images'] if i['wim']==name]
        for image in images:
            operations=[op for op in image['operations'] if op['sha256']==fix['sha256'] or op['kind']=='embedded_recovery_image']
            for op in operations:assert digest(op['source'])==op['sha256']
            commands='\n'.join('add "'+Path(op['source']).as_posix()+'" "/'+op['image_path']+'"' for op in operations)+'\n'
            run_wim(['update',target,image['output_index'],'--check','--no-acls','--threads=2'],name+'-'+str(image['output_index'])+'-update',commands)
            check(target,image['output_index'],image)
        run_wim(['optimize',target,'--check','--threads=2'],name+'-optimize');run_wim(['verify',target],name+'-verify')
        for image in images:check(target,image['output_index'],image)
        result={'wim':name,'path':str(target),'sha256':digest(target),'bytes':target.stat().st_size,
            'indices':[i['output_index'] for i in images],'full_verify':'pass','all_operations_and_preserved_paths_verified':True}
        results.append(result);print(json.dumps({'rc4_wim':name,'verified':True,'bytes':result['bytes']}),flush=True)
        if name=='winre':
            install=next(i for i in plan['images'] if i['wim']=='install');embedded=[op for op in install['operations'] if op['kind']=='embedded_recovery_image'];assert len(embedded)==1
            embedded[0].update(source=str(target),sha256=result['sha256'])
    (work/'final-media-plan.json').write_text(json.dumps(plan,indent=2),encoding='utf-8')
    (work/'wim-build.json').write_text(json.dumps({'generated_utc':now(),'status':'final_wims_integrated_verified','wims':results,
        'source_wims_modified':False,'embedded_winre_updated':True,'installation_runtime_validated':False},indent=2),encoding='utf-8')
    env=dict(os.environ,WINDOWS7_486_REVISION=args.build_revision)
    subprocess.run([sys.executable,str(ROOT/'master_iso.py'),'--output',str(output),'--content-revision','r4','--single-boot-entry'],env=env,cwd=WORKSPACE,check=True)
    new=json.loads((work/'iso.json').read_text());old_files={r['path']:(r['bytes'],r['sha256']) for r in old['verified_files']};new_files={r['path']:(r['bytes'],r['sha256']) for r in new['verified_files']}
    assert old_files.keys()==new_files.keys()
    differences=[path for path in old_files if old_files[path]!=new_files[path]]
    assert {p.lower() for p in differences}=={'/sources/boot.wim','/sources/install.wim'}
    result={'generated_utc':now(),'status':'pass','candidate':'r4 RC4','workspace':str(work),'iso':new,
        'parent_iso_sha256':old['sha256'],'changed_iso_payload_paths':differences,'changed_kernel_aliases':changed,
        'kernel_sha256':fix['sha256'],'nsi_original_no_diagnostic_dll_in_iso':True,'clean_install_validated':False}
    (work/'rc4-build-check.json').write_text(json.dumps(result,indent=2),encoding='utf-8');record('rc4-build-check.json',result)
    print(json.dumps({'rc4_iso':str(output),'sha256':new['sha256'],'bytes':new['bytes'],'changed_payload_files':len(differences)}),flush=True)

if __name__=='__main__':main()
