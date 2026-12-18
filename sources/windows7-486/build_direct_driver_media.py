"""r6: integrate direct driver patches into copied RC4 WIMs, retain r5 selector.

Never changes a previous ISO/WIM, the native payloads, or an installed disk.
"""
from media_common import *
from wim_read import Wim
from build_wims import check
import shutil,copy,argparse

def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))

def main():
    if REVISION!='r6':raise ValueError('Select revision r6')
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,default=WORKSPACE/'Windows7-SP1-x86-486-Pentium-ACPI-r6-rc2-direct-drivers.iso');args=parser.parse_args()
    drivers=read(R2/'direct-driver-components.json');tests=read(R2/'direct-driver-tests.json')
    if tests['status']!='pass' or tests['component_manifest_sha256']!=digest(R2/'direct-driver-components.json'):
        raise ValueError('Matching emitted driver tests required')
    selected=[r for r in drivers['components'] if r['changes']]
    if drivers.get('candidate')!='rc2':raise ValueError('RC2 pageability admission required')
    for r in selected:
        if digest(r['path'])!=r['sha256']:raise ValueError('Driver output changed')
    source=read(ROOT/'r96/wim-build.json');plan=copy.deepcopy(read(ROOT/'r96/final-media-plan.json'))
    results=[];verified=[];embedded=None
    previous=read(R2/'driver-wim-build.json') if (R2/'driver-wim-build.json').exists() else {'wims':[]}
    if previous.get('candidate')!='rc2':previous={'wims':[]}
    done={r['wim']:r for r in previous['wims']}
    for name in ('winre','boot','install'):
        original=next(r for r in source['wims'] if r['wim']==name)
        if digest(original['path'])!=original['sha256']:raise ValueError('Frozen source changed')
        target=MEDIA/'rc2'/(name+'-direct.wim');target.parent.mkdir(exist_ok=True);images=[i for i in plan['images'] if i['wim']==name]
        # Reconstruct exact operations even when resuming an already verified WIM.
        for image in images:
            image['operations']=[o for o in image['operations'] if o['kind']!='embedded_recovery_image']
            with Wim(original['path']) as w:
                h=w.image(image['output_index'])
                for r in drivers['components']:
                    for location in r['locations']:
                        if location['wim']!=name or location['index']!=image['output_index']:continue
                        if sha(w.read(h,location['path']))!=r['source_sha256']:raise ValueError('RC4 driver no longer matches audit')
                        if r['changes']:
                            image['operations'].append({'image_path':location['path'].replace('\\','/'),'source':r['path'],'sha256':r['sha256'],'kind':'direct_driver_cas'})
            if name=='install':
                image['operations'].append({'image_path':plan['embedded_winre']['parent_path'],'source':embedded['path'],'sha256':embedded['sha256'],'kind':'embedded_recovery_image'})
        if name in done:
            result=done[name]
            if Path(result['path'])!=target or digest(target)!=result['sha256']:raise ValueError('Completed r6 WIM changed')
        else:
            if target.exists():raise ValueError('Incomplete WIM exists; preserve it before retry: '+str(target))
            shutil.copyfile(original['path'],target)
            for image in images:
                ops=[o for o in image['operations'] if o['kind'] in ('direct_driver_cas','embedded_recovery_image')]
                if ops:
                    script='\n'.join(f'add "{Path(o["source"]).as_posix()}" "/{o["image_path"]}"' for o in ops)+'\n'
                    (MEDIA/f'{name}-{image["output_index"]}-direct.commands.txt').write_text(script,encoding='utf-8')
                    command(['update',target,image['output_index'],'--check','--no-acls','--threads=2'],f'{name}-{image["output_index"]}-direct-update',script)
            command(['optimize',target,'--check','--threads=2'],name+'-direct-optimize')
            command(['verify',target],name+'-direct-verify')
            result={**original,'path':str(target),'sha256':digest(target),'bytes':target.stat().st_size,'full_verify':'pass','direct_driver_paths_verified':True}
        for image in images:
            check(target,image['output_index'],image)
            with Wim(target) as w:
                h=w.image(image['output_index'])
                for r in drivers['components']:
                    for location in r['locations']:
                        if location['wim']==name and location['index']==image['output_index']:
                            expected=r['sha256'] if r['changes'] else r['source_sha256']
                            assert sha(w.read(h,location['path']))==expected
                            verified.append({'wim':name,'index':image['output_index'],'path':location['path'],'sha256':expected,'patched':bool(r['changes'])})
        results.append(result)
        if name=='winre':embedded=result
        record('driver-wim-build.json',{'status':'building','candidate':'rc2','wims':results})
        print(json.dumps({'wim':name,'verified':True,'bytes':result['bytes']}),flush=True)
    record('wim-build.json',{**source,'generated_utc':now(),'wims':results,'direct_driver_tests':'direct-driver-tests.json','installation_runtime_validated':False})
    record('driver-wim-build.json',{'status':'pass','candidate':'rc2','wims':results,'verified_driver_paths':verified,'all_source_wims_preserved':True,'embedded_winre_updated':True})
    record('media-plan.json',plan);record('final-media-plan.json',plan)
    # Preserve CPU selection and both payloads from the tested r5 release.
    for name in ('components.json','bootstrap.json'):
        record(name,read(ROOT/'r5'/name))
    extras=read(ROOT/'r5/cpu-extra-files.json')
    for name,r in extras['files'].items():
        if digest(r['path'])!=r['sha256']:raise ValueError('Frozen native/selector payload changed: '+name)
    note=R2/'CPU-PROFILES-R6-RC2.TXT'
    note.write_text((ROOT/'r5/CPU-PROFILES.TXT').read_text(encoding='utf-8')+'\nR6 direct-driver update:\n'
        f'{len(selected)} drivers / {drivers["total_direct_sites"]} verified direct CAS sites in the 486 WIMs.\n'
        'Direct dispatch also checks EFLAGS.ID, effective family and CX8 at runtime.\n'
        'Non-admitted sites retain the #UD fallback. Native family>=5 WIMs are unchanged.\n'
        'P24T remains GenuineIntel family5/model3, independent of stepping.\n'
        'No performance gain or complete fresh installation is claimed without measurement.\n',encoding='utf-8')
    extras['files']['/CPU-PROFILES.TXT']={'path':str(note),'sha256':digest(note)}
    record('cpu-extra-files.json',extras)
    output=args.output.resolve()
    if output.exists():raise ValueError('Refuse overwrite of ISO')
    subprocess.run([sys.executable,str(ROOT/'master_iso.py'),'--output',str(output),'--content-revision','r6',
        '--single-boot-entry','--source-date-epoch','1298505600','--extra-files-manifest',str(R2/'cpu-extra-files.json')],check=True)
    iso=read(R2/'iso.json');old=read(ROOT/'r5/iso.json')
    old_files={r['path'].casefold():r for r in old['verified_files']};new_files={r['path'].casefold():r for r in iso['verified_files']}
    changes=[p for p,r in old_files.items() if new_files[p]['sha256']!=r['sha256']]
    if set(changes)!={'/sources/boot.wim','/sources/install.wim','/486-readme.txt','/cpu-profiles.txt'}:raise ValueError('Unexpected ISO change: '+str(changes))
    release={'revision':'r6 RC2','iso':{k:iso[k] for k in ('path','bytes','sha256')},'drivers':len(selected),'direct_sites':drivers['total_direct_sites'],
        'retained_fallback_sites':drivers['total_fallback_sites'],'changed_r5_files':changes,'selector_unchanged_from_r5':True,
        'native_WIMs_byte_identical_to_r5':True,'P24T_family5_model3_all_steppings':True,'boot_validated':False,'clean_install_validated':False,
        'performance_measured':False,'existing_user_disk_modified':False,'RC1_D1_fix':'MmPageEntireDriver drivers retain original instructions and resident-kernel #UD backend'}
    record('direct-driver-release.json',release);print(json.dumps(release),flush=True)

if __name__=='__main__':main()
