"""Read only r6 loaded-driver hooks/counters, tied to exact owned process."""
from media_common import *
import ctypes as C
from ctypes import wintypes as W

def main():
    assert REVISION=='r6'
    proof=json.loads((R2/'trial-process.json').read_text());state=json.loads((R2/'runtime-progress.json').read_text())
    assert proof['pid']==state['pid'];host=int(json.loads((R2/'runtime-state.json').read_text())['host_ram_base'],16)
    api=C.WinDLL('kernel32',use_last_error=True)
    api.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];api.OpenProcess.restype=W.HANDLE
    api.ReadProcessMemory.argtypes=[W.HANDLE,C.c_void_p,C.c_void_p,C.c_size_t,C.POINTER(C.c_size_t)]
    api.QueryFullProcessImageNameW.argtypes=[W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD)]
    api.GetProcessTimes.argtypes=[W.HANDLE,*([C.POINTER(W.FILETIME)]*4)];api.CloseHandle.argtypes=[W.HANDLE]
    h=api.OpenProcess(0x410,False,proof['pid']);assert h
    try:
        name=C.create_unicode_buffer(4096);size=W.DWORD(4096);times=[W.FILETIME() for _ in range(4)]
        assert api.QueryFullProcessImageNameW(h,0,name,C.byref(size)) and Path(name.value).resolve()==Path(proof['executable']).resolve()
        assert api.GetProcessTimes(h,*(C.byref(t) for t in times))
        assert (times[0].dwHighDateTime<<32)|times[0].dwLowDateTime==proof['created_filetime']
        assert digest(proof['executable'])==proof['executable_sha256']
        def physical(at,count):
            if not 0<=at<=256*1024*1024-count or not 0<count<=65536:raise ValueError('RAM read outside probe')
            buf=C.create_string_buffer(count);done=C.c_size_t()
            assert api.ReadProcessMemory(h,host+at,buf,count,C.byref(done)) and done.value==count
            return buf.raw
        def pd(at):return struct.unpack('<I',physical(at,4))[0]
        directory=int(state['page_directory'],16)
        def virtual(at,count):
            out=bytearray()
            while count:
                chunk=min(count,4096-(at&4095));pde=pd(directory+(at>>22)*4)
                if not pde&1:raise ValueError('PDE not present')
                if pde&0x80:location=(pde&0xffc00000)+(at&0x3fffff)
                else:
                    pte=pd((pde&0xfffff000)+((at>>12)&1023)*4)
                    if not pte&1:raise ValueError('PTE not present')
                    location=(pte&0xfffff000)+(at&4095)
                out.extend(physical(location,chunk));at+=chunk;count-=chunk
            return bytes(out)
        assert physical(0x90000,4)==b'FACS'
        kernel=int(state['kernel_base'],16);syms=symbols('ntoskrnl.exe')
        # Drivers bind the public PE export. The matched PDB also contains an
        # internal count with this undecorated name at a different RVA.
        original_kernel=pefile.PE(data=pinned('ntoskrnl.exe'))
        count_export=next(e.address for e in original_kernel.DIRECTORY_ENTRY_EXPORT.symbols if e.name==b'KeNumberProcessors')
        expected_processors=kernel+count_export
        bug=list(struct.unpack('<5I',virtual(kernel+syms['KiBugCheckData']['rva'],20)))
        manifest=json.loads((R2/'direct-driver-components.json').read_text());results=[];not_resident=[]
        modules={m['name'].lower():m for m in state['modules']}
        for row in manifest['components']:
            if not row['changes'] or row['name'].lower() not in modules:continue
            module=modules[row['name'].lower()];base=int(module['base'],16);pe=pefile.PE(row['path'])
            if module['bytes']!=pe.OPTIONAL_HEADER.SizeOfImage:raise ValueError('Loaded driver SizeOfImage mismatch: '+row['name'])
            try:
                prefix=virtual(base+row['labels']['dispatch'],32)
                actual=virtual(base+row['state_rva'],16)
                pointer=struct.unpack('<I',virtual(base+row['state_iat_rva'],4))[0]
            except ValueError as e:
                not_resident.append({'driver':row['name'],'reason':str(e)});continue
            assert prefix==pe.get_data(row['labels']['dispatch'],32)
            mode=actual[0];counts=struct.unpack_from('<3I',actual,4)
            if pointer!=expected_processors or virtual(pointer,1)!=b'\x01':
                raise ValueError('Processor import mismatch in '+row['name']+': actual='+hex(pointer)+' expected='+hex(expected_processors))
            checked=0;unavailable=0
            for change in row['changes']:
                rva=int(change.get('hook_site',change['site']),16)
                try:loaded=virtual(base+rva,change['length'])
                except ValueError:unavailable+=1;continue
                if loaded!=pe.get_data(rva,change['length']):raise ValueError('Loaded hook mismatch: '+row['name'])
                checked+=1
            results.append({'driver':row['name'],'base':hex(base),'output_sha256':row['sha256'],'dispatch_prefix_verified':True,
                'processor_import_verified':True,'mode':mode,'software_calls':counts[0],'native_calls':counts[1],'fallback_calls':counts[2],
                'resident_hooks_verified':checked,'nonresident_hooks_not_read':unavailable})
        result={'status':'observed','observed_utc':now(),'pid':proof['pid'],'created_filetime':proof['created_filetime'],
            'read_only':True,'snapshot_not_atomic':True,'source_progress_utc':state['observed_utc'],'bugcheck':bug,
            'KeNumberProcessors_export_rva':hex(count_export),'pdb_internal_processor_count_rva':hex(syms['KeNumberProcessors']['rva']),
            'loaded_patched_drivers':results,'nonresident_dispatcher_or_state':not_resident,'total_software_calls':sum(r['software_calls'] for r in results),
            'total_native_calls':sum(r['native_calls'] for r in results),'total_fallback_calls':sum(r['fallback_calls'] for r in results),
            'current_installed_user_disk_connected':False,'performance_measured':False,'clean_install_validated':False}
        if results and result['total_software_calls'] and not any(bug) and not not_resident:result['status']='direct_software_execution_observed_without_bugcheck'
        record('direct-driver-runtime-proof.json',result)
        with (R2/'direct-driver-runtime-history.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(result)+'\n')
        print(json.dumps(result))
    finally:api.CloseHandle(h)

if __name__=='__main__':main()
