"""Apply the isolated, diagnosed BOOTMGR load-policy fix to native BCD copies."""
from build_cpu_native_profile import *

def main():
    if REVISION!='r5':raise ValueError('Select r5')
    profile=read_json(PROFILE/'native-profile.json');backup=R2/'rc3-native-profile-before-load-policy.json'
    if backup.exists():raise ValueError('Policy update already started; inspect its records')
    save_json(backup,profile)
    for row in profile['wims']:
        if digest(row['path'])!=row['sha256']:raise ValueError('Candidate WIM changed')
    profile['dvd_bcd']=str(native_bcd(ROOT/'r2/inputs/DVD-BCD','DVD-BCD',dvd=True))
    results=[];changed_paths=[]
    for name in ('winre','boot','install'):
        row=next(w for w in profile['wims'] if w['wim']==name);target=Path(row['path'])
        images=[i for i in profile['plans'] if i['wim']==name]
        for image in images:
            changed=[]
            for op in image['operations']:
                if op['image_path'].lower().endswith('/config/bcd-template'):
                    key=image['wim']+'-'+str(image['source_index'])+'-BCD-Template'
                    op['source']=str(native_bcd(ROOT/'r2/inputs'/key,key));changed.append(op)
                elif op['kind']=='embedded_recovery_image' and digest(op['source'])!=op['sha256']:changed.append(op)
                if op in changed:
                    op['sha256']=digest(op['source']);changed_paths.append([name,image['output_index'],op['image_path']])
            if changed:
                script='\n'.join('add "'+Path(op['source']).as_posix()+'" "/'+op['image_path']+'"' for op in changed)+'\n'
                run_wim(['update',target,image['output_index'],'--check','--no-acls','--threads=2'],name+'-'+str(image['output_index'])+'-load-policy-update',script)
        run_wim(['optimize',target,'--check','--threads=2'],name+'-load-policy-optimize');run_wim(['verify',target],name+'-load-policy-verify')
        for image in images:
            with Wim(target) as w:
                handle=w.image(image['output_index'])
                for op in image['operations']:
                    if sha(w.read(handle,op['image_path'],limit=512*1024*1024))!=op['sha256']:raise ValueError('Policy WIM readback mismatch')
                for component in ('ntoskrnl.exe','ntdll.dll','ci.dll','halacpi.dll'):
                    if sha(w.read(handle,'Windows/System32/'+component))!=sha(pinned(component)):raise ValueError('Original CPU binary changed')
        results.append({**row,'sha256':digest(target),'bytes':target.stat().st_size})
        print(json.dumps({'policy_updated_native_wim':name,'verified':True}),flush=True)
    profile.update(wims=results,loader_nointegritychecks_for_modified_bootmgr_and_HAL=True,
        runtime_kernel_CI_state_verified=False,no_WIN7_486_CI_OFF_marker=True)
    save_json(PROFILE/'native-profile.json',profile)
    save_json(R2/'native-loader-policy-fix.json',{'status':'pass','cause':'BmMain calls BmFwVerifySelfIntegrity when load-policy NoIntegrityChecks is false; cleared certificate directory is rejected as C0000098',
        'BmMain_call_rva':'0x122c','BmFwVerifySelfIntegrity_rva':'0x423a','reject_rva':'0x42a2',
        'fix':'Enable boot-library load policy in bootmgr/loader BCD and disable HAL redetection for explicit alias',
        'changed_WIM_paths':changed_paths,'original_kernel_ntdll_ci_preserved':True,'no_kernel_CI_hook_added':True,
        'effective_runtime_kernel_CI_state_pending':True,'released_ISOs_and_user_disks_not_modified':True})

if __name__=='__main__':main()
