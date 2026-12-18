"""Execute the actual patched non-PGE kernel TLB path on Unicorn 486."""
from common import *
import pefile
from unicorn import Uc,UC_ARCH_X86,UC_MODE_32,UC_HOOK_CODE
from unicorn.x86_const import *

def main():
    meta=json.loads((REPORTS/'cpu-candidates.json').read_text())['components']['ntoskrnl.exe']
    raw=Path(meta['path']).read_bytes();assert sha(raw)==meta['sha256']
    cases=[]
    for base in [0x400000,0x804d7000]:
        p=pefile.PE(data=raw);p.relocate_image(base);image=p.get_memory_mapped_image()
        for flags in [2,0x46,0x202,0x246]:
            u=Uc(UC_ARCH_X86,UC_MODE_32);u.ctl_set_cpu_model(UC_CPU_X86_486)
            u.mem_map(base,(len(image)+4095)&~4095);u.mem_write(base,image)
            u.mem_map(0x20000000,65536);u.mem_map(0x30000000,4096)
            u.mem_write(0x20008000,struct.pack('<I',0x30000000))
            u.reg_write(UC_X86_REG_ESP,0x20008000);u.reg_write(UC_X86_REG_EFLAGS,flags)
            u.reg_write(UC_X86_REG_CR3,0x123000)
            hit=[]
            def trace(u,address,size,_):
                hit.append(address-base)
                assert bytes(u.mem_read(address,size)) not in [b'\x0f\x20\xe0',b'\x0f\x22\xe0']
            u.hook_add(UC_HOOK_CODE,trace)
            u.emu_start(base+0x55517,0x30000000,count=30)
            assert 0x55529 in hit and 0x55520 not in hit and 0x55525 not in hit
            assert u.reg_read(UC_X86_REG_CR3)==0x123000
            assert u.reg_read(UC_X86_REG_EAX)==0 and u.reg_read(UC_X86_REG_ECX)==0x123000
            assert u.reg_read(UC_X86_REG_EFLAGS)==flags&~1
            assert u.reg_read(UC_X86_REG_ESP)==0x20008004
            cases.append({'base':hex(base),'flags':hex(flags),'actual_cr3_flush_executed':True,'no_cr4_executed':True})
    report('tlb-tests.json',{'generated_utc':now(),'status':'pass','cases':cases,'candidate_sha256':sha(raw),
        'hardware_tlb_effects_verified':False,'profile':'non-PGE only'})
    print(json.dumps({'status':'pass','actual_win7_tlb_path_cases':len(cases)}))

if __name__=='__main__': main()
