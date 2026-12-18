"""Global missing-ISA backend, direct kernel CX8 and exact-build boot policies."""
from stage2lib import *
import global_ud,cx8_primitive_v2 as primitive,cpu
from stage2_prepare import unpack
import ctypes as C

def kernel(parent):
    raw=Path(parent['path']).read_bytes();o=Overlay(ensure_slots(raw,1))
    code,meta=global_ud.build(o.rva,parent['labels']['virtual_cycles'])
    # The r1 hook is replaced; its original worker remains unreferenced.
    old=json.loads((REPORTS/'cx8-candidate.json').read_text())['bridge']
    assert o.pe.get_data(0x3757a,6)==bytes.fromhex(old['hook_detour'])
    o.edit(0x3757a,bytes.fromhex(old['hook_detour']),bytes.fromhex(meta['hook_detour']),'global_ud_decoder')
    raw=o.finish(code,name=b'.w7ud',writable=False)
    # Direct resident CAS avoids an exception on every kernel list operation.
    o=Overlay(ensure_slots(raw,1));public=symbols('ntoskrnl.exe')
    o.targets.update(v['rva'] for v in public.values());c=Code(o.rva)
    mode=json.loads((R2/'clock-components.json').read_text())['components']['halacpi.dll']['state_rva']
    # Cache belongs to this kernel image; allocate a local data byte separately.
    raw=ensure_slots(raw,2);o=Overlay(raw);o.targets.update(v['rva'] for v in public.values());c=Code(o.rva)
    mode=o.rva+0x8000
    c.label('dispatch');c.emit('9cfa60');c.address(mode);c.emit('89c6803e00');c.branch('0f85','known')
    c.emit('9c5889c13500002000509d9c5831c8519da900002000');c.branch('0f84','software_mode')
    c.emit('31c00fa283f801');c.branch('0f82','software_mode')
    c.emit('b8010000000fa289c1c1e90883e10f83f905');c.branch('0f82','software_mode')
    c.emit('f7c200010000');c.branch('0f84','software_mode')
    c.emit('c60601');c.branch('e9','known')
    c.label('software_mode');c.emit('c60602')
    c.label('known');c.emit('803e01');c.branch('0f84','native')
    c.address(public['KeNumberProcessors']['rva']);c.emit('803801');c.branch('0f85','native')
    c.emit('f7c703000000');c.branch('0f85','native')
    c.emit('81ff00000080');c.branch('0f82','native')
    c.emit('89f825ff0f00003df80f0000');c.branch('0f87','native')
    c.emit('89f8c1e81425fc0f000005000030c08b00a901000000');c.branch('0f84','native')
    c.emit('a980000000');c.branch('0f85','native')
    c.emit('89f8c1e80a25fcff3f0005000000c08b00a918000000');c.branch('0f85','native')
    c.emit('83e00383f803');c.branch('0f85','native')
    c.emit('61');c.branch('e8','atomic')
    c.emit('509c5883e04083642404bf09442404589dc3')
    c.label('native');c.emit('619df00fc70fc3')
    c.label('atomic');c.data.extend(primitive.build()[0])
    audit=json.loads((REPORTS/'isa-audit.json').read_text())['components']['ntoskrnl.exe']
    forms={'f00fc70e':'89f7','f00fc70f':'89ff','f00fc74d00':'89ef'};patches=[]
    for row in audit['sites']:
        if row['category']!='cmpxchg8b':continue
        assert o.pe.get_data(row['rva'],len(bytes.fromhex(row['bytes']))).hex()==row['bytes']
        def body(code,ins,row=row):
            code.emit('57'+forms[row['bytes']]);code.branch('e8','dispatch');code.emit('5f')
        patches.append(detour(o,c,row['rva'],body,'direct_kernel_cx8'))
    result=o.finish(c.finish(),name=b'.w7cx8',writable=False)
    result=append_state(result,mode,64);result,gaps=normalize(result)
    meta.update({'direct_dispatch_rva':c.labels['dispatch'],'cached_mode_rva':mode,'direct_sites':patches})
    record('global-ud.json',meta)
    return write_binary('nt486krn.exe',result,{**parent,'path':str(BIN/'nt486krn.exe'),
        'sha256':sha(result),'bytes':len(result),'global_ud':meta,'normalization':gaps})

def signature(name,parent):
    raw=Path(parent['path']).read_bytes();o=Overlay(raw);s=symbols(name)
    start=s['ImgpFilterValidationFailure']['rva'];site=start+0x1a
    assert o.pe.get_data(start+0x12,8)==bytes.fromhex('81fb280400c07525')
    assert o.pe.get_data(site,4)==bytes.fromhex('f6450c20')
    o.edit(site,bytes.fromhex('f6450c20'),bytes.fromhex('33dbeb21'),'filter_INVALID_IMAGE_HASH_only')
    # Serialize without adding another empty section.
    data=bytearray(raw)
    for e in o.edits:
        off=o.pe.get_offset_from_rva(e['rva']);data[off:off+4]=bytes.fromhex(e['replacement'])
    result=checksum(bytes(data))
    return write_binary(Path(parent['path']).name,result,{**parent,'sha256':sha(result),'bytes':len(result),
        'signature_filter':{'function_rva':start,'site_rva':site,'before':'f6450c20','after':'33dbeb21',
            'scope':'Only STATUS_INVALID_IMAGE_HASH, all image names through this filter; not a Microsoft signature. No host policy changes.'}})

