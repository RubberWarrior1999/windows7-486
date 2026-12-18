"""Identify the separate Setup and OOBE completion branches in Windeploy.

Execute the original bytes only. This does not test Setup's internal retry
guard or prove that changing its registry state repairs interrupted Setup.
"""
from media_common import *
from test_stage2 import image_machine
from unicorn.x86_const import *

def main():
    assert REVISION=='r4'
    path=R2/'installed-readback/p1-27-windeploy.exe';raw=path.read_bytes()
    assert sha(raw)=='3b5e1ca5f885747fe80c7cf22c48b1cb1028f9aa52fec4a8b1486c5e4fe24d13'
    p=pefile.PE(data=raw);base=p.OPTIONAL_HEADER.ImageBase;cases=[]
    for child,start,offset,fallthrough,skip in [
        ('setup.exe',0xa6e3,0x428,0xa6f0,0xa807),
        ('oobeldr.exe',0xa87b,0x440,0xa887,0xab12)]:
        for value in range(4):
            u=image_machine(raw,base);frame=0x30008000
            u.reg_write(UC_X86_REG_EBP,frame)
            u.reg_write(UC_X86_REG_ESP,frame-0x800)
            u.reg_write(UC_X86_REG_EBX,0)
            u.mem_write(frame-offset,struct.pack('<I',value))
            # Run just the compare and conditional branch, not its log/API calls.
            u.emu_start(base+start,base+0xf000,count=2)
            actual=u.reg_read(UC_X86_REG_EIP)-base
            expected=skip if (value==3 if child=='setup.exe' else value!=0) else fallthrough
            assert actual==expected,(child,value,hex(actual),hex(expected))
            cases.append({'child':child,'child_completion':value,'native_branch_rva':hex(actual),
                'action':'skip_child_launch' if actual==skip else 'continue_toward_child_launch'})
    record('setup-child-retry-tests.json',{'generated_utc':now(),'source_sha256':sha(raw),'status':'pass',
        'native_machine_code_executed':True,'cases':cases,
        'correction':'Earlier evidence mislabelled the oobeldr.exe branch as setup.exe. These are separate guards.',
        'interpretation':'Windeploy launches Setup for values 0/1/2 and skips it for 3. OOBE has a different zero/nonzero guard.',
        'setup_internal_interrupted_run_guard_tested':False,'registry_retry_outcome_proven':False})
    print(json.dumps({'status':'pass','cases':len(cases),'setup_internal_retry_guard_tested':False}))

if __name__=='__main__':main()
