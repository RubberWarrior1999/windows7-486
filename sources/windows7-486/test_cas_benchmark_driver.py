"""Validate the benchmark harness, not its performance, with modeled QPC."""
from stage2lib import *
from build_cas_benchmark_driver import DATA,REPORT,ROWS
from unicorn import Uc,UC_ARCH_X86,UC_MODE_32,UC_HOOK_CODE
from unicorn.x86_const import *

def main():
    assert REVISION=='r6'
    folder=R2/('benchmark-full' if '--full-detour' in sys.argv else 'benchmark');raw=(folder/'w7casbench.sys').read_bytes();meta=json.loads((folder/'driver.json').read_text());assert sha(raw)==meta['sha256']
    base=0x83000000;p=pefile.PE(data=raw);p.relocate_image(base);mapped=p.get_memory_mapped_image()
    u=Uc(UC_ARCH_X86,UC_MODE_32);u.ctl_set_cpu_model(UC_CPU_X86_PENTIUM)
    u.mem_map(base,align(len(mapped),4096));u.mem_write(base,mapped)
    u.mem_map(0x70000000,0x10000);u.mem_map(0x71000000,4096)
    u.mem_map(0x81000000,0x2000);u.mem_map(0xc0000000,0x400000)
    u.mem_write(base+DATA+0x108,struct.pack('<I',0x81001000));u.mem_write(0x81001000,b'\x01')
    u.mem_write(base+DATA+0x110,struct.pack('<I',0x81000000))
    operand=base+DATA+0x800
    u.mem_write(0xc0300000+((operand>>20)&0xffc),struct.pack('<I',3))
    u.mem_write(0xc0000000+((operand>>10)&0x3ffffc),struct.pack('<I',3))
    u.reg_write(UC_X86_REG_ESP,0x70008000);u.mem_write(0x70008000,struct.pack('<3I',0x71000000,0,0));u.reg_write(UC_X86_REG_EFLAGS,0x246)
    model={'qpc':0,'cpuid':0,'trap':0}
    def trace(u,address,size,_):
        if address==0x81000000:
            sp=u.reg_read(UC_X86_REG_ESP);ret,freq=struct.unpack('<II',u.mem_read(sp,8));model['qpc']+=100
            u.mem_write(freq,struct.pack('<Q',1000000));u.reg_write(UC_X86_REG_EAX,model['qpc']);u.reg_write(UC_X86_REG_EDX,0)
            u.reg_write(UC_X86_REG_ESP,sp+8);u.reg_write(UC_X86_REG_EIP,ret);return
        if address==base+meta['labels']['trap']:model['trap']+=1
        if bytes(u.mem_read(address,size))==b'\x0f\xa2':
            model['cpuid']+=1;leaf=u.reg_read(UC_X86_REG_EAX)
            for reg,value in zip((UC_X86_REG_EAX,UC_X86_REG_EBX,UC_X86_REG_ECX,UC_X86_REG_EDX),[1,0,0,0] if leaf==0 else [0x480,0,0,1]):u.reg_write(reg,value)
            u.reg_write(UC_X86_REG_EIP,address+2)
    u.hook_add(UC_HOOK_CODE,trace);u.emu_start(base+meta['entry_rva'],0x71000000,count=50000000)
    report=bytes(u.mem_read(base+REPORT,0x80+len(meta['rows'])*32));status,completed=struct.unpack_from('<II',report,16)
    assert status==2 and completed==len(meta['rows']),(status,completed)
    assert u.reg_read(UC_X86_REG_EAX)==0 and u.reg_read(UC_X86_REG_ESP)==0x7000800c
    assert model['trap']==meta['iterations']*len(meta['rows'])//2 and model['cpuid']==2
    software,native,fallback=struct.unpack('<3I',u.mem_read(base+DATA+4,12))
    assert software==model['trap'] and native==fallback==0
    for i,row in enumerate(meta['rows']):
        route,success,offset,count,ticks=struct.unpack_from('<4IQ',report,0x80+i*32)
        assert (route,success,offset,count)==(int(row['direct']),int(row['success']),row['offset'],meta['iterations'])
        assert ticks==100
    result={'status':'pass','driver_sha256':meta['sha256'],'samples':completed,'modeled_qpc_calls':model['qpc']//100,
        'trap_stub_calls':model['trap'],'software_dispatch_calls':software,'actual_driver_entry_executed':True,
        'performance_result':False,'note':'Native CMPXCHG8B is used only to validate harness semantics in Unicorn; real VM comparison must trap #UD.'}
    (folder/'harness-tests.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))

if __name__=='__main__':main()
