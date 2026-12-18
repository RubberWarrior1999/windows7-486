"""Diagnostic-only NSI Enter/Leave tracing; preserve the original API calls."""
from media_common import *

def main():
    assert REVISION=='r4'
    source=R2/'diagnostics-nsi/original/nsisvc.dll';raw=source.read_bytes()
    sy=json.loads((REPORTS/'symbols-nsisvc.dll.json').read_text());assert sha(raw)==sy['source_sha256']
    pe=pefile.PE(data=raw);bound=pe.OPTIONAL_HEADER.DATA_DIRECTORY[11];working=bytearray(raw)
    # This image puts its optional bound-import cache in the next header slot.
    # Remove the cache and let the native loader resolve every import normally.
    assert bound.VirtualAddress==pe.sections[-1].get_file_offset()+40
    assert bound.VirtualAddress+bound.Size<=pe.OPTIONAL_HEADER.SizeOfHeaders
    working[bound.VirtualAddress:bound.VirtualAddress+bound.Size]=bytes(bound.Size)
    struct.pack_into('<II',working,bound.get_file_offset(),0,0)
    o=Overlay(ensure_slots(bytes(working),1));c=Code(o.rva);data=o.rva+0x2000
    imports={i.name.decode():i.address-o.pe.OPTIONAL_HEADER.ImageBase for x in o.pe.DIRECTORY_ENTRY_IMPORT for i in x.imports if i.name}
    lock=sy['symbols']['NsiKernelClientNotificationListLock']['rva'];assert lock==0x50a0
    def log(phase):
        skip='skip_'+str(len(c.data));c.emit('9c60 8b742428')
        c.address(lock);c.emit('39c6');c.branch('0f85',skip)
        c.address(data);c.emit('89c7 b801000000 f00fc107 8d5001 25ff000000 c1e006 8d7c0740')
        c.emit('c74704');c.data.extend(struct.pack('<I',phase))
        c.emit('64a124000000 894708 89770c 8b4604 894710 8b4608 894714 8b460c 894718')
        c.emit('8b442424 89471c 8b44241c 894720 8b442420 894724 8917')
        c.label(skip);c.emit('619d')
    for name,phase in [('EnterCriticalSection',1),('LeaveCriticalSection',3)]:
        c.label(name);log(phase)
        c.emit('ff742404');c.address(imports[name]);c.emit('ff10')
        log(phase+1);c.emit('c20400')
    patches=[]
    for name in ['EnterCriticalSection','LeaveCriticalSection']:
        needle=b'\xff\x15'+struct.pack('<I',o.pe.OPTIONAL_HEADER.ImageBase+imports[name])
        for section in o.pe.sections:
            if not section.Characteristics&0x20000000:continue
            content=section.get_data();at=0
            while (at:=content.find(needle,at))>=0:
                site=section.VirtualAddress+at;at+=6
                assert not any(site<t<site+6 for t in o.targets)
                target=c.labels[name];replacement=b'\xe8'+struct.pack('<i',target-site-5)+b'\x90'
                o.edit(site,needle,replacement,'trace_'+name);o.removed_relocations.add(site+2)
                patches.append({'rva':site,'api':name,'before':needle.hex(),'after':replacement.hex()})
    assert len(patches)>=4
    code=c.finish();assert len(code)<=0x2000
    payload=code+bytes(0x2000-len(code))+bytes(0x40+256*64)
    result=o.finish(payload,name=b'.nsitr',writable=True)
    folder=R2/'diagnostics-nsi';folder.mkdir(exist_ok=True);path=folder/'nsisvc-trace.dll';path.write_bytes(result)
    record('nsi-lock-trace-build.json',{'generated_utc':now(),'diagnostic_only':True,'source':str(source),
        'source_sha256':sha(raw),'path':str(path),'sha256':sha(result),'lock_rva':lock,'data_rva':data,
        'ring_entries':256,'entry_bytes':64,'labels':c.labels,'patches':patches,
        'original_enter_leave_calls_retained':True,'force_unlock_or_skip':False,'installed_in_guest':False,
        'bound_import_cache_removed':True,'native_loader_resolves_imports':True})
    print(json.dumps({'diagnostic_built':True,'call_sites':len(patches),'sha256':sha(result)}))

if __name__=='__main__':main()
