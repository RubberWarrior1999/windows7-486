"""Verify installed-site semantics using original drivers and the app's embedded deltas.

Run with Python 3.12+, pefile and Unicorn. The argument is a directory
containing vista/netio.sys, vista/rmcast.sys and windows7/netio.sys.
"""
import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP))
from legacy_iso import delta

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

import struct
import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.x86_const import *

REGS=(UC_X86_REG_EAX,UC_X86_REG_EBX,UC_X86_REG_ECX,UC_X86_REG_EDX,
      UC_X86_REG_ESI,UC_X86_REG_EDI,UC_X86_REG_EBP,UC_X86_REG_ESP,UC_X86_REG_EFLAGS)
PACK=lambda n:struct.pack('<I',n)
OLD=0x1122334455667788
NEW=0x99aabbccddeeff00
from functools import lru_cache

@lru_cache(maxsize=14)
def image(path,base,expected):
    raw=Path(path).read_bytes()
    assert digest(raw)==expected
    pe=pefile.PE(data=raw)
    pe.relocate_image(base)
    return pe.get_memory_mapped_image()

def execute(row,change,base,patched,cpu=(False,0,0,0),offset=4,
            equal=True,flags=0x297,pde=3,pte=3,np=1,user=False):
    key,sha=('path','sha256') if patched else ('source','source_sha256')
    mapped=image(row[key],base,row[sha])
    u=Uc(UC_ARCH_X86,UC_MODE_32)
    u.ctl_set_cpu_model(UC_CPU_X86_PENTIUM)
    u.mem_map(base,(len(mapped)+4095)&~4095);u.mem_write(base,mapped)
    addr=(0x60001000 if user else 0x90001000)+offset
    for start,size in ((0x70000000,0x10000),(addr&~4095,0x2000),(0x91000000,4096),(0xc0000000,0x400000)):
        u.mem_map(start,size)
    if patched:
        u.mem_write(base+row['state_iat_rva'],PACK(0x91000000))
    u.mem_write(0x91000000,bytes([np]))
    u.mem_write(0xc0300000+((addr>>20)&0xffc),PACK(pde))
    u.mem_write(0xc0000000+((addr>>10)&0x3ffffc),PACK(pte))
    u.mem_write(addr,struct.pack('<Q',OLD))
    ptr=UC_X86_REG_EBP if change['source_bytes']=='f00fc74d00' else UC_X86_REG_EDI
    initial=[(OLD&0xffffffff)^(0 if equal else 1),NEW&0xffffffff,NEW>>32,OLD>>32,
             0x76543210,0x90001234,0x70007000,0x70008000,flags]
    initial[REGS.index(ptr)]=addr
    for reg,v in zip(REGS,initial): u.reg_write(reg,v)
    site=base+int(change['site'],16)
    stop=site+change['length']
    traced={'branches':[],'writes':[],'queries':[],'done':False,'popfd':False}
    def trace(u,pc,n,_):
        if traced['popfd'] and not cpu[0]:
            u.reg_write(UC_X86_REG_EFLAGS,u.reg_read(UC_X86_REG_EFLAGS)&~0x200000)
        op=bytes(u.mem_read(pc,n))
        traced['popfd']=op==b'\x9d'
        if pc==stop or (pc!=site and not site<=pc<stop and
                (not patched or pc<base+row['section_rva'])):
            traced['done']=True;u.emu_stop();return
        if op==b'\x0f\xa2':
            assert cpu[0]
            leaf=u.reg_read(UC_X86_REG_EAX)
            assert leaf in (0,1)
            traced['queries'].append(leaf)
            for reg,v in zip(REGS,(cpu[1],0,0,0) if leaf==0 else (cpu[2],0,0,cpu[3])):
                u.reg_write(reg,v)
            u.reg_write(UC_X86_REG_EIP,pc+n)
        if patched:
            for label in ('native_opcode','fallback_opcode','atomic'):
                if pc==base+row['labels'][label]:
                    traced['branches'].append(label)
                    if label=='fallback_opcode':
                        assert u.reg_read(UC_X86_REG_EDI)==addr
                        assert [u.reg_read(r) for r in REGS[:4]]==initial[:4]
                        assert u.reg_read(UC_X86_REG_EFLAGS)==flags
                        traced['done']=True;u.emu_stop()
    def writes(u,kind,a,n,v,_):
        if a<addr+8 and a+n>addr:
            traced['writes'].append((a-addr,n,v,bool(u.reg_read(UC_X86_REG_EFLAGS)&512)))
    u.hook_add(UC_HOOK_CODE,trace);u.hook_add(UC_HOOK_MEM_WRITE,writes)
    u.emu_start(site,0,count=1000)
    assert traced['done'],(row['name'],change,hex(u.reg_read(UC_X86_REG_EIP)))
    return (tuple(u.reg_read(r) for r in REGS),u.reg_read(UC_X86_REG_EIP),bytes(u.mem_read(addr,8))),traced

def check_sites(rows):
    report=[]
    for row in rows:
        cases=0
        for change in row['changes']:
            for base in (0x82000000,0xa4000000):
                for equal in (True,False):
                    for flags in (0x297,0x46):
                        ref,_=execute(row,change,base,False,equal=equal,flags=flags)
                        for cpu,expected in (
                            ((False,0,0,0),'atomic'),((True,0,0,0),'atomic'),
                            ((True,1,0x480,256),'atomic'),((True,1,0x530,256),'native_opcode'),
                            ((True,1,0x510,256),'native_opcode'),((True,1,0x650,0),'atomic')):
                            got,t=execute(row,change,base,True,cpu,equal=equal,flags=flags)
                            assert got==ref and t['branches']==[expected],(row['name'],change,got,ref)
                            if expected=='atomic':
                                assert [(a,n,irq) for a,n,_,irq in t['writes']]==[(0,4,False),(4,4,False)]
                                written=b''.join(PACK(v) for _,_,v,_ in t['writes'])
                                assert written==struct.pack('<Q',NEW if equal else OLD)
                            cases+=1
            for args in ({'np':2},{'offset':1},{'offset':4092},{'user':True},
                         *({'pde':v} for v in (0,1,0x83,0xb,0x13)),
                         *({'pte':v} for v in (0,1,7,0xb,0x13,0x83))):
                _,t=execute(row,change,0x82000000,True,**args)
                assert t['branches']==['fallback_opcode'] and not t['writes']
                cases+=1
        report.append(dict(system=row['system'],driver=row['name'],sha256=row['sha256'],
                           hook_rvas=[x['site'] for x in row['changes']],cases=cases))
        print(row['system'],row['name'],cases,flush=True)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('originals', type=Path)
    args = parser.parse_args()
    manifest = Path(__file__).with_name('network-cx8-sites.json')
    rows = json.loads(manifest.read_bytes())
    with tempfile.TemporaryDirectory() as result:
        for system in ('vista', 'windows7'):
            profile = json.loads((APP / 'profiles' / (system + '.json')).read_bytes())
            package = profile['packages']['network_cx8']
            path = APP / package['path']
            if digest(path.read_bytes()) != package['sha256']:
                raise ValueError('Patch package hash mismatch')
            outputs = Path(result) / system
            delta.apply(path, args.originals / system, outputs)
            for row in rows:
                if row['system'] == system:
                    row['source'] = str(args.originals / system / row['name'])
                    row['path'] = str(outputs / row['name'])
        check_sites(rows)

if __name__ == '__main__':
    main()
