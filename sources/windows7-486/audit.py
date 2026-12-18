"""Static ISA candidates annotated with exact public symbols, never reachability proof."""
from common import *
import bisect, collections
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

def main():
    result={'generated_utc':now(),'kind':'static_candidates_not_runtime_reachability','components':{}}
    names=list(json.loads((ROOT/'inputs.json').read_text())['components'])
    if (ROOT/'bootmgr-input.json').exists(): names.append('bootmgr-app.exe')
    for name in names:
        raw=pinned(name);pe=pefile.PE(data=raw)
        symbols=json.loads((REPORTS/('symbols-'+name+'.json')).read_text())['symbols']
        ordered=sorted((v['rva'],n,v['size']) for n,v in symbols.items() if v['tag'] in [5,10] and any(
            s.Characteristics&0x20000000 and s.VirtualAddress<=v['rva']<s.VirtualAddress+s.Misc_VirtualSize for s in pe.sections))
        starts=[a for a,_,_ in ordered]
        decoder=Cs(CS_ARCH_X86,CS_MODE_32);decoder.skipdata=True
        counts=collections.Counter();sites=[]
        for section in pe.sections:
            if not section.Characteristics&0x20000000: continue
            for ins in decoder.disasm(section.get_data()[:section.Misc_VirtualSize],section.VirtualAddress):
                m=ins.mnemonic.removeprefix('lock ')
                category='cr4' if 'cr4' in ins.op_str else m if m in ['cmpxchg8b','cpuid','rdtsc','rdmsr','wrmsr','rdpmc','sysenter','sysexit'] or m.startswith(('cmov','fcmov','fcomi')) else None
                if category is None: continue
                index=bisect.bisect_right(starts,ins.address)-1
                nearest=ordered[index] if index>=0 else (0,'unknown',0)
                counts[category]+=1
                sites.append({'rva':ins.address,'category':category,'bytes':ins.bytes.hex(),
                    'asm':ins.mnemonic+' '+ins.op_str,'section':section.Name.rstrip(b'\0').decode(),
                    'nearest_symbol':nearest[1],'symbol_rva':nearest[0],'symbol_offset':ins.address-nearest[0],
                    'inside_symbol_size':nearest[2]>0 and ins.address<nearest[0]+nearest[2]})
        result['components'][name]={'source_sha256':sha(raw),'counts':dict(counts),'sites':sites}
        print(json.dumps({'component':name,'counts':dict(counts)}),flush=True)
    report('isa-audit.json',result)

if __name__=='__main__': main()
