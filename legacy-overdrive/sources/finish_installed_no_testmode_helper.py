"""Bounded FAT16 allocation on a NEW helper copy; original helper is read-only.

Keeps existing file chains except extending BCD, allocates only free clusters,
and verifies every pre-existing file except the intentionally changed BCD.
"""
from pathlib import Path
import datetime,hashlib,json,os,struct,subprocess
from fat_image import FatImage
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'work/no-testmode-installed'
path=ROOT/'vm/no-testmode-installed/grub2-win7-paging.img'
assert os.name=='nt'
processes=subprocess.run(['tasklist.exe','/FI','IMAGENAME eq 86Box.exe','/FO','CSV','/NH'],capture_output=True,check=True)
assert b'86box.exe' not in processes.stdout.lower()
assert not (OUT/'helper-build.json').exists()
pre=json.loads((OUT/'preflight.json').read_text());patch=json.loads((ROOT/'work/no-testmode-trial/loader-patch.json').read_text())
def sha(data):return hashlib.sha256(data).hexdigest()
def file_sha(p):
    with p.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
assert file_sha(path)==pre['original_helper_sha256']
assert file_sha(ROOT/'vm/overdrive-256/grub2-win7-paging.img')==pre['original_helper_sha256']
f=FatImage(path);original=bytes(f.data);before={e['path']:sha(f.read(e['path'])) for e in f.list()}
assert f.data[f.fat:f.fat+f.fat_size]==f.data[f.fat+f.fat_size:f.fat+2*f.fat_size]
bcd=(OUT/'BCD-trial').read_bytes();loader=(ROOT/'work/no-testmode-trial/odload.exe').read_bytes()
assert sha(loader)==patch['output_sha256']
assert struct.unpack_from('<I',bcd,4)[0]==struct.unpack_from('<I',bcd,8)[0],'Unclean BCD hive'
max_cluster=(len(f.data)-f.clusters)//f.cluster+2
free=[n for n in range(2,max_cluster) if struct.unpack_from('<H',f.data,f.fat+n*2)[0]==0]
allocated=[]
def allocate(count):
    assert len(free)>=count
    result=free[:count];del free[:count];allocated.extend(result)
    return result
def put16(cluster,next_cluster):
    for number in range(f.fats):struct.pack_into('<H',f.data,f.fat+number*f.fat_size+cluster*2,next_cluster)
def write_chain(chain,data):
    assert chain and len(set(chain))==len(chain) and len(data)<=len(chain)*f.cluster
    padded=data.ljust(len(chain)*f.cluster,b'\0')
    for i,cluster in enumerate(chain):
        put16(cluster,chain[i+1] if i+1<len(chain) else 0xffff)
        offset=f.clusters+(cluster-2)*f.cluster
        f.data[offset:offset+f.cluster]=padded[i*f.cluster:(i+1)*f.cluster]
entry=f.find('/Boot/BCD');old_chain=[(p-f.clusters)//f.cluster+2 for p in f.chain(entry['cluster'])]
needed=(len(bcd)+f.cluster-1)//f.cluster
assert needed>=len(old_chain)
chain=old_chain+allocate(needed-len(old_chain));write_chain(chain,bcd)
struct.pack_into('<I',f.data,entry['entry_offset']+28,len(bcd))
assert not any(e['path'].lower()=='/odload.exe' for e in f.list())
slot=next(p for p in range(f.root,f.root+f.root_bytes,32) if f.data[p] in (0,0xe5))
loader_chain=allocate((len(loader)+f.cluster-1)//f.cluster);write_chain(loader_chain,loader)
f.data[slot:slot+32]=bytes(32);f.data[slot:slot+11]=b'ODLOAD  EXE';f.data[slot+11]=0x20
struct.pack_into('<H',f.data,slot+26,loader_chain[0]);struct.pack_into('<I',f.data,slot+28,len(loader))
assert f.data[:1048576]==original[:1048576], 'MBR/GRUB changed'
assert f.data[f.fat:f.fat+f.fat_size]==f.data[f.fat+f.fat_size:f.fat+2*f.fat_size]
assert f.read('/Boot/BCD')==bcd and f.read('/odload.exe')==loader
after={e['path']:sha(f.read(e['path'])) for e in f.list()}
assert set(after)==set(before)|{'/ODLOAD.EXE'}
assert all(after[p]==digest for p,digest in before.items() if p.lower()!='/boot/bcd')
assert file_sha(path)==pre['original_helper_sha256']
with path.open('r+b',buffering=0) as stream:
    assert stream.write(f.data)==len(f.data);os.fsync(stream.fileno())
assert path.read_bytes()==f.data,'Complete trial helper readback failed'
assert file_sha(ROOT/'vm/overdrive-256/grub2-win7-paging.img')==pre['original_helper_sha256']
report={'built_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'helper':str(path),
    'helper_sha256':sha(f.data),'bcd_sha256':sha(bcd),'loader_sha256':sha(loader),
    'testsigning':False,'original_boot_entry_preserved':True,'original_helper_unchanged':True,
    'installed_ntfs_disk_written':False,'original_config_unchanged':True,'all_other_helper_files_unchanged':True,
    'mbr_and_grub_unchanged':True,'fat_copies_match':True,'whole_helper_readback_verified':True,
    'new_free_clusters_allocated':len(allocated),'bcd_chain_extended_by':len(chain)-len(old_chain),
    'loader_path':'\\odload.exe','new_loader_guid':pre['trial_guid'],
    'native_windows_io':True,'runtime_validated':False}
(OUT/'helper-build.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
