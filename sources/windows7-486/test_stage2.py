"""Execute the completed component paths on a 486 model; hardware/MM modeled."""
from stage2lib import *
import itertools
import pefile
from unicorn import Uc,UcError,UC_ARCH_X86,UC_MODE_32,UC_HOOK_CODE,UC_HOOK_INSN
from unicorn.x86_const import *

def image_machine(raw,base):
    p=pefile.PE(data=raw);p.relocate_image(base);image=p.get_memory_mapped_image()
    u=Uc(UC_ARCH_X86,UC_MODE_32);u.ctl_set_cpu_model(UC_CPU_X86_486)
    u.mem_map(base,(len(image)+4095)&~4095);u.mem_write(base,image)
    u.mem_map(0x30000000,0x10000);u.mem_map(0x31000000,4096)
    return u

def timers():
    from timer_models import BiasPit
    rows=json.loads((R2/'clock-components.json').read_text())['components'];cases=[]
    for name in ['halacpi.dll','winload.exe','bootmgr-app.exe']:
        meta=rows[name];raw=Path(meta['path']).read_bytes()
        # BOOTMGR may already contain the subsequent CPU/signature overlay.
        for base,owned,mode,pattern in itertools.product([0x400000,0x82001000],[False,True],[2,3],[(0,),(1,-1,0)]):
            if owned and mode==3:continue
            u=image_machine(raw,base);state=base+meta['state_rva'];labels=meta['labels']
            if owned:u.mem_write(state+56,struct.pack('<I',1))
            pit=BiasPit(owned,mode,pattern=pattern);pit.step=731
            u.hook_add(UC_HOOK_INSN,pit.input,None,1,0,UC_X86_INS_IN)
            u.hook_add(UC_HOOK_INSN,pit.output,None,1,0,UC_X86_INS_OUT)
            def call(label,args=(),flags=0x246):
                u.mem_write(0x30008000,struct.pack('<'+'I'*(1+len(args)),0x31000000,*args))
                u.reg_write(UC_X86_REG_ESP,0x30008000);u.reg_write(UC_X86_REG_EFLAGS,flags)
                u.emu_start(base+labels[label],0x31000000,count=5000000)
                assert u.reg_read(UC_X86_REG_EIP)==0x31000000
                assert u.reg_read(UC_X86_REG_ESP)==0x30008004+4*len(args)
                if label!='qpc':assert u.reg_read(UC_X86_REG_EFLAGS)==flags
                return u.reg_read(UC_X86_REG_EAX)|(u.reg_read(UC_X86_REG_EDX)<<32)
            assert call('clock_update')==0;epoch=pit.ticks
            for gap in [0,1,17,65521,1193182,17*1193182+23]:
                pit.step=gap;value=call('qpc',(0x30000100,))
                assert value==pit.ticks-epoch
                assert struct.unpack('<Q',u.mem_read(0x30000100,8))[0]==1193182
                cycles=call('virtual_cycles');assert cycles==((pit.ticks-epoch)*100000000//1193182)&((1<<64)-1)
                if name=='halacpi.dll':
                    pm=call('pm_counter',(0,))&0xffffffff
                    assert pm==((pit.ticks-epoch)*3579545//1193182)&0xffffff
            pit.step=731;call('stall',(500,))
            cases.append({'component':name,'sha256':sha(raw),'base':hex(base),'owned':owned,'mode':mode,'phase_pattern':pattern,'passed':True})
    record('timer-tests.json',{'status':'pass','cases':cases,'pit_hardware_model':True,'native_pe_code_executed':True})
    print(json.dumps({'timer_pe_configurations':len(cases),'status':'pass'}),flush=True)

def signatures():
    rows=json.loads((R2/'components.json').read_text())['components'];cases=[]
    for name in ['winload.exe','bootmgr-app.exe']:
        meta=rows[name];raw=Path(meta['path']).read_bytes();info=meta['signature_filter']
        start=info['function_rva'];join=start+0x3f
        for base,status,flags in itertools.product([0x400000,0x86000000],
            [0,1,0xc0000428,0xc0000221,0xc000000d,0xc0000017],[0,0x10,0x20,0xffffffff]):
            u=image_machine(raw,base);u.reg_write(UC_X86_REG_EBP,0x30009000)
            u.mem_write(0x3000900c,struct.pack('<I',flags))
            u.reg_write(UC_X86_REG_EBX,status);u.reg_write(UC_X86_REG_ESP,0x30008000)
            u.emu_start(base+start+0x12,base+join,count=20)
            assert u.reg_read(UC_X86_REG_EIP)==base+join
            assert u.reg_read(UC_X86_REG_EBX)==(0 if status==0xc0000428 else status)
            assert u.reg_read(UC_X86_REG_ESP)==0x30008000
            cases.append({'component':name,'base':hex(base),'status':hex(status),'flags':hex(flags),'passed':True})
    record('signature-tests.json',{'status':'pass','cases':cases,'scope':'INVALID_IMAGE_HASH only; actual filter branch executed'})
    print(json.dumps({'signature_filter_cases':len(cases),'status':'pass'}),flush=True)

def traps():
    import test_bridge as t
    import bridge,global_ud
    meta=json.loads((R2/'global-ud.json').read_text());rows=json.loads((R2/'components.json').read_text())['components']
    t.SOURCE=Path(rows['ntoskrnl.exe']['path']).read_bytes();t.CANDIDATE=rows['ntoskrnl.exe']['path']
    t.CODE,generated=global_ud.build(meta['code_rva'],meta['cycle_helper_rva'])
    assert sha(t.CODE)==meta['bridge_sha256']
    t.RECORD=meta;bridge.CODE_RVA=meta['code_rva'];t.kernel_image.cache_clear()
    original_model=t.MemoryModel
    class Model(original_model):
        def trace(self,u,address,size,unused):
            if address==self.base+meta['symbols']['MmIsAddressValid']:
                try:u.mem_read(self.arg(0),1);ok=1
                except UcError:ok=0
                self.ret(1,ok);return
            if address==self.base+meta['cycle_helper_rva']:
                self.ret(0,0x12345678);u.reg_write(UC_X86_REG_EDX,0x89abcdef);return
            if self.names.get(address)=='ProbeForRead':
                assert self.arg(1) in [2,3,4,5] and self.arg(2)==1
                assert u.reg_read(UC_X86_REG_EFLAGS)&0x200
                self.calls.append('ProbeForRead')
                if self.scenario=='instruction_probe_exception':self.exception()
                else:self.ret(3)
                return
            super().trace(u,address,size,unused)
    t.MemoryModel=Model;t.SITE_CACHE=__import__('sites').sites()
    direct=[];native=[];cpus=[]
    for base,operand,scenario,match in itertools.product([0x400000,0x804d7000],['esi','edi','ebp'],
        ['normal','cow','changed_before_mapping','allocation_failure','instruction_probe_exception',
         'lock_exception','readonly_exception','mapping_failure','mapping_exception','io_space','missing_locked_flag',
         'high_irql','smp','zero_cpus','if_clear','v86','kernel_cs','bad_ss','bad_ds','misaligned','unknown_opcode'],[False,True]):
        direct.append(t.direct_case(base,operand,scenario,match))
    for base,site,match in itertools.product([0x400000,0x804d7000],t.SITE_CACHE,[False,True]):
        native.append(t.native_case(base,site,match))
    for base,kernel,opcode,leaf in itertools.product([0x400000,0x804d7000],[False,True],['0fa2','0f31'],[0,1,2]):
        u=t.machine(base);u.mem_write(t.USER,bytes.fromhex(opcode))
        frame=bytearray(0x8c);fields={'SegCs':8 if kernel else 0x1b,'HardwareSegSs':0x23,'SegDs':0x23,
            'EFlags':0x246,'Eip':t.USER,'Eax':leaf,'Edx':0x11223344,'Ecx':0x55667788,'Ebx':0xaabbccdd}
        for n,v in fields.items():struct.pack_into('<I',frame,meta['trap_offsets'][n],v)
        u.mem_write(t.FRAME,bytes(frame));u.mem_write(t.STACK+0xe000,struct.pack('<II',t.STOP,t.FRAME))
        u.reg_write(UC_X86_REG_ESP,t.STACK+0xe000);u.reg_write(UC_X86_REG_EFLAGS,2)
        model=Model(u,base);u.hook_add(UC_HOOK_CODE,model.trace)
        u.emu_start(base+meta['labels']['worker'],t.STOP,count=20000)
        assert u.reg_read(UC_X86_REG_EAX)==1
        after=bytes(u.mem_read(t.FRAME,0x8c));assert struct.unpack_from('<I',after,0x68)[0]==t.USER+2
        if opcode=='0fa2':
            expected=1 if leaf==0 else 0x400 if leaf==1 else 0
            assert struct.unpack_from('<I',after,0x44)[0]==expected
        else:assert struct.unpack_from('<I',after,0x44)[0]==0x12345678 and struct.unpack_from('<I',after,0x3c)[0]==0x89abcdef
        assert struct.unpack_from('<I',after,0x70)[0]==0x246
        cpus.append({'base':hex(base),'kernel':kernel,'opcode':opcode,'leaf':leaf,'passed':True})
    record('trap-tests.json',{'status':'pass','direct_cases':len(direct),'native_user_iretd_cases':len(native),
        'cpuid_rdtsc_cases':len(cpus),'native':native,'cpu_cases':cpus,'mm_and_hardware_transitions_modeled':True,
        'kernel_sha256':sha(t.SOURCE)})
    print(json.dumps({'global_ud_direct':len(direct),'native_user_iretd':len(native),'cpu_cases':len(cpus),'status':'pass'}),flush=True)

def direct():
    rows=json.loads((R2/'components.json').read_text())['components'];meta=rows['ntoskrnl.exe']
    raw=Path(meta['path']).read_bytes();ud=meta['global_ud'];public=symbols('ntoskrnl.exe');cases=[]
    regs=[UC_X86_REG_EAX,UC_X86_REG_EBX,UC_X86_REG_ECX,UC_X86_REG_EDX,UC_X86_REG_ESI,UC_X86_REG_EDI,UC_X86_REG_EBP]
    for base,pointer,match,flags in itertools.product([0x400000,0x804d7000],
            [0x90000128,0x9000012c,0x90000ff4,0x90000ff8],[False,True],[2,0x46,0x202,0x246]):
        u=image_machine(raw,base);u.mem_map(0x90000000,0x2000);u.mem_map(0xc0000000,0x400000)
        u.mem_write(0xc0300000+((pointer>>20)&0xffc),struct.pack('<I',3))
        u.mem_write(0xc0000000+((pointer>>10)&0x3ffffc),struct.pack('<I',3))
        u.mem_write(base+public['KeNumberProcessors']['rva'],b'\1')
        u.mem_write(base+ud['cached_mode_rva'],b'\2')
        before=[0x33334444^int(not match),0xccccdddd,0xaaaabbbb,0x11112222,0x12345678,pointer,0x87654321]
        for r,v in zip(regs,before):u.reg_write(r,v)
        u.mem_write(pointer,struct.pack('<Q',0x1111222233334444))
        u.mem_write(0x30008000,struct.pack('<I',0x31000000));u.reg_write(UC_X86_REG_ESP,0x30008000);u.reg_write(UC_X86_REG_EFLAGS,flags)
        u.emu_start(base+ud['direct_dispatch_rva'],0x31000000,count=1000)
        expected=before.copy();expected[0]=0x33334444;expected[3]=0x11112222
        assert [u.reg_read(r) for r in regs]==expected
        assert u.reg_read(UC_X86_REG_EFLAGS)==(flags&~0x40)|(0x40 if match else 0)
        assert u.reg_read(UC_X86_REG_ESP)==0x30008004
        assert struct.unpack('<Q',u.mem_read(pointer,8))[0]==(0xaaaabbbbccccdddd if match else 0x1111222233334444)
        cases.append({'base':hex(base),'pointer':hex(pointer),'match':match,'flags':hex(flags),'passed':True})
    record('direct-cx8-tests.json',{'status':'pass','cases':cases,'kernel_sha256':sha(raw),
        'pte_and_ordinary_memory_ownership_modeled':True})
    print(json.dumps({'direct_cx8_cases':len(cases),'status':'pass'}),flush=True)

if __name__=='__main__':
    for name in sys.argv[1:] or ['timers','signatures','traps']:globals()[name]()
