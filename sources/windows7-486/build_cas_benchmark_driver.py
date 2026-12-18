"""Isolated kernel microbenchmark: emitted direct dispatcher versus actual #UD.

No device, disk writes or hooks. Boot-start DriverEntry records QPC samples in
its own resident image and returns. This driver is NOT part of the release ISO.
"""
from stage2lib import *
from direct_driver_cas import dispatch

DATA=0x8000
REPORT=DATA+0x200
ROWS=REPORT+0x80
QPC_IAT=DATA+0x110
OPERAND=DATA+0x800

def build(iterations=2000,repetitions=5,full_detour=False):
    c=Code(0x1000);dispatch(c,DATA)
    c.label('trap');c.emit('f00fc70fc3')
    if full_detour:
        # Same sequence as Overlay.detour on a CAS [EDI]; RET helper:
        # entry JMP, saved EDI, operand shim, dispatcher call, restored EDI, RET.
        c.label('direct_site');c.branch('e9','direct_trampoline')
        c.label('direct_trampoline');c.emit('5789ff');c.branch('e8','dispatch');c.emit('5fc3')
    c.label('qpc');c.emit('53');c.address(QPC_IAT);c.emit('8b18');c.address(REPORT+0x18)
    c.emit('50ffd35bc3') # stdcall QPC(frequency); EDX:EAX return
    def save_time(where):
        c.emit('5250');c.address(where);c.emit('59890859894804')
    c.label('entry');c.emit('9c60');c.address(REPORT+0x10);c.emit('c70001000000')
    rows=[]
    for repeat in range(repetitions):
        for offset in (0,4):
            for success in (True,False):
                for direct in ((True,False) if repeat%2==0 else (False,True)):
                    index=len(rows);row=ROWS+index*32;rows.append({'index':index,'direct':direct,'success':success,'offset':offset,'iterations':iterations,'repeat':repeat})
                    c.address(OPERAND+offset);c.emit('89c7c70744332211c7470488776655')
                    c.branch('e8','qpc');save_time(DATA+0x40)
                    c.emit('bd'+struct.pack('<I',iterations).hex())
                    label='loop_'+str(index);c.label(label)
                    c.emit('b8'+struct.pack('<I',0x11223344 if success else 0x11223345).hex())
                    c.emit('ba88776655bb44332211b988776655 68460200009d')
                    c.branch('e8',('direct_site' if full_detour else 'dispatch') if direct else 'trap')
                    c.emit('9c5e f7c640000000');c.branch('0f84' if success else '0f85','failed')
                    c.emit('3d44332211');c.branch('0f85','failed')
                    c.emit('81fa88776655');c.branch('0f85','failed')
                    c.emit('813f44332211');c.branch('0f85','failed')
                    c.emit('817f0488776655');c.branch('0f85','failed')
                    c.emit('4d');c.branch('0f85',label)
                    c.branch('e8','qpc');save_time(DATA+0x48)
                    c.address(DATA+0x40);c.emit('8b188b6804');c.address(DATA+0x48)
                    c.emit('8b088b500429d919ea');c.address(row)
                    c.emit('894810895014');c.address(REPORT+0x14);c.emit('ff00')
    c.address(REPORT+0x10);c.emit('c70002000000');c.branch('e9','finish')
    c.label('failed');c.address(REPORT+0x10);c.emit('c70003000000')
    c.label('finish');c.emit('619d31c0c20800')
    code=c.finish();assert len(code)<0x7000
    data=bytearray(0x1000);data[0x200:0x208]=b'W7CASBM1'
    struct.pack_into('<II',data,0x208,1,len(rows))
    for row in rows:struct.pack_into('<4I',data,ROWS-DATA+row['index']*32,int(row['direct']),int(row['success']),row['offset'],iterations)
    # Two DLL descriptors; existing direct-dispatch IAT slot is fixed at +0x108.
    struct.pack_into('<5I',data,0xa00,DATA+0xa60,0,0,DATA+0xb00,DATA+0x108)
    struct.pack_into('<5I',data,0xa14,DATA+0xa68,0,0,DATA+0xb10,QPC_IAT)
    for off,nameoff in ((0xa60,0xb20),(0x108,0xb20),(0xa68,0xb40),(0x110,0xb40)):
        struct.pack_into('<I',data,off,DATA+nameoff)
    for off,raw in ((0xb00,b'ntoskrnl.exe\0'),(0xb10,b'hal.dll\0'),(0xb20,b'\0\0KeNumberProcessors\0'),(0xb40,b'\0\0KeQueryPerformanceCounter\0')):
        data[off:off+len(raw)]=raw
    # A harmless relocated self-pointer permits a kernel load at any base.
    struct.pack_into('<I',data,0x7f0,0x10000+DATA)
    reloc=struct.pack('<IIHH',DATA,12,0x37f0,0)
    headers=bytearray(0x200);headers[:2]=b'MZ';struct.pack_into('<I',headers,0x3c,0x80)
    headers[0x80:0x84]=b'PE\0\0';struct.pack_into('<HHIIIHH',headers,0x84,0x14c,3,1298505600,0,0,224,0x2102)
    opt=0x98;struct.pack_into('<HBB',headers,opt,0x10b,10,0)
    struct.pack_into('<6I',headers,opt+4,align(len(code),512),0x1200,0,c.labels['entry'],0x1000,DATA)
    struct.pack_into('<III',headers,opt+28,0x10000,0x1000,0x200)
    struct.pack_into('<6H',headers,opt+40,6,1,0,0,6,1)
    struct.pack_into('<III',headers,opt+52,0,0xa000,0x200)
    struct.pack_into('<HH',headers,opt+68,1,0x140)
    struct.pack_into('<6I',headers,opt+72,0x40000,0x1000,0x100000,0x1000,0,16)
    struct.pack_into('<II',headers,opt+96+8,DATA+0xa00,60)
    struct.pack_into('<II',headers,opt+96+5*8,0x9000,len(reloc))
    code_size=align(len(code),512);data_at=512+code_size;reloc_at=data_at+len(data)
    for i,(name,rva,virtual,raw_size,at,flags) in enumerate([(b'.text',0x1000,len(code),code_size,512,0x68000020),
        (b'.data',DATA,len(data),len(data),data_at,0xc8000040),(b'.reloc',0x9000,len(reloc),512,reloc_at,0x42000040)]):
        struct.pack_into('<8sIIIIIIHHI',headers,0x178+40*i,name,virtual,rva,raw_size,at,0,0,0,0,flags)
    raw=checksum(bytes(headers)+code.ljust(code_size,b'\0')+data+reloc.ljust(512,b'\0'))
    pe=pefile.PE(data=raw);assert pe.OPTIONAL_HEADER.AddressOfEntryPoint==c.labels['entry']
    assert pe.OPTIONAL_HEADER.CheckSum==pe.generate_checksum()
    return raw,{'sha256':sha(raw),'bytes':len(raw),'iterations':iterations,'repetitions':repetitions,'rows':rows,'includes_site_detour':full_detour,
        'report_rva':REPORT,'state_rva':DATA,'labels':c.labels,'entry_rva':c.labels['entry'],
        'imports':[(d.dll.decode(),[i.name.decode() for i in d.imports]) for d in pe.DIRECTORY_ENTRY_IMPORT],
        'actual_UD_path':'LOCK CMPXCHG8B [EDI] -> installed KiTrap06 backend',
        'clock':'guest HAL KeQueryPerformanceCounter; frequency read at runtime',
        'scope':'microbenchmark in an isolated UP DX4 WinPE; no full-system performance claim',
        'included_in_release_ISO':False}

def main():
    assert REVISION=='r6'
    full='--full-detour' in sys.argv
    folder=R2/('benchmark-full' if full else 'benchmark');folder.mkdir(exist_ok=True)
    raw,meta=build(full_detour=full);(folder/'w7casbench.sys').write_bytes(raw)
    (folder/'driver.json').write_text(json.dumps(meta,indent=2)+'\n')
    print(json.dumps({'path':str(folder/'w7casbench.sys'),'sha256':meta['sha256'],'samples':len(meta['rows'])}))

if __name__=='__main__':main()
