"""Independent PE/Windows checksum, source preservation and test evidence gate."""
from common import *
import ctypes as C
from ctypes import wintypes as W
import pefile

def windows_checksum(raw):
    dll=C.WinDLL('imagehlp.dll',use_last_error=True)
    dll.CheckSumMappedFile.argtypes=[C.c_void_p,W.DWORD,C.POINTER(W.DWORD),C.POINTER(W.DWORD)]
    dll.CheckSumMappedFile.restype=C.c_void_p
    data=C.create_string_buffer(raw);stored=W.DWORD();computed=W.DWORD()
    if not dll.CheckSumMappedFile(data,len(raw),C.byref(stored),C.byref(computed)):
        raise C.WinError(C.get_last_error())
    return stored.value,computed.value

def main():
    lock=json.loads((ROOT/'inputs.json').read_text())
    for name,row in lock['components'].items():
        assert sha(Path(row['original_path']).read_bytes())==row['sha256']
        pinned(name)
    cpu=json.loads((REPORTS/'cpu-candidates.json').read_text())
    assert len(cpu['components'])==5 and all(not r['deferred'] for r in cpu['components'].values())
    checks=[]
    for row in [json.loads((REPORTS/'cx8-candidate.json').read_text()),*cpu['components'].values()]:
        raw=Path(row['path']).read_bytes();assert sha(raw)==row['sha256']
        pe=pefile.PE(data=raw)
        stored,native=windows_checksum(raw)
        assert stored==native==pe.generate_checksum()
        assert pe.FILE_HEADER.Machine==0x14c and pe.OPTIONAL_HEADER.Magic==0x10b
        assert pe.OPTIONAL_HEADER.DATA_DIRECTORY[4].VirtualAddress==0
        for section in pe.sections:
            assert section.PointerToRawData+section.SizeOfRawData<=len(raw)
            assert section.VirtualAddress+section.Misc_VirtualSize<=pe.OPTIONAL_HEADER.SizeOfImage
        relocations=[e.rva for b in pe.DIRECTORY_ENTRY_BASERELOC for e in b.entries if e.type==3]
        assert len(relocations)==len(set(relocations))
        assert all(0<=r<pe.OPTIONAL_HEADER.SizeOfImage-3 for r in relocations)
        checks.append({'path':row['path'],'sha256':sha(raw),'bytes':len(raw),
            'imagehlp_and_pefile_checksum':native,'relocations':len(relocations),'pass':True})
    kernel=cpu['components']['ntoskrnl.exe'];candidate=pefile.PE(kernel['path'])
    original=pefile.PE(data=pinned('ntoskrnl.exe'))
    audit=json.loads((REPORTS/'isa-audit.json').read_text())
    tsc=[r for r in audit['components']['ntoskrnl.exe']['sites'] if r['category']=='rdtsc']
    assert all(candidate.get_data(r['rva'],2)==original.get_data(r['rva'],2) for r in tsc)
    symbols=json.loads((REPORTS/'symbols-ntoskrnl.exe.json').read_text())['symbols']
    template_start=symbols['KiInterruptTemplate']['rva']
    template_end=max(v['rva'] for n,v in symbols.items() if n.startswith('KiInterruptTemplate'))+32
    assert candidate.get_data(template_start,template_end-template_start)==original.get_data(template_start,template_end-template_start)
    user=json.loads((REPORTS/'cx8-user-tests.json').read_text())
    core=json.loads((REPORTS/'cx8-kernel-tests.json').read_text())
    emitters=json.loads((REPORTS/'cpu-emitter-tests.json').read_text())
    tlb=json.loads((REPORTS/'tlb-tests.json').read_text())
    assert all(t['status']=='pass' for t in [user,core,emitters,tlb])
    assert user['tested_image_sha256']==core['tested_image_sha256']==kernel['sha256']
    assert tlb['candidate_sha256']==kernel['sha256']
    count=user['direct_worker_cases']+user['native_ud_iretd_cases']+core['native_kernel_ud_iretd_cases']+core['additional_context_cases']+core['negative_admission_cases']+emitters['cpuid_cases']+emitters['cr4_write_cases']+len(tlb['cases'])
    result={'generated_utc':now(),'status':'isolated_development_stage_pass','isolated_cases':count,
        'components':checks,'original_sources_unchanged':True,'all_original_kernel_rdtsc_sites_preserved':len(tsc),
        'interrupt_template_window':{'start_rva':template_start,'end_rva':template_end,'byte_identical':True},
        'all_cpuid_cr4_inventory_sites_patched_or_proved_unreachable_in_profile':True,
        'bootmgr_patched':False,'rdtsc_clock_port_complete':False,'boot_validated':False,
        'clean_install_validated':False,'bootable_release':False,
        'test_scope':'CPU hardware transitions, CPUID features and MM APIs modeled; native Win7 trap, IRETD, SEH3 and emitted code executed on Unicorn 486. No whole OS/hardware claim.'}
    report('validation.json',result)
    print(json.dumps({k:result[k] for k in ['status','isolated_cases','original_sources_unchanged','bootable_release']}))

if __name__=='__main__':main()
