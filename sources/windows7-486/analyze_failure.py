"""Inspect retained guest RAM offline; no host or guest mutation."""
from stage2lib import *
from capstone import Cs,CS_ARCH_X86,CS_MODE_32

def main():
    state=json.loads((R2/'runtime-state.json').read_text());failure=state['phase0_exception']
    retained=state['failure_guest_ram'];path=Path(retained['path']);assert sha(path.read_bytes())==retained['sha256']
    data=path.read_bytes();meta=json.loads((R2/'components.json').read_text())['components']
    def read(va,size):
        offset=va-0x80000000;assert 0<=offset<=len(data)-size
        return data[offset:offset+size]
    def describe(address):
        for name,image in state['images'].items():
            base=0x80000000+int(image['physical'],16)
            if base<=address<base+image['size_of_image']:
                rva=address-base
                near=sorted((rva-v['rva'],n) for n,v in symbols(name).items() if v['rva']<=rva)[:2]
                labels=sorted((rva-v,n) for n,v in meta[name].get('labels',{}).items() if v<=rva)[:2]
                return {'module':name,'rva':hex(rva),'symbols':near,'labels':labels}
        return {'module':'unresolved'}
    frames=[];decoder=Cs(CS_ARCH_X86,CS_MODE_32)
    for frame in failure['frame_chain']:
        address=int(frame['return'],16)
        row={**frame,**describe(address)}
        if 0x80000020<=address<0x90000000-16:
            row['return_bytes']=read(address-24,40).hex()
            row['disassembly']=[(hex(i.address),i.mnemonic+' '+i.op_str) for i in decoder.disasm(read(address-24,40),address-24)]
        frames.append(row)
    result={'phase0_exception':failure,'described_frames':frames}
    record('failure-analysis.json',result)
    print(json.dumps(result),flush=True)

if __name__=='__main__':main()
