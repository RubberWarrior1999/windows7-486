"""Read ECMA-335 metadata and IL body ranges without loading an assembly."""
import struct

def regions(pe):
    directory=pe.OPTIONAL_HEADER.DATA_DIRECTORY[14]
    if not directory.VirtualAddress:return None
    header=pe.get_data(directory.VirtualAddress,72);metadata,size=struct.unpack_from('<II',header,8)
    root=pe.get_data(metadata,size);assert root[:4]==b'BSJB'
    version=struct.unpack_from('<I',root,12)[0];at=(16+version+3)&~3
    stream_count=struct.unpack_from('<H',root,at+2)[0];at+=4;streams={}
    for _ in range(stream_count):
        offset,length=struct.unpack_from('<II',root,at);end=root.index(b'\0',at+8)
        name=root[at+8:end].decode('ascii');streams[name]=(offset,length);at=(end+4)&~3
    table_name='#~' if '#~' in streams else '#-';offset,length=streams[table_name];tables=root[offset:offset+length]
    heaps=tables[6];valid=struct.unpack_from('<Q',tables,8)[0];at=24;rows={}
    for index in range(64):
        if valid>>index&1:rows[index]=struct.unpack_from('<I',tables,at)[0];at+=4
    if heaps&0x40:at+=4
    string=4 if heaps&1 else 2;guid=4 if heaps&2 else 2;blob=4 if heaps&4 else 2
    def index(table):return 4 if rows.get(table,0)>=65536 else 2
    def coded(bits,types):return 4 if max((rows.get(t,0) for t in types),default=0)>=(1<<(16-bits)) else 2
    sizes={0:2+string+guid*3,1:coded(2,[0,26,35,1])+string*2,
        2:4+string*2+coded(2,[2,1,27])+index(4)+index(6),3:index(4),4:2+string+blob,5:index(6)}
    for table in range(6):at+=rows.get(table,0)*sizes[table]
    width=8+string+blob+index(8);methods=[];strings_offset,_=streams['#Strings']
    for number in range(rows.get(6,0)):
        start=at+number*width;rva,impl,flags=struct.unpack_from('<IHH',tables,start)
        if not rva or impl&3:continue
        name_index=int.from_bytes(tables[start+8:start+8+string],'little');ns=strings_offset+name_index
        end=root.find(b'\0',ns);name=root[ns:end].decode('utf-8',errors='replace') if end>=0 else ''
        data=pe.get_data(rva,12)
        if not data:continue
        if data[0]&3==2:header_bytes=1;code_size=data[0]>>2
        elif data[0]&3==3 and len(data)>=12:
            header_bytes=(struct.unpack_from('<H',data)[0]>>12)*4;code_size=struct.unpack_from('<I',data,4)[0]
            if not 12<=header_bytes<=60:continue
        else:continue
        if not 0<code_size<=pe.OPTIONAL_HEADER.SizeOfImage-rva-header_bytes:continue
        methods.append({'token':hex(0x06000001+number),'name':name,'header_rva':rva,'il_start':rva+header_bytes,'il_end':rva+header_bytes+code_size})
    return {'metadata_start':metadata,'metadata_end':metadata+size,'method_bodies':methods}
