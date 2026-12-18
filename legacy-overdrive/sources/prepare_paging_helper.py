import hashlib,json,struct
from pathlib import Path
from fat_image import FatImage,expand_root_image
ROOT=Path(__file__).resolve().parent
VM=ROOT/'vm/overdrive-256'
source=VM/'grub2-win7.img'
target=VM/'grub2-win7-paging.img'
floppy=VM/'acpi-boot-paging.img'
if target.exists() or floppy.exists():raise FileExistsError('Paging helper already exists')
original=FatImage(source)
expected={item['path']:original.read(item['path']) for item in original.list()}
image=FatImage(source)
expand_root_image(image,256*1024*1024,{'/O7SWAP.TAG':b'WIN7-OVERDRIVE-SWAP-7C795F9B-6FCE-40E2'})
image.save_new(target)
check=FatImage(target)
for path,data in expected.items():
    if check.read(path)!=data:raise AssertionError(path)
assert check.read('/O7SWAP.TAG')==b'WIN7-OVERDRIVE-SWAP-7C795F9B-6FCE-40E2'
assert check.cluster==4096
assert struct.unpack_from('<I',check.data,458)[0]*512+check.partition==len(check.data)
assert check.data[451:454]==bytes([15,0xe0,255])
with floppy.open('xb') as out:out.write(check.data[:1440*1024])
report={'helper':str(target),'bytes':target.stat().st_size,'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),
        'floppy':str(floppy),'floppy_sha256':hashlib.sha256(floppy.read_bytes()).hexdigest(),
        'preserved_root_files':list(expected),'cluster_bytes':4096,'geometry':[32,16,1024],
        'pagefile_mib':96,'source_helper_preserved':True,'runtime_validated':False}
(ROOT/'paging-helper.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report,indent=2))
