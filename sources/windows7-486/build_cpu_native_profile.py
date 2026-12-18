"""Build a separate native-instruction profile, preserving RC4 media and VM.

Original kernel/NTDLL/CI/CPU admission. A minimal loader signature filter permits
the platform HAL. The HAL PM adapter is gated to Intel family5/model3 only.
This is the user-authorized fallback for P24T on the injected HOT-433A platform.
"""
from media_common import *
from guest_hive import Hive
from wim_read import Wim
from native_pm_hal import build_native_hal
import copy, shutil, ctypes as C

PROFILE = ROOT / 'r5/native'
INPUT = ROOT / 'r4/native-profile-inputs'
HIVES = ROOT / 'r4/hives/r5-native'

def save_json(path, value): path.write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8')

def minimal_filter(name, rva):
    raw = bytearray(pinned(name)); pe=pefile.PE(data=raw); offset=pe.get_offset_from_rva(rva)
    if raw[offset:offset+4] != bytes.fromhex('f6450c20'): raise ValueError('Unknown original validation filter')
    raw[offset:offset+4] = bytes.fromhex('33dbeb21')
    security=pe.OPTIONAL_HEADER.DATA_DIRECTORY[4]
    struct.pack_into('<II',raw,security.get_file_offset(),0,0)
    if security.Size:
        if security.VirtualAddress+security.Size!=len(raw):raise ValueError('Unexpected certificate layout')
        del raw[security.VirtualAddress:]
    return normalize(bytes(raw))[0]

def native_bcd(source, name, dvd=False):
    original=INPUT/name
    if not original.exists():shutil.copyfile(source,original)
    if digest(source)!=digest(original):raise ValueError('BCD input changed')
    target=HIVES/(name+'-load-policy')
    with Hive(original) as hive:
        before=hive.snapshot(); expected=copy.deepcopy(before)
        for guid,obj in before.items():
            kind=int.from_bytes(obj['type'][1],'little')
            changes={'16000048':(3,b'\1'),'16000049':(3,b'\0')} if kind==0x10100002 else {}
            if kind in (0x10200003,0x20200003):
                changes={'22000011':(1,'ntoskrnl.exe\0'.encode('utf-16le')),
                         '22000012':(1,'halnat.dll\0'.encode('utf-16le')),
                         '25000061':(3,(1).to_bytes(8,'little')),
                         '16000049':(3,b'\0'),'16000048':(3,b'\1'),'16000009':(3,b'\0'),'26000010':(3,b'\0')}
            if dvd:
                for element,(typ,data) in obj['elements'].items():
                    for old in ('\\sources\\boot.wim','\\Sources\\boot.wim'):
                        if old.encode('utf-16le') in data:
                            data=data.replace(old.encode('utf-16le'),'\\NATIVEX\\boot.wim'.encode('utf-16le'))
                            changes[element]=(typ,data)
            for element,(typ,data) in changes.items():
                hive.put('Objects\\'+guid+'\\Elements\\'+element,'Element',typ,data)
                expected[guid]['elements'][element]=(typ,data)
        if not target.exists():hive.save(target)
    with Hive(target) as check:
        if check.snapshot()!=expected:raise ValueError('Native BCD readback mismatch')
    if dvd and not any(b'\\\x00N\x00A\x00T\x00I\x00V\x00E\x00X\x00' in data for obj in expected.values() for typ,data in obj['elements'].values()):
        raise ValueError('Native boot WIM not selected')
    return target

