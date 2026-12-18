"""Locate the native CPUID gate in the pinned 86Box interpreter, read-only.

Fingerprint: CLOCK_CYCLES(9) updates the already validated cpu_state._cycles,
and the rejection path restores pc from oldpc, as in v6.0 opCPUID.
"""
from common import *
import re,pefile,bisect
from capstone import Cs,CS_ARCH_X86,CS_MODE_64

def main():
    exe=WORKSPACE/'vista-overdrive-acpi/emulator-86box60-idefix/86Box.exe'
    assert sha(exe.read_bytes())=='c0c07afc0a175bf6b192113b46d22e978c65362ececd9d3563ee83fe1d173af8'
    pe=pefile.PE(str(exe),fast_load=True);text=next(s for s in pe.sections if s.Name.rstrip(b'\0')==b'.text')
    raw=text.get_data();start=text.VirtualAddress;directory=pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
    functions=list(struct.iter_unpack('<III',pe.get_data(directory.VirtualAddress,directory.Size)))
    candidates=[];cs=Cs(CS_ARCH_X86,CS_MODE_64);cs.detail=True
    starts=[f[0] for f in functions];seen=set()
    for match in re.finditer(rb'\x83',raw):
        offset=match.start()
        if offset+9>len(raw) or 9 not in raw[offset+2:offset+9]:continue
        ins=next(cs.disasm(raw[offset:offset+15],start+offset,count=1),None)
        if ins is None or ins.mnemonic!='sub' or len(ins.operands)!=2 or ins.operands[0].type!=3 or ins.operands[1].type!=2 or ins.operands[1].imm!=9:continue
        index=bisect.bisect_right(starts,ins.address)-1
        if index<0:continue
        fn=functions[index]
        if not fn[0]<=ins.address<fn[1] or fn[0] in seen:continue
        seen.add(fn[0])
        instructions=list(cs.disasm(pe.get_data(fn[0],fn[1]-fn[0]),fn[0]));refs=[]
        for ins in instructions:
            for op in ins.operands:
                if op.type==3 and ins.reg_name(op.mem.base)=='rip':
                    target=ins.address+ins.size+op.mem.disp
                    row={'instruction':hex(ins.address),'mnemonic':ins.mnemonic,'operands':ins.op_str,'target_rva':hex(target)}
                    if 0<=target<pe.OPTIONAL_HEADER.SizeOfImage:
                        value=pe.get_data(target,8)
                        if len(value)==8:row['static_qword']=hex(struct.unpack('<Q',value)[0])
                    refs.append(row)
        targets={int(r['target_rva'],16) for r in refs}
        got=any(int(r.get('static_qword','0'),16)==pe.OPTIONAL_HEADER.ImageBase+0x45070c0 for r in refs)
        if not got and not {0x45070c0+68,0x45070c0+72}.issubset(targets):continue
        rows=[f'{i.address:08x} {i.mnemonic} {i.op_str}' for i in instructions]
        # opCPUID's rejection path copies oldpc (+0x48) to pc (+0x44),
        # while its leading global test uses the CPUID capability integer.
        if not any('mov edx, dword ptr [rax + 0x48]' in r for r in rows):continue
        if not any('mov dword ptr [rax + 0x44], edx' in r for r in rows):continue
        if not refs or 'static_qword' not in refs[0]:continue
        flag=int(refs[0]['static_qword'],16)-pe.OPTIONAL_HEADER.ImageBase
        if flag==0x45070c0 or not 0<flag<pe.OPTIONAL_HEADER.SizeOfImage:continue
        candidates.append({'function_rva':hex(fn[0]),'end_rva':hex(fn[1]),'cpuid_flag_rva':hex(flag),
                           'rip_references':refs,'instructions':rows})
    flags={c['cpuid_flag_rva'] for c in candidates};assert len(flags)==1 and len(candidates)>=1
    result={'utc':now(),'executable_sha256':sha(exe.read_bytes()),'cpu_state_rva':'0x45070c0',
            'cycles_offset':92,'candidates':candidates,'source':'https://github.com/86Box/86Box/blob/v6.0/src/cpu/x86_ops_misc.h#L1048-L1058',
            'read_only':True}
    (ROOT/'r4/86box-cpuid-gate-location.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'cpuid_flag_rva':next(iter(flags)),'matching_gate_functions':[c['function_rva'] for c in candidates],'read_only':True}))

if __name__=='__main__':main()
