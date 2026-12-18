"""Find on-disk MFT references to the corrupt Temp index cluster, read-only."""
from common import *
import argparse


def fixed(raw):
    if raw[:4]!=b'FILE':return None
    b=bytearray(raw);off,count=struct.unpack_from('<HH',b,4)
    if off+count*2>len(b):return None
    for i in range(1,count):
        end=i*512
        if end>len(b) or b[end-2:end]!=b[off:off+2]:return None
        b[end-2:end]=b[off+i*2:off+i*2+2]
    return b


def attributes(b):
    at=struct.unpack_from('<H',b,20)[0]
    while at<len(b)-8:
        kind,size=struct.unpack_from('<II',b,at)
        if kind==0xffffffff:return
        if size<24 or size>len(b)-at:return
        yield kind,bytes(b[at:at+size]);at+=size


def runs(a):
    pos=struct.unpack_from('<H',a,32)[0];lcn=0;vcn=struct.unpack_from('<Q',a,16)[0]
    while pos<len(a) and a[pos]:
        code=a[pos];pos+=1;n=code&15;o=code>>4
        if not 1<=n<=8 or o>8 or pos+n+o>len(a):return
        count=int.from_bytes(a[pos:pos+n],'little');pos+=n
        if o:lcn+=int.from_bytes(a[pos:pos+o],'little',signed=True)
        pos+=o;yield vcn,lcn if o else None,count;vcn+=count


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--trial',choices=['current','r3','old-rc3','post-chkdsk','restored','account','clean-checkpoint','before-alias'],default='current');parser.add_argument('--cluster',type=int,default=1428164);parser.add_argument('--label',default='');parser.add_argument('--inode',type=int,action='append',default=[]);args=parser.parse_args()
    assert all(c.isalnum() or c in '-_' for c in args.label)
    work=ROOT/'r4';disk={'current':work/'vm/disk-temp-corruption-preserved.img','r3':ROOT/'r3/vm/disk.img','old-rc3':work/'vm/disk-before-nsi-trace.img','post-chkdsk':work/'vm/disk-post-chkdsk-preserved.img','restored':work/'vm/disk.img','account':work/'vm/disk.img','clean-checkpoint':work/'clean-checkpoint-test/disk.img','before-alias':work/'vm/disk-before-sam-alias-repair-preserved.img'}[args.trial];part=105906176;target=args.cluster
    if args.trial in ['restored','account']:assert json.loads((work/'trial-stopped.json').read_text())['pid']==json.loads((work/'trial-process.json').read_text())['pid']
    assert 0<=target<5216511
    with disk.open('rb') as f:
        f.seek(part);boot=f.read(512);cluster=4096;assert boot[3:11]==b'NTFS    '
        mft=struct.unpack_from('<Q',boot,48)[0];f.seek(part+mft*cluster);record=fixed(f.read(1024));assert record
        data=next(a for kind,a in attributes(record) if kind==0x80 and a[8] and not a[9]);size=struct.unpack_from('<Q',data,48)[0]
        raw=bytearray()
        for vcn,lcn,count in runs(data):
            assert lcn is not None and vcn*cluster==len(raw)
            f.seek(part+lcn*cluster);raw.extend(f.read(count*cluster))
        raw=raw[:size];owners=[];names={};valid=0;extents=[]
        for number in range(len(raw)//1024):
            b=fixed(raw[number*1024:(number+1)*1024])
            if b is None or not struct.unpack_from('<H',b,22)[0]&1:continue
            valid+=1
            for kind,a in attributes(b):
                if kind==0x30 and not a[8]:
                    offset=struct.unpack_from('<H',a,20)[0];v=a[offset:];parent=struct.unpack_from('<Q',v)[0]&0xffffffffffff
                    name=v[66:66+v[64]*2].decode('utf-16-le',errors='replace')
                    if number not in names or v[65]!=2:names[number]=(parent,name)
                if a[8]:
                    for vcn,lcn,count in runs(a):
                        nameoff=struct.unpack_from('<H',a,10)[0];stream=a[nameoff:nameoff+a[9]*2].decode('utf-16-le')
                        if lcn is not None and count and 0<=lcn<5216511 and lcn+count<=5216511:
                            extents.append((lcn,lcn+count,number,hex(kind),stream,vcn))
                        if lcn is not None and lcn<=target<lcn+count:
                            owners.append({'inode':number,'attribute_type':hex(kind),'attribute_name':stream,
                                'vcn':vcn,'lcn':lcn,'clusters':count,'target_vcn':vcn+target-lcn})
        def path(number):
            parts=[];visited=set()
            while number in names and number not in visited and number!=5:
                visited.add(number);number,name=names[number];parts.append(name)
            return '/'+('/'.join(reversed(parts)))
        for owner in owners:owner['path']=path(owner['inode'])
        active=[];overlaps=[]
        def descriptor(e):return {'inode':e[2],'type':e[3],'stream':e[4],'vcn':e[5],'lcn':e[0],'clusters':e[1]-e[0],'path':path(e[2])}
        for e in sorted(extents):
            active=[old for old in active if old[1]>e[0]]
            for old in active:
                if old[2:]!=e[2:]:overlaps.append({'start_lcn':e[0],'clusters':min(old[1],e[1])-e[0],'owners':[descriptor(old),descriptor(e)]})
            active.append(e)
        bitmap_record=fixed(raw[6*1024:7*1024]);assert bitmap_record
        bitmap_attr=next(a for kind,a in attributes(bitmap_record) if kind==0x80 and a[8] and not a[9])
        bitmap=bytearray()
        for vcn,lcn,count in runs(bitmap_attr):
            assert lcn is not None and vcn*cluster==len(bitmap)
            f.seek(part+lcn*cluster);bitmap.extend(f.read(count*cluster))
        free_referenced=[];free_referenced_count=0
        for e in extents:
            missing=[c for c in range(e[0],e[1]) if not bitmap[c>>3]&(1<<(c&7))]
            if missing:
                free_referenced_count+=len(missing)
                if len(free_referenced)<64:free_referenced.append({'extent':descriptor(e),'missing_clusters':len(missing),'first_missing_lcns':missing[:16]})
        f.seek(part+target*cluster);block=f.read(cluster)
    result={'utc':now(),'read_only':True,'disk':str(disk),'target_lcn':target,'mft_data_bytes':size,
        'valid_in_use_records':valid,'owners':owners,'block_sha256':sha(block),'block_first_256_hex':block[:256].hex(),
        'nonresident_extents_examined':len(extents),'all_detected_allocation_overlaps':overlaps,'overlap_ranges_count':len(overlaps),
        'referenced_cluster_marked_free_count':free_referenced_count,'referenced_cluster_marked_free_examples':free_referenced,
        'requested_inode_paths':{str(n):path(n) for n in args.inode}}
    name='temp-corruption-cluster-owners.json' if args.trial=='current' and target==1428164 else 'temp-cluster-owners-'+args.trial+'-'+str(target)+'.json'
    if args.label:name=name.removesuffix('.json')+'-'+args.label+'.json'
    (work/name).write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k not in ['all_detected_allocation_overlaps','block_first_256_hex','referenced_cluster_marked_free_examples']}))


if __name__=='__main__':main()
