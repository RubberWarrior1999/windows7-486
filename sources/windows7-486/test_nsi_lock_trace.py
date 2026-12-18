"""Execute diagnostic wrappers and check API/stack/register/flag preservation."""
from media_common import *
from test_stage2 import image_machine
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import *

def main():
    m=json.loads((R2/'nsi-lock-trace-build.json').read_text());raw=Path(m['path']).read_bytes();assert sha(raw)==m['sha256']
    cases=[]
    for base in [0x400000,0x72f30000]:
        u=image_machine(raw,base);u.mem_map(0,4096);u.mem_write(0x24,struct.pack('<I',1972))
        p=pefile.PE(data=raw);imports={i.name.decode():i.address-p.OPTIONAL_HEADER.ImageBase for x in p.DIRECTORY_ENTRY_IMPORT for i in x.imports if i.name}
        for api in ['EnterCriticalSection','LeaveCriticalSection']:
            u.mem_write(base+imports[api],struct.pack('<I',0x31000040))
            for selected in [True,False]:
                for flags in [0x202,0x246,0x293]:
                    cs=base+m['lock_rva'] if selected else 0x30000200;sp=0x30008000
                    u.mem_write(cs,struct.pack('<6I',0,0xffffffff,0,0,0,0));u.mem_write(base+m['data_rva'],bytes(0x40+256*64))
                    u.mem_write(sp,struct.pack('<II',0x31000000,cs));u.reg_write(UC_X86_REG_ESP,sp);u.reg_write(UC_X86_REG_EFLAGS,flags)
                    regs=[UC_X86_REG_EBX,UC_X86_REG_ECX,UC_X86_REG_EDX,UC_X86_REG_ESI,UC_X86_REG_EDI,UC_X86_REG_EBP]
                    for n,reg in enumerate(regs):u.reg_write(reg,0x12345000+n)
                    calls=[]
                    def stub(cpu,at,size,unused):
                        if at!=0x31000040:return
                        esp=cpu.reg_read(UC_X86_REG_ESP);ret,arg=struct.unpack('<II',cpu.mem_read(esp,8));assert arg==cs
                        calls.append(arg);cpu.reg_write(UC_X86_REG_EAX,0xc0000017);cpu.reg_write(UC_X86_REG_EFLAGS,flags)
                        cpu.reg_write(UC_X86_REG_ESP,esp+8);cpu.reg_write(UC_X86_REG_EIP,ret)
                    hook=u.hook_add(UC_HOOK_CODE,stub);u.emu_start(base+m['labels'][api],0x31000000,count=300);u.hook_del(hook)
                    assert calls==[cs] and u.reg_read(UC_X86_REG_ESP)==sp+8
                    assert u.reg_read(UC_X86_REG_EAX)==0xc0000017 and u.reg_read(UC_X86_REG_EFLAGS)==flags
                    assert all(u.reg_read(reg)==0x12345000+n for n,reg in enumerate(regs))
                    counter=struct.unpack('<I',u.mem_read(base+m['data_rva'],4))[0];assert counter==(2 if selected else 0)
                    if selected:
                        for index in range(2):
                            row=struct.unpack('<10I',u.mem_read(base+m['data_rva']+0x40+index*64,40))
                            assert row[:4]==(index+1,(1 if api=='EnterCriticalSection' else 3)+index,1972,cs)
                            assert row[7]==0x31000000 and row[9]==flags
                    cases.append({'base':hex(base),'api':api,'selected_lock':selected,'flags':hex(flags),'pass':True})
    record('nsi-lock-trace-tests.json',{'generated_utc':now(),'status':'pass','cases':cases,'guest_execution_validated':False})
    print(json.dumps({'status':'pass','cases':len(cases)}))

if __name__=='__main__':main()