def boot_cpu(parent):
    name='bootmgr-app.exe';raw=Path(parent['path']).read_bytes();o=Overlay(ensure_slots(raw,1));c=Code(o.rva)
    o.targets.update(v['rva'] for v in symbols(name).values());changes=[]
    p=pefile.PE(data=pinned(name));decoder=o.decoder
    sites=[]
    for s in p.sections:
        if s.Characteristics&0x20000000:
            sites.extend(i for i in decoder.disasm(s.get_data()[:s.Misc_VirtualSize],s.VirtualAddress) if i.mnemonic=='cpuid' or 'cr4' in i.op_str)
    for ins in sites:
        site=ins.address
        assert o.pe.get_data(site,ins.size)==bytes(ins.bytes)
        if ins.mnemonic=='mov' and ins.op_str.endswith(', cr4'):
            o.edit(site,bytes(ins.bytes),b'\x6a\0'+bytes([0x58+(ins.bytes[-1]&7)]),'cr4_zero')
            changes.append({'site':site,'kind':'cr4_zero'})
        else:changes.append(detour(o,c,site,cpu.cpuid if ins.mnemonic=='cpuid' else cpu.cr4_write,'bootmgr_486_cpu'))
    result=o.finish(c.finish(),name=b'.w7cpu',writable=False);result,gaps=normalize(result)
    return write_binary('bootmgr-app.exe',result,{**parent,'sha256':sha(result),'bytes':len(result),'cpu_changes':changes})

def pack(app):
    template_path=Path(json.loads((ROOT/'bootmgr-input.json').read_text())['packed_source'])
    template=template_path.read_bytes();_,meta=unpack(template)
    data=Path(app['path']).read_bytes();dll=C.WinDLL('ntdll');ws=C.c_ulong();frag=C.c_ulong()
    fn=dll.RtlGetCompressionWorkSpaceSize;fn.argtypes=[C.c_ushort,C.POINTER(C.c_ulong),C.POINTER(C.c_ulong)];fn.restype=C.c_long
    assert fn(0x102,C.byref(ws),C.byref(frag))==0
    source=C.create_string_buffer(data);dest=C.create_string_buffer(len(data)*2);workspace=C.create_string_buffer(ws.value);size=C.c_ulong()
    fn=dll.RtlCompressBuffer;fn.argtypes=[C.c_ushort,C.c_void_p,C.c_ulong,C.c_void_p,C.c_ulong,C.c_ulong,C.POINTER(C.c_ulong),C.c_void_p];fn.restype=C.c_long
    assert fn(0x102,source,len(data),dest,len(dest),4096,C.byref(size),workspace)==0
    prefix=bytearray(template[:meta['start']]);struct.pack_into('<II',prefix,meta['header']+4,size.value,len(data))
    packed=bytes(prefix)+dest.raw[:size.value]+b'\0'
    # bfsvc validates the real PE envelope as well as the inner app.
    from validate import windows_checksum
    envelope=meta['header']+16;assert packed[envelope:envelope+2]==b'MZ'
    p=pefile.PE(data=packed[envelope:]);field=envelope+p.OPTIONAL_HEADER.get_field_absolute_offset('CheckSum')
    out=bytearray(packed);struct.pack_into('<I',out,field,windows_checksum(packed[envelope:])[1]);packed=bytes(out)
    assert unpack(packed)[0]==data
    assert windows_checksum(packed[envelope:])[0]==windows_checksum(packed[envelope:])[1]
    return write_binary('BOOTMGR',packed,{'app_sha256':sha(data),'original_prefix_retained_except_lengths_and_envelope_checksum':True,
        'compression_roundtrip':True,'envelope_checksum_offset':field})

def main():
    prior=json.loads((R2/'clock-components.json').read_text())['components'];rows=dict(prior)
    rows['ntoskrnl.exe']=kernel(prior['ntoskrnl.exe']);print('Global kernel decoder and 66 direct CAS sites built.',flush=True)
    rows['winload.exe']=signature('winload.exe',rows['winload.exe'])
    rows['bootmgr-app.exe']=signature('bootmgr-app.exe',boot_cpu(rows['bootmgr-app.exe']))
    rows['BOOTMGR']=pack(rows['bootmgr-app.exe'])
    ci=json.loads((REPORTS/'cpu-candidates.json').read_text())['components']['ci.dll']
    result,gaps=normalize(Path(ci['path']).read_bytes());rows['ci.dll']=write_binary('ci.dll',result,{'component':'ci.dll','normalization':gaps})
    record('components.json',{'generated_utc':now(),'components':rows,'boot_validated':False,'clean_install_validated':False})
    print(json.dumps({'components':len(rows),'bootmgr_packed_bytes':rows['BOOTMGR']['bytes']}))

if __name__=='__main__':main()
