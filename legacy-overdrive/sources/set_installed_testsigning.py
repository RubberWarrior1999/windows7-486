"""Bounded, reversible TESTSIGNING edit of this VM's FAT16 Boot/BCD only.

extract/apply/restore: native Windows, emulator stopped. patch-hive: WSL with
read-only libhivex to identify/verify the existing inline Boolean data byte.
No host BCD, registry, trust store, executable or installation ISO is changed.
"""
from pathlib import Path
import argparse,datetime,hashlib,json,os,struct,subprocess
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'work/testsigning-off-20261021'
DISK=ROOT/'vm/overdrive-256/grub2-win7-paging.img'
def sha(b):return hashlib.sha256(b).hexdigest()
def save(name,data):
    (OUT/name).write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
def stopped():
    assert os.name=='nt','Guest disk writes must use native Windows I/O'
    r=subprocess.run(['tasklist.exe','/FI','IMAGENAME eq 86Box.exe','/FO','CSV','/NH'],capture_output=True,check=True)
    assert b'86box.exe' not in r.stdout.lower(),'An emulator is still running'

class Fat16:
    def __init__(self,data):
        self.data=data
        assert len(data)==268435456 and data[510:512]==b'\x55\xaa'
        assert data[450]==4
        self.base=struct.unpack_from('<I',data,454)[0]*512
        assert self.base==1048576
        b=data[self.base:self.base+512]
        assert b[54:62]==b'FAT16   '
        self.bps=struct.unpack_from('<H',b,11)[0];self.spc=b[13]
        self.reserved=struct.unpack_from('<H',b,14)[0];self.fats=b[16]
        self.roots=struct.unpack_from('<H',b,17)[0];self.spf=struct.unpack_from('<H',b,22)[0]
        assert self.bps==512 and self.fats==2 and self.spc==8
        self.fatstart=self.base+self.reserved*self.bps
        self.fat=data[self.fatstart:self.fatstart+self.spf*self.bps]
        assert self.fat==data[self.fatstart+self.spf*self.bps:self.fatstart+2*self.spf*self.bps]
        assert struct.unpack_from('<H',self.fat,2)[0]&0x8000,'FAT volume was not cleanly shut down'
        self.rootstart=self.fatstart+self.fats*self.spf*self.bps
        self.datastart=self.rootstart+((self.roots*32+511)//512)*512
        self.clusterbytes=self.spc*self.bps
    def chain(self,first):
        result=[];seen=set();at=first
        while at<0xfff8:
            assert 2<=at<len(self.fat)//2 and at not in seen
            seen.add(at);result.append(at);at=struct.unpack_from('<H',self.fat,at*2)[0]
        return result
    def cluster(self,c):return self.datastart+(c-2)*self.clusterbytes
    def entry(self,directory,name):
        found=[]
        for at in range(0,len(directory),32):
            row=directory[at:at+32]
            if row[0]==0:break
            if row[0]==0xe5 or row[11]==0x0f:continue
            label=row[:8].decode('ascii').rstrip()+('.'+row[8:11].decode('ascii').rstrip() if row[8:11].strip() else '')
            if label.upper()==name:found.append(row)
        assert len(found)==1,(name,len(found))
        return found[0]
    def bcd(self):
        root=self.data[self.rootstart:self.rootstart+self.roots*32]
        boot=self.entry(root,'BOOT');assert boot[11]&0x10
        bootdir=b''.join(self.data[self.cluster(c):self.cluster(c)+self.clusterbytes] for c in self.chain(struct.unpack_from('<H',boot,26)[0]))
        row=self.entry(bootdir,'BCD');assert not row[11]&0x10
        size=struct.unpack_from('<I',row,28)[0];assert 4096<=size<=1024*1024
        clusters=self.chain(struct.unpack_from('<H',row,26)[0])
        assert len(clusters)*self.clusterbytes>=size
        ranges=[];remaining=size
        for c in clusters:
            n=min(remaining,self.clusterbytes)
            if n:ranges.append({'offset':self.cluster(c),'bytes':n})
            remaining-=n
        assert remaining==0
        data=b''.join(self.data[r['offset']:r['offset']+r['bytes']] for r in ranges)
        assert data[:4]==b'regf'
        return data,ranges

def patch_hive(element='16000049'):
    assert os.name!='nt'
    import ctypes as C
    from prepare_hives import Hive,lib
    class Reader(Hive):
        def __init__(self,path):
            self.h=lib.hivex_open(str(path).encode(),0)
            assert self.h
    def view(h):
        result={}
        for guid in h.children('Objects'):
            prefix='\\'.join(['Objects',guid,'Elements'])
            if not h.node(prefix):continue
            result[guid]={}
            for element in h.children(prefix):
                v=h.get(prefix+'\\'+element,'Element')
                if v:result[guid][element]={'type':v[0],'hex':v[1].hex()}
        return result
    source=OUT/'BCD-before';target=OUT/'BCD-testsigning-off'
    assert not target.exists()
    raw=source.read_bytes();h=Reader(source)
    try:
        before=view(h)
        bootmgr='{9dea862c-5cdd-4e70-acc1-f32b344d4795}'
        default=bytes.fromhex(before[bootmgr]['23000003']['hex']).decode('utf-16le').rstrip('\0')
        entry=before[default]
        assert bytes.fromhex(entry['12000002']['hex']).decode('utf-16le').rstrip('\0').lower()=='\\windows\\system32\\winload.exe'
        assert bytes.fromhex(entry['22000012']['hex']).decode('utf-16le').rstrip('\0')=='halacpi-tsc.dll'
        assert entry['16000049']=={'type':3,'hex':'01' if element=='16000049' else '00'}
        assert entry[element]=={'type':3,'hex':'01'}
        assert entry['16000048']=={'type':3,'hex':'00'}
        path='\\'.join(['Objects',default,'Elements',element])
        node=h.node(path);assert node
        handle=lib.hivex_node_get_value(h.h,node,b'Element');assert handle
        candidates=[at for at in (handle,handle+4) if raw[at:at+2]==b'vk']
        assert len(candidates)==1
        vk=candidates[0]
        assert struct.unpack_from('<i',raw,vk-4)[0]<0
        assert struct.unpack_from('<I',raw,vk+4)[0]==0x80000001
        assert struct.unpack_from('<I',raw,vk+12)[0]==3
        at=vk+8;assert raw[at]==1
    finally:lib.hivex_close(h.h)
    changed=bytearray(raw);changed[at]=0
    assert [i for i,(a,b) in enumerate(zip(raw,changed)) if a!=b]==[at]
    target.write_bytes(changed)
    h=Reader(target)
    try:after=view(h)
    finally:lib.hivex_close(h.h)
    expected=json.loads(json.dumps(before));expected[default][element]['hex']='00'
    assert after==expected,'An unrelated BCD element changed'
    save('hive-edit.json',{'default_loader':default,'element':element,'before':True,'after':False,
        'bcd_byte_offset':at,'bcd_before_sha256':sha(raw),'bcd_after_sha256':sha(changed),
        'bytes_changed':1,'all_other_elements_unchanged':True,'nointegritychecks':False,
        'testsigning_after':False})
    save('bcd-before-view.json',before);save('bcd-after-view.json',after)
    print(json.dumps({'prepared':True,'default_loader':default,'bytes_changed':1,'element':element,'testsigning':False}))

def main():
    global OUT
    parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['extract','patch-hive','apply','restore'])
    parser.add_argument('--diagnose-recovery',action='store_true',help='Temporary recoveryenabled-off trial, preserving TESTSIGNING off')
    args=parser.parse_args();OUT.mkdir(exist_ok=True)
    if args.diagnose_recovery:
        OUT=OUT/'normal-no-recovery';OUT.mkdir(exist_ok=True)
    if args.mode=='patch-hive':patch_hive('16000009' if args.diagnose_recovery else '16000049');return
    stopped();data=DISK.read_bytes();fat=Fat16(data);bcd,ranges=fat.bcd()
    if args.mode=='extract':
        assert not (OUT/'BCD-before').exists()
        (OUT/'BCD-before').write_bytes(bcd)
        save('extraction.json',{'observed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'disk':str(DISK),'disk_bytes':len(data),'disk_sha256':sha(data),'bcd_sha256':sha(bcd),
            'fat_clean':True,'bcd_ranges':ranges,'emulator_stopped':True,'disk_written':False})
        print(json.dumps({'bcd_extracted':True,'bytes':len(bcd),'fat_clean':True}));return
    extraction=json.loads((OUT/'extraction.json').read_text())
    edit=json.loads((OUT/'hive-edit.json').read_text())
    assert ranges==extraction['bcd_ranges']
    original=(OUT/'BCD-before').read_bytes();patched=(OUT/'BCD-testsigning-off').read_bytes()
    assert sha(original)==edit['bcd_before_sha256'] and sha(patched)==edit['bcd_after_sha256']
    before,after=(original,patched) if args.mode=='apply' else (patched,original)
    assert bcd==before and len(before)==len(after)
    if args.mode=='apply':assert sha(data)==extraction['disk_sha256']
    difference=[i for i,(a,b) in enumerate(zip(before,after)) if a!=b]
    assert difference==[edit['bcd_byte_offset']]
    logical=difference[0];diskat=None
    for row in ranges:
        if logical<row['bytes']:diskat=row['offset']+logical;break
        logical-=row['bytes']
    assert diskat is not None
    expected=bytearray(data);expected[diskat]=after[difference[0]]
    report={'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'mode':args.mode,'disk':str(DISK),'disk_byte_offset':diskat,'write_pending':True,
        'bcd_backup':str(OUT/'BCD-before'),'element':edit['element'],'value_after':args.mode!='apply',
        'testsigning':args.mode!='apply' if edit['element']=='16000049' else False,'completed':False}
    save(args.mode+'.json',report)
    with DISK.open('r+b',buffering=0) as stream:
        stream.seek(diskat);assert stream.read(1)==bytes([before[difference[0]]])
        stream.seek(diskat);assert stream.write(bytes([after[difference[0]]]))==1
        os.fsync(stream.fileno())
    actual=DISK.read_bytes()
    assert actual==expected,'Full helper-disk readback differs from the expected one-byte edit'
    assert Fat16(actual).bcd()[0]==after
    report.update(completed=True,write_pending=False,bytes_written=1,entire_helper_readback_verified=True,
        bcd_sha256=sha(after),disk_after_sha256=sha(actual),finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    save(args.mode+'.json',report);print(json.dumps(report,indent=2))
if __name__=='__main__':main()
