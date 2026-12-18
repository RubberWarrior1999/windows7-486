"""Switch only this stopped VM's config after verifying its blank target."""
import configparser,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
VM=ROOT/'vm/overdrive-256'
disk=VM/'disk.img'
assert disk.resolve().parent==VM.resolve()
with disk.open('rb') as source:
    head=source.read(16384);source.seek(-16384,2);tail=source.read(16384)
if any(head) or any(tail):raise ValueError('Target no longer has zeroed head/tail; refusing to treat it as empty')
standard='--standard' in sys.argv
build=json.loads((ROOT/('iso-paging-standard-build.json' if standard else 'iso-paging-build.json')).read_text(encoding='utf-8'))
iso=Path(build['iso'])
with iso.open('rb') as source:actual=hashlib.file_digest(source,'sha256').hexdigest()
assert actual==build['sha256']
validation=json.loads((ROOT/'odboot-validation.json').read_text(encoding='utf-8'))
assert validation['all_passed']
cfg=configparser.ConfigParser(interpolation=None)
cfg.read(VM/'86box.cfg',encoding='utf-8-sig')
assert cfg['Hard disks']['hdd_02_fn']=='disk.img'
assert cfg['Machine']['cpu_family']=='pentium_p24t' and cfg['Machine']['mem_size']=='262144'
cfg['Hard disks']['hdd_01_fn']='grub2-win7-paging.img'
cfg['Hard disks']['hdd_01_parameters']='32, 16, 1024, 0, ide'
cfg['Floppy and CD-ROM drives']['fdd_01_fn']='acpi-boot-paging.img'
cfg['Floppy and CD-ROM drives']['cdrom_01_image_path']='../../'+iso.name
with (VM/'86box.cfg').open('w') as output:cfg.write(output)
report={'iso':str(iso),'iso_sha256':actual,'target_head_tail_zero':True,'target_bytes':disk.stat().st_size,
        'helper_mib':256,'pagefile_mib':96,'guest_ram_mib':256,'native_installation_completed':False}
(ROOT/'paging-trial-activation.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report,indent=2))
