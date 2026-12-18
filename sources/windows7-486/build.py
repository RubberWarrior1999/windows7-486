"""Build a CX8 kernel candidate. This stage alone is not bootable on a 486."""
from common import *
from pe_overlay import Overlay
import bridge
import pefile

def main():
    raw=pinned('ntoskrnl.exe');overlay=Overlay(raw)
    code,record=bridge.build(overlay.rva)
    overlay.edit(bridge.HOOK,bridge.ORIGINAL,bytes.fromhex(record['hook_detour']),'win7_cx8_trap_worker')
    result=overlay.finish(code,name=b'.w7486',writable=False)
    CANDIDATES.mkdir(exist_ok=True);dest=CANDIDATES/'nt486krn.cx8.experimental.exe'
    dest.write_bytes(result)
    assert dest.read_bytes()==result and pinned('ntoskrnl.exe')==raw
    p=pefile.PE(data=result)
    # The copied ISR template stays byte-identical: no relative detours in it.
    symbols=json.loads((REPORTS/'symbols-ntoskrnl.exe.json').read_text())['symbols']
    copied={n:v for n,v in symbols.items() if 'InterruptTemplate' in n}
    for n,v in copied.items(): assert p.get_data(v['rva'],64)==overlay.pe.get_data(v['rva'],64)
    report('cx8-candidate.json',{'created_utc':now(),'status':'experimental_candidate',
        'path':str(dest),'sha256':sha(result),'bytes':len(result),
        'source_sha256':sha(raw),'bridge':record,'code_bytes':len(code),
        'pe_checksum_valid':p.OPTIONAL_HEADER.CheckSum==p.generate_checksum(),
        'original_sources_modified':False,'bootable_release':False,
        'cpu_clock_loader_port_complete':False,'runtime_boot_validated':False,
        'clean_install_validated':False,'signature':'unsigned; original Authenticode invalidated'})
    print(json.dumps({'status':'cx8_kernel_candidate_built','bytes':len(result),'sha256':sha(result)}))

if __name__=='__main__': main()
