"""Compare conservative user CAS admission with an opt-in four-byte case.

This is a modeled MM experiment, not evidence that alignment caused NSI's hang.
The shipped r4 remains eight-byte admission unless a new candidate is built.
"""
from media_common import *
import os,itertools
os.environ['WIN7486_KERNEL_CANDIDATE']=''
import test_bridge as t,global_ud
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import *

class Model(t.MemoryModel):
    def trace(self,u,address,size,unused):
        if address==self.base+t.RECORD['symbols']['ProbeForRead']:
            assert self.arg(1) in [2,3,4,5] and self.arg(2)==1
            self.calls.append('ProbeForRead');self.ret(3);return
        super().trace(u,address,size,unused)

def main():
    row=json.loads((R2/'components.json').read_text())['components']['ntoskrnl.exe']
    source=Path(row['path']).read_bytes();meta=row['global_ud'];cycle=row['labels']['virtual_cycles']
    frozen,_=global_ud.build(meta['code_rva'],cycle)
    assert pefile.PE(data=source).get_data(meta['code_rva'],len(frozen))==frozen,'Default build drifted from frozen r4'
    candidate='--alignment-candidate' in sys.argv
    if candidate:
        plan=json.loads((R2/'user-cas-alignment-fix-build.json').read_text())['component']
        t.CANDIDATE=plan['path'];t.SOURCE=Path(t.CANDIDATE).read_bytes();assert sha(t.SOURCE)==plan['sha256']
        t.bridge.CODE_RVA=plan['global_ud']['code_rva']
    else:t.SOURCE=pinned('ntoskrnl.exe');t.CANDIDATE=''
    t.kernel_image.cache_clear()
    alias_original=t.ALIAS;cases=[]
    for alignment in ([4] if candidate else [8,4]):
        t.CODE,t.RECORD=global_ud.build(t.bridge.CODE_RVA,cycle,user_alignment=alignment)
        assert len(t.CODE)<=4096
        for operand,locked,offset,ac,match in itertools.product(['esi','edi','ebp'],[True,False],[0,4,0xffc,1],[False,True],[False,True]):
            base=0x804d7000;pointer=t.DATA+offset;t.ALIAS=alias_original+(offset&4095)
            u=t.machine(base)
            if offset==0xffc:
                u.mem_map((t.DATA&~4095)+4096,4096);u.mem_map((t.ALIAS&~4095)+4096,4096)
            encoding={'esi':'f00fc70e','edi':'f00fc70f','ebp':'f00fc74d00'}[operand]
            if not locked:encoding=encoding[2:]
            raw=bytes.fromhex(encoding);u.mem_write(t.USER,raw)
            flags=0x246|(0x40000 if ac else 0);frame=bytearray(0x8c)
            fields={'Eax':0x33334444^int(not match),'Edx':0x11112222,'Ecx':0xaaaabbbb,'Ebx':0xccccdddd,
                'Esi':t.DATA+0x100,'Edi':t.DATA+0x200,'Ebp':t.DATA+0x300,'Eip':t.USER,
                'SegCs':0x1b,'HardwareSegSs':0x23,'SegDs':0x23,'EFlags':flags}
            fields[{'esi':'Esi','edi':'Edi','ebp':'Ebp'}[operand]]=pointer
            for name,value in fields.items():struct.pack_into('<I',frame,t.RECORD['trap_offsets'][name],value)
            u.mem_write(t.FRAME,bytes(frame));u.mem_write(pointer,struct.pack('<Q',0x1111222233334444))
            u.mem_write(t.STACK+0xe000,struct.pack('<II',t.STOP,t.FRAME));u.reg_write(UC_X86_REG_ESP,t.STACK+0xe000);u.reg_write(UC_X86_REG_EFLAGS,2)
            model=Model(u,base,pointer=pointer);u.hook_add(UC_HOOK_CODE,model.trace)
            u.emu_start(base+t.RECORD['labels']['worker'],t.STOP,count=16000)
            expected=offset%alignment==0 and not (alignment==4 and offset%8 and ac)
            assert bool(u.reg_read(UC_X86_REG_EAX))==expected,(alignment,offset,ac)
            assert not any(model.resources.values()) and bytes(u.mem_read(t.KPCR,4))==bytes.fromhex('ffffffff')
            observed=bytes(u.mem_read(t.FRAME,0x8c))
            if not expected:assert observed==bytes(frame)
            else:
                assert struct.unpack_from('<I',observed,0x68)[0]==t.USER+len(raw)
                assert struct.unpack_from('<I',observed,0x70)[0]==((flags&~0x40)|(0x40 if match else 0))
                assert struct.unpack_from('<I',observed,0x44)[0]==0x33334444
                assert struct.unpack_from('<I',observed,0x3c)[0]==0x11112222
                assert struct.unpack('<Q',u.mem_read(pointer,8))[0]==(0xaaaabbbbccccdddd if match else 0x1111222233334444)
            cases.append({'alignment_policy':alignment,'operand':operand,'locked':locked,'encoding':encoding,'offset':hex(offset),'ac':ac,'match':match,'handled':expected,'pass':True})
    record('user-cas-alignment-candidate-tests.json' if candidate else 'user-cas-alignment-experiment.json',{'generated_utc':now(),'status':'pass','default_matches_frozen_r4':True,
        'cases':cases,'memory_manager_modeled':True,'nsi_cause_confirmed':False,'installed_in_guest':False})
    print(json.dumps({'status':'pass','cases':len(cases),'shipped_r4_unchanged':True,'nsi_cause_confirmed':False}))

if __name__=='__main__':main()
