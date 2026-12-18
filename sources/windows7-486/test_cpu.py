"""Execute CPU emitters on Unicorn's 486 with explicitly modeled ID/CPUID.

CPUID responses and a fixed ID bit are hardware models. The emitted detection,
branch, flag preservation and register adaptation are actual guest instructions.
"""
from common import *
import itertools
import cpu
from unicorn import Uc,UcError,UC_ARCH_X86,UC_MODE_32,UC_HOOK_CODE
from unicorn.x86_const import *

REGS=[UC_X86_REG_EAX,UC_X86_REG_EBX,UC_X86_REG_ECX,UC_X86_REG_EDX,
      UC_X86_REG_ESI,UC_X86_REG_EDI,UC_X86_REG_EBP]
START=0x100000;STACK=0x200000;STOP=0x300000

def machine(code):
    u=Uc(UC_ARCH_X86,UC_MODE_32);u.ctl_set_cpu_model(UC_CPU_X86_486)
    u.mem_map(START,0x10000);u.mem_write(START,code)
    u.mem_map(STACK,0x10000);u.mem_map(STOP,4096)
    u.mem_write(STACK+0x8000,struct.pack('<I',STOP))
    u.reg_write(UC_X86_REG_ESP,STACK+0x8000)
    return u

def cpuid_case(exists,leaf,flags):
    c=Code(START);cpu.cpuid(c,None);c.emit('c3');payload=c.finish()
    u=machine(payload);before=[leaf,0x11223344,0x55667788,0xaabbccdd,0x12345678,0x87654321,0x10203040]
    for reg,value in zip(REGS,before):u.reg_write(reg,value)
    u.reg_write(UC_X86_REG_EFLAGS,flags)
    model={'previous_popfd':False,'cpuid_calls':0}
    native0=[7,0x756e6547,0x6c65746e,0x49656e69]
    native1=[0x421,0xff00ff00,0xffffffff,0xffffffff]
    def trace(u,address,size,_):
        if model['previous_popfd'] and not exists:
            u.reg_write(UC_X86_REG_EFLAGS,u.reg_read(UC_X86_REG_EFLAGS)&~0x200000)
        raw=bytes(u.mem_read(address,size));model['previous_popfd']=raw==b'\x9d'
        if raw==b'\x0f\xa2':
            assert exists,'CPUID executed although fixed ID was modeled'
            model['cpuid_calls']+=1
            values=native0 if leaf==0 else native1
            for reg,value in zip(REGS[:4],values):u.reg_write(reg,value)
            u.reg_write(UC_X86_REG_EIP,address+2)
    u.hook_add(UC_HOOK_CODE,trace)
    u.emu_start(START,STOP,count=1000)
    expected=([1,*native0[1:]] if leaf==0 else [0x421,0,0,1] if leaf==1 else [0,0,0,0]) if exists else [0]*4
    assert [u.reg_read(r) for r in REGS]==expected+before[4:]
    assert u.reg_read(UC_X86_REG_EFLAGS)==flags
    assert u.reg_read(UC_X86_REG_ESP)==STACK+0x8004
    assert model['cpuid_calls']==int(exists)
    return {'cpuid_present':exists,'leaf':hex(leaf),'flags':hex(flags),'native_query_modeled':True,'passed':True}

def cr4_case(reg,value,flags):
    from types import SimpleNamespace
    c=Code(START);cpu.cr4_write(c,SimpleNamespace(bytes=b'\x0f\x22'+bytes([0xe0+reg])))
    c.emit('c3');u=machine(c.finish());u.reg_write(UC_X86_REG_EFLAGS,flags)
    all_regs=[UC_X86_REG_EAX,UC_X86_REG_ECX,UC_X86_REG_EDX,UC_X86_REG_EBX,
        UC_X86_REG_ESP,UC_X86_REG_EBP,UC_X86_REG_ESI,UC_X86_REG_EDI]
    assert reg!=4
    before={r:0x12480000+j*4 for j,r in enumerate(all_regs) if r!=UC_X86_REG_ESP}
    before[all_regs[reg]]=value
    for r,v in before.items():u.reg_write(r,v)
    try: u.emu_start(START,STOP,count=100)
    except UcError:
        assert value!=0 and bytes(u.mem_read(u.reg_read(UC_X86_REG_EIP),2))==b'\x0f\x0b'
        rejected=True
    else:
        assert value==0 and u.reg_read(UC_X86_REG_EIP)==STOP
        assert u.reg_read(UC_X86_REG_EFLAGS)==flags
        assert u.reg_read(UC_X86_REG_ESP)==STACK+0x8004
        rejected=False
    assert all(u.reg_read(r)==v for r,v in before.items())
    return {'register':reg,'value':hex(value),'flags':hex(flags),'rejected':rejected,'passed':True}

def main():
    cases=[cpuid_case(*args) for args in itertools.product([False,True],[0,1,2,0x80000000,0xffffffff],[2,0x46,0x202,0x246])]
    writes=[cr4_case(*args) for args in itertools.product([0,1,2,3,5,6,7],[0,1,0x10,0x80,0x2000],[2,0x246])]
    report('cpu-emitter-tests.json',{'generated_utc':now(),'status':'pass','cpuid_cases':len(cases),
        'cr4_write_cases':len(writes),'cases':cases,'cr4':writes,
        'cpu_model':'Unicorn UC_CPU_X86_486','cpuid_responses_and_fixed_id_explicitly_modeled':True,
        'complete_windows_boot_validated':False})
    print(json.dumps({'status':'pass','cpuid_cases':len(cases),'cr4_write_cases':len(writes)}))

if __name__=='__main__':main()
