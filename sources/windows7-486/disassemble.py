"""Inspect pinned code around an exact public symbol or hexadecimal RVA."""
from common import *
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

def main():
    name,target=sys.argv[1:3];size=int(sys.argv[3],0) if len(sys.argv)>3 else 256
    syms=json.loads((REPORTS/('symbols-'+name+'.json')).read_text())['symbols']
    rva=syms[target]['rva'] if target in syms else int(target,0)
    pe=pefile.PE(data=pinned(name));cs=Cs(CS_ARCH_X86,CS_MODE_32)
    for i in cs.disasm(pe.get_data(rva,size),rva):
        print(f'{i.address:08x} {i.bytes.hex():24} {i.mnemonic} {i.op_str}')

if __name__=='__main__': main()
