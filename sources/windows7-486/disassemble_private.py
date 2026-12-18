"""Read-only disassembly of an exact local research image and matching PDB."""
from common import *
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

def main():
    name,target=sys.argv[1:3]
    size=int(sys.argv[3],0) if len(sys.argv)>3 else 512
    path=ROOT/'r4/user-logon-diagnostics/original'/name
    raw=path.read_bytes(); report=json.loads((REPORTS/('symbols-'+name+'.json')).read_text())
    assert report['pdb_identity_verified'] and report['source_sha256']==sha(raw)
    syms=report['symbols']; rva=syms[target]['rva'] if target in syms else int(target,0)
    pe=pefile.PE(data=raw); base=pe.OPTIONAL_HEADER.ImageBase
    labels={s['rva']:n for n,s in syms.items()}
    imports={i.address-base:d.dll.decode()+'!'+(i.name.decode() if i.name else '#'+str(i.ordinal))
             for d in getattr(pe,'DIRECTORY_ENTRY_IMPORT',[]) for i in d.imports}
    cs=Cs(CS_ARCH_X86,CS_MODE_32);cs.detail=True
    for i in cs.disasm(pe.get_data(rva,size),rva):
        annotation=[]
        if i.address in labels:annotation.append(labels[i.address])
        for op in i.operands:
            if op.type==2 and op.imm in labels:annotation.append(labels[op.imm])
            if op.type==3 and op.mem.disp-base in imports:annotation.append(imports[op.mem.disp-base])
        print(f'{i.address:08x} {i.mnemonic} {i.op_str} '+', '.join(annotation))

if __name__=='__main__':main()
