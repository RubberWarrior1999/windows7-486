"""486-specialized CPUID/CR4 overlays for the pinned Windows 7 components.

No RDTSC replacement here: clock consumers require a separate unit/frequency
audit. Nonzero CR4 writes deliberately fail instead of enabling nonexistent
paging/SIMD features. These are development components, not an install release.
"""
from common import *
from pe_overlay import Overlay
import pefile

def cpuid(c,ins):
    suffix=str(len(c.data))
    # Same flags/register preservation as the Vista emitter. ID toggling is
    # checked before CPUID; fallback has no fabricated extended features.
    c.emit('9c56575589c59c5e89f781f700002000579d9c5f31f7569df7c700002000')
    c.branch('0f84','no_cpuid_'+suffix)
    c.emit('0fa285ed');c.branch('0f85','leaf1_'+suffix)
    c.emit('83f801');c.branch('0f86','done_'+suffix)
    c.emit('b801000000');c.branch('e9','done_'+suffix)
    c.label('leaf1_'+suffix);c.emit('83fd01');c.branch('0f85','no_cpuid_'+suffix)
    c.emit('31db31c983e201');c.branch('e9','done_'+suffix)
    c.label('no_cpuid_'+suffix);c.emit('31c031db31c931d2')
    c.label('done_'+suffix);c.emit('5d5f5e9d')

def cr4_write(c,ins):
    reg=ins.bytes[-1]&7
    label='cr4_zero_'+str(len(c.data))
    c.emit('9c85');c.data.append(0xc0|(reg<<3)|reg)
    c.branch('0f84',label);c.emit('0f0b');c.label(label);c.emit('9d')

def save_state(o,c):
    return (len(c.data),dict(c.labels),list(c.fixups),list(o.relocations),set(o.removed_relocations),list(o.edits))

def restore(o,c,state):
    length,c.labels,c.fixups,o.relocations,o.removed_relocations,o.edits=state
    del c.data[length:]

def build(name):
    raw=(CANDIDATES/'nt486krn.cx8.experimental.exe').read_bytes() if name=='ntoskrnl.exe' else pinned(name)
    original=pinned(name);o=Overlay(raw);c=Code(o.rva)
    public=json.loads((REPORTS/('symbols-'+name+'.json')).read_text())['symbols']
    o.targets.update(v['rva'] for v in public.values())
    audit=json.loads((REPORTS/'isa-audit.json').read_text())['components'][name]
    assert audit['source_sha256']==sha(original)
    changes=[];deferred=[]
    for row in audit['sites']:
        if row['category'] not in ['cpuid','cr4']: continue
        site=row['rva'];old=bytes.fromhex(row['bytes'])
        assert o.pe.get_data(site,len(old))==old
        if name=='ntoskrnl.exe' and site in [0x55520,0x55525]:
            # CR4 read at 0x55517 becomes zero. BTR EAX,7 sets CF=0,
            # so JAE at 0x5551e always selects the original CR3 flush.
            assert o.pe.get_data(0x55517,25).hex()=='0f20e00fbaf00773090f22e00c800f22e0c30f20d90f22d9c3'
            changes.append({'site':hex(site),'label':'unreachable_cr4_write_after_no_pge_branch',
                'bytes_left_original':old.hex(),'dominating_zero_read_rva':hex(0x55517),
                'branch_rva':hex(0x5551e),'no_pge_target_rva':hex(0x55529)})
            continue
        if row['category']=='cr4' and row['asm'].split(',')[-1].strip()=='cr4':
            reg=old[-1]&7
            o.edit(site,old,b'\x6a\x00'+bytes([0x58+reg]),'cr4_read_zero')
            changes.append({'site':hex(site),'label':'cr4_read_zero','length':3})
            continue
        # Decode at each source site, not at addresses inherited from Vista.
        for ins in o.decoder.disasm(o.pe.get_data(site,32),site): o.instructions[ins.address]=ins
        body=cpuid if row['category']=='cpuid' else cr4_write
        errors=[]
        for method in [o.detour,o.short_detour,o.backward_detour]:
            saved=save_state(o,c)
            try:
                change=method(c,site,body,row['category']+'_486');changes.append(change);break
            except ValueError as err:
                restore(o,c,saved);errors.append(str(err))
        else:
            deferred.append({**row,'reasons':errors})
    payload=c.finish()
    candidate=o.finish(payload,name=b'.w7cpu',writable=False)
    dest=CANDIDATES/({'ntoskrnl.exe':'nt486krn','halacpi.dll':'hal486','winload.exe':'wl486',
        'ntdll.dll':'ntdll486','ci.dll':'ci486'}[name]+'.cpu.experimental'+Path(name).suffix)
    dest.write_bytes(candidate);q=pefile.PE(data=candidate)
    assert q.OPTIONAL_HEADER.CheckSum==q.generate_checksum()
    return {'component':name,'source_sha256':sha(original),'parent_sha256':sha(raw),
        'path':str(dest),'sha256':sha(candidate),'bytes':len(candidate),'section_rva':o.rva,
        'labels':c.labels,'changes':changes,'edits':o.edits,'deferred':deferred,
        'cpuid_policy':'max basic leaf 1; native vendor/signature and FPU only when available; unknown leaves zero',
        'cr4_policy':'reads zero, writes accepted only when value is zero',
        'rdtsc_clock_port_complete':False,'boot_validated':False}

def main():
    results={}
    for name in ['ntoskrnl.exe','halacpi.dll','winload.exe','ntdll.dll','ci.dll']:
        row=build(name);results[name]=row
        print(json.dumps({'component':name,'patches':len(row['changes']),'deferred':len(row['deferred'])}),flush=True)
        report('cpu-candidates.json',{'created_utc':now(),'status':'experimental_incomplete_port',
            'profile':'one 486DX CPU, x87 FPU, non-PAE/non-PGE/no-CR4/no-TSC',
            'components':results,'bootable_release':False,'clean_install_validated':False})

if __name__=='__main__': main()