def pack_bootmgr(app_raw, output):
    from stage2_prepare import unpack
    from validate import windows_checksum
    template=Path(read_json(ROOT/'bootmgr-input.json')['packed_source']).read_bytes(); _,meta=unpack(template)
    dll=C.WinDLL('ntdll'); ws=C.c_ulong();fragment=C.c_ulong()
    fn=dll.RtlGetCompressionWorkSpaceSize;fn.argtypes=[C.c_ushort,C.POINTER(C.c_ulong),C.POINTER(C.c_ulong)];fn.restype=C.c_long
    if fn(0x102,C.byref(ws),C.byref(fragment)):raise ValueError('Compression workspace error')
    workspace=C.create_string_buffer(ws.value);source=C.create_string_buffer(app_raw);dest=C.create_string_buffer(len(app_raw)*2);size=C.c_ulong()
    fn=dll.RtlCompressBuffer;fn.argtypes=[C.c_ushort,C.c_void_p,C.c_ulong,C.c_void_p,C.c_ulong,C.c_ulong,C.POINTER(C.c_ulong),C.c_void_p];fn.restype=C.c_long
    if fn(0x102,source,len(app_raw),dest,len(dest),4096,C.byref(size),workspace):raise ValueError('Compression failed')
    prefix=bytearray(template[:meta['start']]);struct.pack_into('<II',prefix,meta['header']+4,size.value,len(app_raw))
    result=bytearray(bytes(prefix)+dest.raw[:size.value]+b'\0');envelope=meta['header']+16
    pe=pefile.PE(data=result[envelope:]);field=envelope+pe.OPTIONAL_HEADER.get_field_absolute_offset('CheckSum')
    struct.pack_into('<I',result,field,windows_checksum(bytes(result[envelope:]))[1])
    if unpack(bytes(result))[0]!=app_raw:raise ValueError('BOOTMGR compression mismatch')
    output.write_bytes(result)
    return {'path':str(output),'bytes':len(result),'sha256':sha(result),'app_sha256':sha(app_raw)}

def read_json(path):return json.loads(path.read_text(encoding='utf-8'))

def compile_launcher():
    text=(ROOT/'r2/486boot.c').read_text(encoding='utf-8')
    extra=r'''
static void native_image_argument(WCHAR *command){
    WCHAR media=0;
    DWORD drives=GetLogicalDrives();
    for(WCHAR drive=L'C';drive<=L'Z';drive++){
        if(!(drives&(1u<<(drive-L'A'))) || drive==L'X')continue;
        WCHAR tag[]=L"C:\\W7NAT.TAG";tag[0]=drive;
        if(GetFileAttributesW(tag)==INVALID_FILE_ATTRIBUTES)continue;
        if(media && media!=drive)fail(L"Multiple native installation media found.",ERROR_DUP_NAME);
        media=drive;
    }
    if(!media)fail(L"Native installation media marker is missing. Setup was not started.",ERROR_FILE_NOT_FOUND);
    WCHAR image[]=L"C:\\NATIVEX\\install.wim";image[0]=media;
    if(GetFileAttributesW(image)==INVALID_FILE_ATTRIBUTES)fail(L"Native installation image is missing.",ERROR_FILE_NOT_FOUND);
    WCHAR *end=command;while(*end)end++;
    end=append(end,L" /installfrom:\"");end=append(end,image);append(end,L"\"");
}
'''
    # Raw template above uses C quotes directly after JSON/Python processing.
    extra=extra.replace('\\"','"') if 'L\\"' in extra else extra
    marker='void __stdcall entry(void)'
    if marker not in text:
        match=re.search(r'void\s+(?:WINAPI\s+)?entry\s*\(\s*(?:void)?\s*\)',text)
        if not match:raise ValueError('Unknown launcher entry point')
        at=match.start()
    else:at=text.index(marker)
    text=text[:at]+extra+'\n'+text[at:]
    needle='code=run(exe,command);logcode("Windows Setup exit ",code);ExitProcess(code);'
    if text.count(needle)!=1:raise ValueError('Unknown Setup launcher call')
    text=text.replace(needle,'native_image_argument(command);\n    '+needle)
    (ROOT/'r5/486boot.c').write_text(text,encoding='utf-8')
    script=(ROOT/'r2/build-bootstrap.sh').read_text().replace('/windows7-486/r2','/windows7-486/r5')
    (ROOT/'r5/build-native-bootstrap.sh').write_text(script,encoding='utf-8',newline='\n')
    command=['wsl.exe','-u','root','--','bash','/mnt/c/Users/user/Downloads/windows7-486/r5/build-native-bootstrap.sh']
    run=subprocess.run(command,capture_output=True,text=True,timeout=120)
    (PROFILE/'launcher-build.stdout.txt').write_text(run.stdout,encoding='utf-8')
    (PROFILE/'launcher-build.stderr.txt').write_text(run.stderr,encoding='utf-8')
    if run.returncode:raise RuntimeError(run.stderr[-4000:])
    target=PROFILE/'w7native.exe';shutil.copyfile(ROOT/'r5/bin/486boot.exe',target)
    (PROFILE/'winpeshl.ini').write_text('[LaunchApp]\nAppPath = %SYSTEMROOT%\\System32\\w7native.exe\n',encoding='ascii')
    return target

