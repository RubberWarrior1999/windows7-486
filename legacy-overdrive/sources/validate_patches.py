"""Execute the actual patch bytes with controlled CPU state, and negative checks."""
import json
import random
import struct
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'tools/python'))
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE
from unicorn.x86_const import *
from patch_ram import transform
from patch_hal import SHIM


def timer_test(tsc):
    u = Uc(UC_ARCH_X86,UC_MODE_32)
    u.mem_map(0x100000,0x2000)
    u.mem_map(0x200000,0x2000)
    u.mem_write(0x100000,SHIM)
    u.mem_write(0x201000,struct.pack('<II',0x101000,0xdeadbeef))
    u.reg_write(UC_X86_REG_ESP,0x201000)
    u.reg_write(UC_X86_REG_EBX,0x12345678)
    def hook(cpu,address,size,user):
        if address == 0x100001:
            cpu.reg_write(UC_X86_REG_EAX,tsc&0xffffffff)
            cpu.reg_write(UC_X86_REG_EDX,tsc>>32)
            cpu.reg_write(UC_X86_REG_EIP,address+2)
    u.hook_add(UC_HOOK_CODE,hook)
    u.emu_start(0x100000,0x101000,count=100)
    assert u.reg_read(UC_X86_REG_EAX) == ((tsc*184488345)>>32)&0xffffff
    assert u.reg_read(UC_X86_REG_EBX) == 0x12345678
    assert u.reg_read(UC_X86_REG_ESP) == 0x201008


def ram_test(original,patched,eax,eflags):
    target=[]
    for code in [original,patched]:
        u=Uc(UC_ARCH_X86,UC_MODE_32)
        u.mem_map(0x100000,0x1000)
        u.mem_write(0x100000,code)
        u.reg_write(UC_X86_REG_EAX,eax)
        u.reg_write(UC_X86_REG_EFLAGS,eflags)
        u.emu_start(0x100000,0x100009,count=3 if code is original else 1)
        target.append(u.reg_read(UC_X86_REG_EIP))
    assert target[1] == 0x100009
    return target


def main():
    source=ROOT/'work/source/sources/winsetup.dll'
    before=source.read_bytes()
    after,report=transform(before)
    offset=report['offset']
    assert after == (ROOT/'work/patched/dvd/winsetup.dll').read_bytes()
    assert after == (ROOT/'work/patched/boot2/winsetup.dll').read_bytes()
    # Changing the comparison or repeating the patch must be rejected.
    negative=0
    for candidate in [after,before[:offset+3]+b'\x79'+before[offset+4:]]:
        try:
            transform(candidate)
        except ValueError:
            negative+=1
        else:
            raise AssertionError('Unexpected patch acceptance')
    for eax in [0,128,256,375,376,512,1024,0xffffffff]:
        for flags in [2,3,0x42,0x43]:
            ram_test(before[offset:offset+9],after[offset:offset+9],eax,flags)
    samples=[0,1,0xffffffff,0x100000000,83333333,0xffffffffffffffff]
    rng=random.Random(7)
    samples += [rng.getrandbits(64) for _ in range(1000)]
    for tsc in samples:
        timer_test(tsc)
    result={'ram_execution_cases':32,'ram_rejection_cases':negative,
            'timer_execution_cases':len(samples),'all_passed':True,
            'full_windows_runtime_validated':False}
    (ROOT/'patch-validation.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
