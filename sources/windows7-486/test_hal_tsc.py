"""Regression for the actual captured phase-zero WRMSR(0x10) failure."""
from stage2lib import *
from test_stage2 import image_machine
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import *

def main():
    state=json.loads((ROOT/'r2/runtime-state.json').read_text());failure=state['phase0_exception']
    assert failure['exception']['code']=='0xc000001d' and failure['code_bytes'].startswith('0f30')
    assert failure['registers']['Ecx']=='0x10' and failure['registers']['Eax']==failure['registers']['Edx']=='0x0'
    current=json.loads((R2/'components.json').read_text())['components']['halacpi.dll']
    prior=json.loads((ROOT/'r2/components.json').read_text())['components']['halacpi.dll']
    raw=Path(current['path']).read_bytes();original=Path(prior['path']).read_bytes();public=symbols('halacpi.dll')
    cases=[]
    register_ids={'Eax':UC_X86_REG_EAX,'Ebx':UC_X86_REG_EBX,'Ecx':UC_X86_REG_ECX,'Edx':UC_X86_REG_EDX,
        'Esi':UC_X86_REG_ESI,'Edi':UC_X86_REG_EDI,'Ebp':UC_X86_REG_EBP}
    for base in [0x400000,0x8a800000]:
        # Replay the exact original reset path after its unrelated hypervisor
        # query; intercept the unsupported opcode before Unicorn executes it.
        u=image_machine(original,base);esp=0x30008000
        u.mem_write(esp,struct.pack('<I',0x31000000));u.reg_write(UC_X86_REG_ESP,esp)
        hit=[]
        def stop(cpu,address,size,unused):
            if address==base+0x110f4:
                hit.append({n:cpu.reg_read(r) for n,r in [('eax',UC_X86_REG_EAX),('ecx',UC_X86_REG_ECX),('edx',UC_X86_REG_EDX)]});cpu.emu_stop()
        u.hook_add(UC_HOOK_CODE,stop);u.emu_start(base+0xa3ff,0x31000000,count=40)
        assert hit==[{'eax':0,'ecx':0x10,'edx':0}]
        for name in ['HalpResetProcessorCounter','HalpRestoreProcessorCounter']:
            for flags in [0x246,0x202,0x2]:
                for values in [failure['registers'],{n:hex(0x11223344+i*0x1010101) for i,n in enumerate(register_ids)}]:
                    u=image_machine(raw,base);u.mem_write(esp,struct.pack('<I',0x31000000))
                    u.reg_write(UC_X86_REG_ESP,esp);u.reg_write(UC_X86_REG_EFLAGS,flags)
                    for n,r in register_ids.items():u.reg_write(r,int(values[n],16))
                    seen=[]
                    def trace(cpu,address,size,unused):
                        seen.append(bytes(cpu.mem_read(address,size)))
                    u.hook_add(UC_HOOK_CODE,trace)
                    u.emu_start(base+public[name]['rva'],0x31000000,count=10)
                    assert u.reg_read(UC_X86_REG_EIP)==0x31000000 and u.reg_read(UC_X86_REG_ESP)==esp+4
                    assert u.reg_read(UC_X86_REG_EFLAGS)==flags
                    assert all(u.reg_read(r)==int(values[n],16) for n,r in register_ids.items())
                    assert seen==[bytes(u.mem_read(base+public[name]['rva'],5)),b'\xc3']
                    cases.append({'base':hex(base),'function':name,'flags':hex(flags),'captured_registers':values is failure['registers'],'pass':True})
    p=pefile.PE(data=raw);q=pefile.PE(data=original)
    assert p.get_data(public['WRMSR']['rva'],17)==q.get_data(public['WRMSR']['rva'],17)
    record('hal-tsc-tests.json',{'status':'pass','sha256':sha(raw),'cases':cases,'original_failure_replayed':True,
        'generic_msr_helper_unchanged':True,'all_registers_and_flags_preserved':True})
    print(json.dumps({'regression_cases':len(cases),'original_failure_replayed':True,'status':'pass'}))

if __name__=='__main__':main()
