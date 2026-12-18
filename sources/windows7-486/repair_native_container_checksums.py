"""Normalize candidate native PEs, repair only their WIM copies and verify.

Uses the retained r5 candidate containers; never modifies a released ISO or VM
disk. Kernel, NTDLL and CI remain exact original files.
"""
from build_cpu_native_profile import *
from validate import windows_checksum

def main():
    if REVISION!='r5':raise ValueError('Select r5')
    profile=read_json(PROFILE/'native-profile.json')
    backup=R2/'rc2-native-profile-before-normalization.json'
    if backup.exists():raise ValueError('Repair already started; inspect its recorded state')
    save_json(backup,profile)
    for row in profile['wims']:
        if digest(row['path'])!=row['sha256']:raise ValueError('Native candidate WIM changed')
    for name in ('halnat.dll','winload.exe','BOOTMGR','BOOTNAT'):
        original=PROFILE/name;shutil.copyfile(original,R2/('rc2-before-normalization-'+name))
    hal,meta=build_native_hal()
    tests=read_json(R2/'selector-native-tests.json')
    if tests.get('native_hal_sha256')!=sha(hal):raise ValueError('Matching normalized HAL tests required')
    (PROFILE/'halnat.dll').write_bytes(hal);save_json(R2/'native-hal.json',meta)
    (PROFILE/'winload.exe').write_bytes(minimal_filter('winload.exe',0x29677))
    bootapp=minimal_filter('bootmgr-app.exe',0x21eba)
    profile['bootmgr']=pack_bootmgr(bootapp,PROFILE/'BOOTMGR')
    needle='\\Boot\\BCD'.encode('utf-16le');replacement='\\Natv\\BCD'.encode('utf-16le')
    if bootapp.count(needle)!=1:raise ValueError('Unknown BOOTMGR path layout')
    dvd=checksum(bootapp.replace(needle,replacement))
    profile['dvd_bootmgr']=pack_bootmgr(dvd,PROFILE/'BOOTNAT')
    checks=[]
    for name in ('halnat.dll','winload.exe'):
        data=(PROFILE/name).read_bytes();pe=pefile.PE(data=data)
        if windows_checksum(data)[0]!=windows_checksum(data)[1]:raise ValueError('PE checksum mismatch')
        sorted_sections=sorted((s for s in pe.sections if s.SizeOfRawData),key=lambda s:s.PointerToRawData)
        end=sorted_sections[0].PointerToRawData
        for section in sorted_sections:
            if section.PointerToRawData!=end:raise ValueError('Stale gap remains')
            end+=section.SizeOfRawData
        if end!=len(data):raise ValueError('Unmapped trailing bytes remain')
        checks.append({'component':name,'sha256':sha(data),'bytes':len(data),'checksum':windows_checksum(data)[1],
                       'raw_sections_contiguous':True,'unmapped_tail_bytes':0})
    results=[]
    for name in ('winre','boot','install'):
        row=next(w for w in profile['wims'] if w['wim']==name);target=Path(row['path'])
        images=[i for i in profile['plans'] if i['wim']==name]
        for image in images:
            changed=[]
            for op in image['operations']:
                new_hash=digest(op['source'])
                if new_hash!=op['sha256']:
                    if Path(op['source']).resolve() not in {PROFILE/'halnat.dll',PROFILE/'winload.exe',PROFILE/'BOOTMGR',PROFILE/'winre.wim'}:
                        raise ValueError('Unexpected source change during checksum repair')
                    changed.append((op,op['sha256']));op['sha256']=new_hash
            if changed:
                script='\n'.join('add "'+Path(op['source']).as_posix()+'" "/'+op['image_path']+'"' for op,old in changed)+'\n'
                run_wim(['update',target,image['output_index'],'--check','--no-acls','--threads=2'],name+'-'+str(image['output_index'])+'-normalized-update',script)
        run_wim(['optimize',target,'--check','--threads=2'],name+'-normalized-optimize');run_wim(['verify',target],name+'-normalized-verify')
        for image in images:
            with Wim(target) as w:
                handle=w.image(image['output_index'])
                for op in image['operations']:
                    if sha(w.read(handle,op['image_path'],limit=512*1024*1024))!=op['sha256']:raise ValueError('Normalized native WIM mismatch')
                for component in ('ntoskrnl.exe','ntdll.dll','ci.dll','halacpi.dll'):
                    if sha(w.read(handle,'Windows/System32/'+component))!=sha(pinned(component)):raise ValueError('Original CPU component changed')
        result={**row,'sha256':digest(target),'bytes':target.stat().st_size};results.append(result)
        print(json.dumps({'normalized_native_wim':name,'verified':True,'bytes':result['bytes']}),flush=True)
    profile.update(wims=results,hal=meta,normalized_pe_checks=checks,checksum_failure_corrected_but_boot_pending=True)
    save_json(PROFILE/'native-profile.json',profile)
    save_json(R2/'native-normalization-repair.json',{'status':'pass','changed_native_components':checks,
        'no_released_ISO_or_VM_disk_modified':True,'original_kernel_ntdll_ci_unchanged':True,
        'native_boot_after_fix_validated':False})

if __name__=='__main__':main()
