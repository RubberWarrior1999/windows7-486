"""Compare directory MFT records and index runs across preserved VM disks."""
from common import *


def inspect(path):
    with path.open('rb') as f:
        mbr=f.read(512);entry=mbr[462:478];lba,sectors=struct.unpack_from('<II',entry,8);part=lba*512
        assert entry[4]==7 and part==105906176
        f.seek(part);boot=f.read(512);assert boot[3:11]==b'NTFS    '
        sector=struct.unpack_from('<H',boot,11)[0];cluster=sector*boot[13];mft=struct.unpack_from('<Q',boot,48)[0]
        code=struct.unpack_from('<b',boot,64)[0];record_bytes=(1<<-code) if code<0 else code*cluster
        assert sector==512 and cluster==4096 and record_bytes==1024
        result={'path':str(path),'bytes':path.stat().st_size,'cluster_bytes':cluster,'records':[]}
        for number in [532,1814,2872]:
            f.seek(part+mft*cluster+number*record_bytes);raw=f.read(record_bytes);assert raw[:4]==b'FILE'
            ofs,count=struct.unpack_from('<HH',raw,4);usn=raw[ofs:ofs+2];fixed=bytearray(raw);valid=True
            for i in range(1,count):
                tail=i*sector-2;valid &= raw[tail:tail+2]==usn;fixed[tail:tail+2]=raw[ofs+i*2:ofs+i*2+2]
            at=struct.unpack_from('<H',fixed,20)[0];row={'inode':number,'record_sha256':sha(raw),'usa_valid':valid,'attributes':[]}
            while at<=len(fixed)-8:
                kind,length=struct.unpack_from('<II',fixed,at)
                if kind==0xffffffff:break
                assert 24<=length<=len(fixed)-at
                attr=bytes(fixed[at:at+length]);nonresident=bool(attr[8]);namelen=attr[9];nameoff=struct.unpack_from('<H',attr,10)[0]
                name=attr[nameoff:nameoff+namelen*2].decode('utf-16-le') if namelen else ''
                a={'type':hex(kind),'name':name,'nonresident':nonresident}
                if kind==0xa0 and nonresident:
                    runoffset=struct.unpack_from('<H',attr,32)[0];allocated,data,initialized=struct.unpack_from('<QQQ',attr,40)
                    a.update(allocated_bytes=allocated,data_bytes=data,initialized_bytes=initialized,runlist_hex=attr[runoffset:].hex())
                    pos=runoffset;lcn=0;vcn=struct.unpack_from('<Q',attr,16)[0];runs=[]
                    while pos<len(attr) and attr[pos]:
                        header=attr[pos];pos+=1;n=header&15;o=header>>4
                        if not 1<=n<=8 or o>8 or pos+n+o>len(attr):a['invalid_runlist']=True;break
                        count=int.from_bytes(attr[pos:pos+n],'little');pos+=n
                        delta=int.from_bytes(attr[pos:pos+o],'little',signed=True) if o else 0;pos+=o;lcn+=delta
                        run={'vcn':vcn,'lcn':lcn if o else None,'clusters':count};runs.append(run);vcn+=count
                        if o and 0<=lcn<sectors*512//cluster and count>0:
                            f.seek(part+lcn*cluster);block=f.read(cluster)
                            run.update(first_block_signature=block[:4].hex(),first_block_hex=block[:96].hex(),first_block_sha256=sha(block))
                        else:run['outside_volume_or_sparse']=True
                        if len(runs)>256:a['invalid_runlist']=True;break
                    a['runs']=runs;a['run_clusters']=sum(r['clusters'] for r in runs)
                row['attributes'].append(a);at+=length
            result['records'].append(row)
    return result


def main():
    disks=[ROOT/'r3/vm/disk.img',ROOT/'r4/vm/disk-before-nsi-trace.img',ROOT/'r4/vm/disk-temp-corruption-preserved.img']
    rows=[inspect(p) for p in disks]
    report=ROOT/'r4/temp-corruption-raw-index-comparison.json'
    report.write_text(json.dumps({'utc':now(),'read_only':True,'rows':rows},indent=2)+'\n',encoding='utf-8')
    for row in rows:
        print(row['path'])
        for record in row['records']:
            print(record['inode'],'USA',record['usa_valid'])
            for a in record['attributes']:
                if a['type']=='0xa0':print(json.dumps(a))


if __name__=='__main__':main()
