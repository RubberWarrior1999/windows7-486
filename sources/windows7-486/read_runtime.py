"""Bounded read-only verification of the actual loaded 486 kernel/HAL/loader."""
from media_common import *
import ctypes as C
from ctypes import wintypes as W

def main():
    proof=json.loads((R2/'trial-process.json').read_text());scan=json.loads((R2/'runtime-ram.json').read_text())
    candidates=scan.get('guest_ram_candidates',[])
    if not candidates:print('ACPI RAM marker not observed yet.');return
    assert len(candidates)==1
    ram=candidates[0];host=int(ram['host_ram_base'],16);meta=json.loads((R2/'components.json').read_text())['components']
    override_path=R2/'runtime-component-override.json'
    if override_path.exists():
        override=json.loads(override_path.read_text())
        if override['pid']==proof['pid'] and override['created_filetime']==proof['created_filetime']:
            candidate=override['kernel'];path=Path(candidate['path']).resolve()
            assert path.is_relative_to((R2/'bin').resolve()) and digest(path)==candidate['sha256']
            meta['ntoskrnl.exe']=candidate
    control=json.loads((R2/'runtime-cpu-control.json').read_text()) if (R2/'runtime-cpu-control.json').exists() else {}
    if control.get('pid')!=proof['pid'] or (datetime.now(timezone.utc)-datetime.fromisoformat(control['observed_utc'])).total_seconds()>10:control={}
    previous={}
    if (R2/'runtime-history.jsonl').exists():
        for line in (R2/'runtime-history.jsonl').read_text().splitlines():
            old=json.loads(line)
            if old['pid']==proof['pid'] and old['host_ram_base']==hex(host):previous.update(old['images'])
    api=C.WinDLL('kernel32',use_last_error=True)
    api.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];api.OpenProcess.restype=W.HANDLE
    api.ReadProcessMemory.argtypes=[W.HANDLE,C.c_void_p,C.c_void_p,C.c_size_t,C.POINTER(C.c_size_t)]
    api.QueryFullProcessImageNameW.argtypes=[W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD)]
    api.GetProcessTimes.argtypes=[W.HANDLE,*([C.POINTER(W.FILETIME)]*4)];api.CloseHandle.argtypes=[W.HANDLE]
    h=api.OpenProcess(0x410,False,proof['pid'])
    if not h:raise C.WinError(C.get_last_error())
    result={'observed_utc':now(),'pid':proof['pid'],'read_only':True,'host_ram_base':hex(host),'images':{}}
    try:
        name=C.create_unicode_buffer(4096);n=W.DWORD(4096);assert api.QueryFullProcessImageNameW(h,0,name,C.byref(n))
        assert Path(name.value).resolve()==Path(proof['executable']).resolve()
        ts=[W.FILETIME() for _ in range(4)];assert api.GetProcessTimes(h,*(C.byref(t) for t in ts))
        assert ((ts[0].dwHighDateTime<<32)|ts[0].dwLowDateTime)==proof['created_filetime']
        def read(offset,size):
            assert 0<=offset<=256*1024*1024-size and 0<size<=65536
            buf=C.create_string_buffer(size);done=C.c_size_t()
            assert api.ReadProcessMemory(h,host+offset,buf,size,C.byref(done)) and done.value==size
            return buf.raw
        assert read(0x90000,4)==b'FACS','Guest RAM mapping changed during reboot'
        live_kernel=None;live_hal=None
        if control.get('kernel_base_hint'):
            live_kernel=int(control['kernel_base_hint'],16)-0x80000000
            public=symbols('ntoskrnl.exe')
            fs=int(control['fs_base'],16)
            kpcr=json.loads((REPORTS/'symbols-ntoskrnl.exe.json').read_text())['types']['_KPCR']['members']
            assert struct.unpack('<I',read(live_kernel+public['KiInitialPCR']['rva']+kpcr['SelfPcr']['offset'],4))[0]==fs
            hal_qpc=struct.unpack('<I',read(live_kernel+public['_imp__KeQueryPerformanceCounter']['rva'],4))[0]
            live_hal=hal_qpc-symbols('halacpi.dll')['KeQueryPerformanceCounter']['rva']-0x80000000
        for key,pdb in [('winload.exe','winload_prod.pdb'),('ntoskrnl.exe','ntkrnlmp.pdb'),('halacpi.dll','halacpi.pdb')]:
            if key=='winload.exe' and live_kernel is not None:continue
            row=meta[key];p=pefile.PE(row['path'])
            matches=[q for q in ram.get('physical_pe_headers',[]) if q['pdb_names']==[pdb] and q['image_bytes']==p.OPTIONAL_HEADER.SizeOfImage]
            selected=live_kernel if key=='ntoskrnl.exe' else live_hal if key=='halacpi.dll' else None
            if selected is not None:
                matches=[{'physical':hex(selected),'image_bytes':p.OPTIONAL_HEADER.SizeOfImage,'cpu_selected':True}]
            if not matches and key=='ntoskrnl.exe' and key in previous:
                cached=previous[key]
                matches=[{'physical':cached['physical'],'image_bytes':cached['size_of_image'],'cached_header':True}]
            if not matches:continue
            for q in matches:
                physical=int(q['physical'],16);entry={'physical':q['physical'],'size_of_image':q['image_bytes'],'cpu_pcr_selected':q.get('cpu_selected',False)}
                if key=='ntoskrnl.exe':
                    actual_hook=read(physical+0x3757a,6)
                    patched=actual_hook==bytes.fromhex(row['global_ud']['hook_detour'])
                    public=symbols(key)
                    admission_current=(read(physical+0x3106c1,6)==b'\x90'*6 and read(physical+0x3106c9,6)==b'\x90'*6)
                    loader=struct.unpack('<I',read(physical+public['KeLoaderBlock']['rva'],4))[0]
                    cached_admission=previous.get(key,{})
                    admission_verified=admission_current or (patched and not loader and
                        cached_admission.get('physical')==q['physical'] and
                        cached_admission.get('loaded_admission_patch_verified',False))
                    entry.update(loaded_global_ud_verified=patched,loaded_admission_patch_verified=admission_verified,
                        active_hook_bytes=actual_hook.hex(),active_kernel_patch_missing=not patched,
                        admission_init_bytes_present=admission_current,header_cached=q.get('cached_header',False),
                        software_cx8_mode=read(physical+row['global_ud']['cached_mode_rva'],1)[0] if patched else None,
                        bugcheck_data=list(struct.unpack('<5I',read(physical+public['KiBugCheckData']['rva'],20))),
                        processors=read(physical+public['KeNumberProcessors']['rva'],1)[0],
                        feature_bits=hex(struct.unpack('<I',read(physical+public['KeFeatureBits']['rva'],4))[0]))
                    entry['ci_enabled']=read(physical+public['g_CiEnabled']['rva'],1)[0]
                    if row['global_ud'].get('user_alignment'):
                        gate=row['global_ud']['labels']['admit']
                        entry['user_cas_alignment']=row['global_ud']['user_alignment']
                        entry['user_cas_gate_verified']=read(physical+gate,48)==p.get_data(gate,48)
                    if row.get('ci_policy'):
                        ci=row['ci_policy'];entry['ci_policy_hook_verified']=read(physical+ci['site_rva'],5)==p.get_data(ci['site_rva'],5)
                    if 0x80000000<=loader<0x90000000-0x58:
                        layout=json.loads((REPORTS/'symbols-ntoskrnl.exe.json').read_text())['types']['_LOADER_PARAMETER_BLOCK']['members']
                        assert layout['LoadOptions']['offset']==0x54
                        strings={}
                        for label in ['ArcBootDeviceName','ArcHalDeviceName','NtBootPathName','NtHalPathName','LoadOptions']:
                            pointer=struct.unpack('<I',read(loader-0x80000000+layout[label]['offset'],4))[0]
                            if 0x80000000<=pointer<0x90000000-2048:
                                strings[label]=read(pointer-0x80000000,2048).split(b'\0')[0].decode('ascii',errors='replace')
                        entry['loader_paths']=strings
                        if 'LoadOptions' in strings:entry['loader_options']=strings['LoadOptions']
                    for label in ['KeTickCount','KeLoaderBlock','PsInitialSystemProcess','MmAvailablePages',
                                  'MmTotalCommittedPages','MmTotalCommitLimit','MmNumberOfPagingFiles',
                                  'MmNumberOfPhysicalPages']:
                        if label in public:
                            entry[label]=hex(struct.unpack('<I',read(physical+public[label]['rva'],4))[0])
                elif key=='halacpi.dll':
                    patched=read(physical+0xa07a,5)==p.get_data(0xa07a,5)
                    state=struct.unpack('<16I',read(physical+row['state_rva'],64)) if patched else None
                    entry.update(loaded_qpc_hook_verified=patched,paired_pit_state=list(state) if state else None,
                        pit0_reload=struct.unpack('<I',read(physical+0x130c4,4))[0])
                    if 'no_hardware_tsc_write' in row.get('labels',{}):
                        hal_symbols=symbols(key)
                        entry['tsc_write_hooks_verified']={name:read(physical+hal_symbols[name]['rva'],5)==p.get_data(hal_symbols[name]['rva'],5)
                            for name in ['HalpResetProcessorCounter','HalpRestoreProcessorCounter']}
                else:
                    f=row['signature_filter'];assert read(physical+f['site_rva'],4)==bytes.fromhex(f['after'])
                    entry.update(signature_filter_verified=True,paired_pit_state=list(struct.unpack('<16I',read(physical+row['state_rva'],64))))
                result['images'][key]=entry
        kernel=result['images'].get('ntoskrnl.exe',{})
        bug=kernel.get('bugcheck_data',[0]*5)
        if bug[0]==0x78 and bug[2]:
            # Phase-zero data still uses the loader's direct KSEG0 mapping.
            # Parameter 2 is EXCEPTION_POINTERS, not the faulting EIP.
            def vr(address,size):
                assert 0x80000000<=address<0x90000000
                return read(address-0x80000000,size)
            def vd(address):return struct.unpack('<I',vr(address,4))[0]
            er,ctx=struct.unpack('<II',vr(bug[2],8))
            layout=json.loads((REPORTS/'symbols-ntoskrnl.exe.json').read_text())['types']['_CONTEXT']['members']
            registers={n:vd(ctx+layout[n]['offset']) for n in ['Eax','Ebx','Ecx','Edx','Esi','Edi','Ebp','Esp','Eip','EFlags','SegCs','SegDs']}
            exception=dict(zip(['code','flags','nested','address','parameter_count'],struct.unpack('<5I',vr(er,20))))
            address=exception['address'];module=None
            for name,row in result['images'].items():
                base=int(row['physical'],16)+0x80000000
                if base<=address<base+row['size_of_image']:
                    rva=address-base;pub=symbols(name)
                    near=sorted(((address-base-v['rva'],n) for n,v in pub.items() if v['rva']<=rva))[:3]
                    labels=sorted(((rva-v,n) for n,v in meta[name].get('labels',{}).items() if v<=rva))[:3]
                    module={'name':name,'base':hex(base),'rva':hex(rva),'nearest_symbols':near,'nearest_labels':labels}
            from capstone import Cs,CS_ARCH_X86,CS_MODE_32
            code=vr(address,48);decoder=Cs(CS_ARCH_X86,CS_MODE_32)
            frames=[];frame=registers['Ebp'];seen=set()
            while 0x80000000<=frame<0x90000000-24 and frame not in seen and len(frames)<24:
                seen.add(frame);vals=struct.unpack('<6I',vr(frame,24))
                frames.append({'frame':hex(frame),'return':hex(vals[1]),'arguments':[hex(v) for v in vals[2:]]})
                if not frame<vals[0]<frame+65536:break
                frame=vals[0]
            result['phase0_exception']={'pointers':hex(bug[2]),'record':hex(er),'context':hex(ctx),
                'exception':{k:hex(v) for k,v in exception.items()},'registers':{k:hex(v) for k,v in registers.items()},
                'module':module,'code_bytes':code.hex(),
                'instructions':[{'address':hex(i.address),'asm':i.mnemonic+' '+i.op_str} for i in decoder.disasm(code,address)],
                'stack_dwords':[hex(v) for v in struct.unpack('<32I',vr(registers['Esp'],128))],
                'frame_chain':frames,'mapping':'early loader KSEG0 direct mapping'}
        if bug[0]:
            dump=R2/f'failure-guest-ram-pid-{proof["pid"]}.bin'
            if not dump.exists():
                with dump.open('xb') as out:
                    for offset in range(0,256*1024*1024,65536):out.write(read(offset,65536))
            result['failure_guest_ram']={'path':str(dump),'bytes':dump.stat().st_size,'sha256':digest(dump),'snapshot_not_atomic':True}
    finally:api.CloseHandle(h)
    record('runtime-state.json',result)
    with (R2/'runtime-history.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(result)+'\n')
    print(json.dumps(result),flush=True)

if __name__=='__main__':main()
