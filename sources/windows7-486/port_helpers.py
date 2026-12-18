"""Import reviewed generic emitters and port the trap worker with explicit guards.

No Vista address is retained in the Windows 7 bridge. Keep source hashes so
subsequent Vista work cannot silently alter this port.
"""
from common import *

def main():
    origin=WORKSPACE/'vista-486-plan-20261026/implementacion'
    records=[]
    def save(source,dest,text):
        output=ROOT/dest
        if output.exists(): assert output.read_text(encoding='utf-8')==text
        else: output.write_text(text,encoding='utf-8')
        records.append({'source':str(source),'source_sha256':sha(source.read_bytes()),
                        'destination':dest,'destination_sha256':sha(output.read_bytes())})
    for name in ['cx8_primitive.py','cx8_primitive_v2.py']:
        p=origin/name;save(p,name,p.read_text(encoding='utf-8'))
    p=origin/'pe_stage4.py';text=p.read_text(encoding='utf-8')
    old="interesting=i.mnemonic in ['rdtsc','cpuid'] or 'cr4' in i.op_str or i.address==0x124ec"
    assert text.count(old)==1
    text=text.replace(old,"interesting=i.mnemonic in ['rdtsc','cpuid','cmpxchg8b','lock cmpxchg8b'] or 'cr4' in i.op_str")
    save(p,'pe_overlay.py',text)
    p=origin/'vista_cx8_bridge.py';text=p.read_text(encoding='utf-8')
    # The assembler and worker are copied; source validation and all RVAs use Win7.
    body=text[text.index('    c=Code(CODE_RVA)'):text.index('\ndef main():')]
    assert body.count("c.emit('f7c707000000')")==2
    body=body.replace("c.emit('f7c707000000');c.branch('0f85','cleanup')\n    c.emit('81ff00000080')",
        "c.emit('f7c703000000');c.branch('0f85','cleanup')\n    c.emit('89f8 25ff0f0000 3df80f0000');c.branch('0f87','cleanup')\n    c.emit('81ff00000080')")
    header='''"""Windows 7-specific UP/non-PAE CX8 trap worker, ported from Vista.

User memory uses native SEH3 and an MDL; resident kernel memory uses guarded
non-PAE self-map checks. Real MM, NMI/SMI/DMA behavior remains unvalidated.
"""
from common import *
import cx8_primitive_v2 as primitive
import pefile

CODE_RVA=0x404000
HOOK=0x3757a
EXIT=0x36288
ORIGINAL=bytes.fromhex('8b5d60 8b7d68')

def build(rva=None):
    global CODE_RVA
    if rva is not None: CODE_RVA=rva
    raw=pinned('ntoskrnl.exe');source_hash=sha(raw);pe=pefile.PE(data=raw)
    symbols=json.loads((REPORTS/'symbols-ntoskrnl.exe.json').read_text())
    assert symbols['source_sha256']==sha(raw)
    names=['KiTrap06','KiExceptionExit','KeNumberProcessors','_except_handler3',
        'ProbeForRead','IoAllocateMdl','MmProbeAndLockPages','MmMapLockedPagesSpecifyCache',
        'MmUnmapLockedPages','MmUnlockPages','IoFreeMdl','MmUserProbeAddress','RtlUnwind']
    syms={n:symbols['symbols'][n]['rva'] for n in names}
    assert syms['KiTrap06']==0x370ac and syms['KiExceptionExit']==EXIT
    expected={'Eax':0x44,'Edx':0x3c,'Ecx':0x40,'Ebx':0x5c,'Edi':0x54,'Esi':0x58,
        'Ebp':0x60,'Eip':0x68,'SegCs':0x6c,'EFlags':0x70,'HardwareSegSs':0x78,'SegDs':0x38}
    assert all(symbols['types']['_KTRAP_FRAME']['members'][n]['offset']==o for n,o in expected.items())
    assert symbols['types']['_KTRAP_FRAME']['bytes']==0x8c
    assert symbols['types']['_MDL']['bytes']==28
    assert symbols['types']['_MDL']['members']['MdlFlags']['offset']==6
    assert symbols['types']['_MDL']['members']['ByteOffset']['offset']==24
    assert symbols['types']['_KPCR']['members']['Irql']['offset']==0x24
    assert pe.get_data(HOOK,6)==ORIGINAL
    audit=json.loads((REPORTS/'isa-audit.json').read_text())['components']['ntoskrnl.exe']
    assert audit['source_sha256']==sha(raw)
    kernel_sites={s['rva']:bytes.fromhex(s['bytes']) for s in audit['sites'] if s['category']=='cmpxchg8b'}
    forms={bytes.fromhex('f00fc70e'):'esi',bytes.fromhex('f00fc70f'):'edi',bytes.fromhex('f00fc74d00'):'ebp'}
    assert len(kernel_sites)==66 and all(v in forms for v in kernel_sites.values())
    assert all(pe.get_data(s,len(v))==v for s,v in kernel_sites.items())
'''
    # Source size is fixed separately in inputs.json. The old label is metadata only.
    body=body.replace("vs.KERNEL_SHA","source_hash")
    save(p,'bridge.py',header+body)
    report('helper-provenance.json',{'created_utc':now(),'files':records,
        'offsets_from_vista_reused':False,'generic_emitter_and_worker_algorithms_reused':True})
    print(json.dumps({'status':'helpers_and_win7_bridge_prepared','files':len(records)}))

if __name__=='__main__': main()