def run_wim(arguments,label,script=None):
    with (PROFILE/(label+'.stdout.txt')).open('wb') as out,(PROFILE/(label+'.stderr.txt')).open('wb') as err:
        run=subprocess.run([str(WIMEXE),*map(str,arguments)],input=script.encode('utf-8') if script else None,stdout=out,stderr=err,timeout=3600)
    if run.returncode:raise RuntimeError(label+': '+(PROFILE/(label+'.stderr.txt')).read_text(errors='replace')[-3000:])

def main():
    if REVISION!='r5':raise ValueError('Select revision r5')
    PROFILE.mkdir(parents=True,exist_ok=True);INPUT.mkdir(parents=True,exist_ok=True);HIVES.mkdir(parents=True,exist_ok=True)
    if (PROFILE/'native-profile.json').exists():raise ValueError('Native profile already completed')
    tests=read_json(ROOT/'r5/selector-native-tests.json')
    if tests['status']!='pass':raise ValueError('Native tests required')
    hal,hal_report=build_native_hal();hal_path=PROFILE/'halnat.dll';hal_path.write_bytes(hal)
    if tests.get('native_hal_sha256')!=sha(hal):raise ValueError('Native HAL tests do not match binary')
    save_json(ROOT/'r5/native-hal.json',hal_report)
    winload=minimal_filter('winload.exe',0x29677);winload_path=PROFILE/'winload.exe';winload_path.write_bytes(winload)
    bootapp=minimal_filter('bootmgr-app.exe',0x21eba)
    native_bootmgr=pack_bootmgr(bootapp,PROFILE/'BOOTMGR')
    dvd_app=bytearray(bootapp)
    needle='\\Boot\\BCD'.encode('utf-16le');replacement='\\Natv\\BCD'.encode('utf-16le')
    count=dvd_app.count(needle)
    if count!=1:raise ValueError('Unexpected BOOTMGR BCD path count: '+str(count))
    dvd_app=dvd_app.replace(needle,replacement)
    dvd_bootmgr=pack_bootmgr(checksum(bytes(dvd_app)),PROFILE/'BOOTNAT')
    dvd_bcd=native_bcd(ROOT/'r2/inputs/DVD-BCD','DVD-BCD',dvd=True)
    launcher=compile_launcher()
    old_plan=read_json(ROOT/'r4/media-plan.json');plans=[]
    def operation(path,source,kind='native_platform_adapter'):
        return {'image_path':path,'source':str(source),'sha256':digest(source),'kind':kind}
    for old in old_plan['images']:
        source_index=old['source_index'];key=old['wim']+'-'+str(source_index)
        image={k:copy.deepcopy(old[k]) for k in ('wim','source_wim','source_index','output_index','renames')}
        ops=[]
        for op in old['operations']:
            path=op['image_path'];lower=path.lower();leaf=lower.rsplit('/',1)[-1]
            if op['kind']=='replacement' and leaf in ('winload.exe','bootmgr','winlogon.exe','winsetup.dll'):
                source=winload_path if leaf=='winload.exe' else Path(native_bootmgr['path']) if leaf=='bootmgr' else Path(op['source'])
                ops.append(operation(path,source))
            elif lower.endswith('/config/bcd-template'):
                target=native_bcd(ROOT/'r2/inputs'/(key+'-BCD-Template'),key+'-BCD-Template')
                ops.append(operation(path,target,'native_bcd_template'))
            elif lower.endswith(('/config/system','/config/software')):
                ops.append(copy.deepcopy(op))
        ops.append(operation('Windows/System32/halnat.dll',hal_path))
        if old['wim']=='boot' and old['output_index']==2:
            ops.extend([operation('Windows/System32/w7native.exe',launcher),operation('Windows/System32/winpeshl.ini',PROFILE/'winpeshl.ini')])
        image['operations']=ops;image['preserved']=[op for op in old['preserved'] if op['image_path'].lower().endswith(('ntoskrnl.exe','halacpi.dll'))]
        plans.append(image)
    results=[]
    for name in ('winre','boot','install'):
        images=[i for i in plans if i['wim']==name];target=PROFILE/(name+'.wim')
        if target.exists():raise ValueError('Native WIM already exists: '+name)
        run_wim(['export',images[0]['source_wim'],'all' if name=='boot' else images[0]['source_index'],target,'--compress=LZX','--check','--threads=2'],name+'-export')
        for image in images:
            lines=['add "'+Path(op['source']).as_posix()+'" "/'+op['image_path']+'"' for op in image['operations']]
            lines+=['rename "/'+op['source']+'" "/'+op['target']+'"' for op in image['renames']]
            run_wim(['update',target,image['output_index'],'--check','--no-acls','--threads=2'],name+'-'+str(image['output_index'])+'-update','\n'.join(lines)+'\n')
        if name=='boot':run_wim(['info',target,2,'--boot','--check'],name+'-boot-index')
        run_wim(['optimize',target,'--check','--threads=2'],name+'-optimize');run_wim(['verify',target],name+'-verify')
        for image in images:
            with Wim(target) as w:
                handle=w.image(image['output_index'])
                for op in image['operations']:
                    if sha(w.read(handle,op['image_path'],limit=512*1024*1024))!=op['sha256']:raise ValueError('Native integration mismatch')
                for component in ('ntoskrnl.exe','ntdll.dll','ci.dll','halacpi.dll'):
                    raw=w.read(handle,'Windows/System32/'+component)
                    if sha(raw)!=sha(pinned(component)):raise ValueError('Original native component changed: '+component)
        result={'wim':name,'path':str(target),'bytes':target.stat().st_size,'sha256':digest(target),'full_verify':'pass'}
        results.append(result);print(json.dumps({'native_wim':name,'bytes':result['bytes'],'verified':True}),flush=True)
        if name=='winre':
            install=next(i for i in plans if i['wim']=='install')
            install['operations'].append(operation('Windows/System32/Recovery/Winre.wim',target,'embedded_recovery_image'))
    report={'profile':'family >=5 native CPU instructions; P24T-specific platform PM adapter', 'wims':results,
        'hal':hal_report,'bootmgr':native_bootmgr,'dvd_bootmgr':dvd_bootmgr,'dvd_bcd':str(dvd_bcd),'launcher_sha256':digest(launcher),
        'kernel_ntdll_ci_original':True,'cpu_feature_masking':False,'software_cx8_emulation':False,'synthetic_100MHz_clock':False,
        'kernel_CI_hook_added':False,'loader_signature_filter_for_platform_HAL':True,'runtime_boot_validated':False,
        'loader_nointegritychecks_for_modified_bootmgr_and_HAL':True,'runtime_kernel_CI_state_verified':False,
        'board_injection_remains_HOT433A_specific':True,'plans':plans}
    save_json(PROFILE/'native-profile.json',report)
    print(json.dumps({'native_profile':'built_and_read_back','runtime_boot_validated':False}))

if __name__=='__main__':main()
