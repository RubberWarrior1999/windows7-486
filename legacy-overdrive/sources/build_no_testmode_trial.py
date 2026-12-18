"""Build an isolated WinPE CD/VM with one NEW helper and NO installed disk."""
from pathlib import Path
import configparser,hashlib,importlib.util,json,shutil,sys,uuid
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'tools/python'))
import pefile,pycdlib
OUT=ROOT/'work/no-testmode-trial'
VM=ROOT/'vm/no-testmode-winpe'
ISO=OUT/'isolated-winpe-no-testmode.iso'
def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
report=json.loads((OUT/'wim-build.json').read_text())
assert report['wim_verified'] and report['readback_verified'] and not report['testsigning']
assert not VM.exists() and not ISO.exists()
probe=pefile.PE(str(OUT/'odprobe.exe'));assert probe.FILE_HEADER.Machine==0x14c
assert probe.OPTIONAL_HEADER.MajorSubsystemVersion==6
files={'/BOOTMGR;1':ROOT/'work/source/bootmgr','/SOURCES/BOOT.WIM;1':OUT/'boot.wim',
    '/BOOT/BCD;1':OUT/'BCD','/BOOT/ETFSBOOT.COM;1':ROOT/'work/source/boot/etfsboot.com'}
for source in (ROOT/'work/iso-root/boot').rglob('*'):
    relative=source.relative_to(ROOT/'work/iso-root/boot')
    if source.is_file() and (source.name.lower()=='boot.sdi' or relative.parts[0].lower()=='fonts'):
        files['/BOOT/'+relative.as_posix().upper()+';1']=source
assert any(p.endswith('/BOOT.SDI;1') for p in files)
iso=pycdlib.PyCdlib();iso.new(interchange_level=3,vol_ident='OD_NOTESTMODE_TRIAL')
dirs=set()
for name in files:
    p=Path(name).parent
    while p.as_posix()!='/':dirs.add(p.as_posix());p=p.parent
for folder in sorted(dirs,key=lambda p:(p.count('/'),p)):iso.add_directory(iso_path=folder)
for name,source in files.items():iso.add_file(str(source),iso_path=name)
iso.add_eltorito('/BOOT/ETFSBOOT.COM;1',bootcatfile='/BOOT.CAT;1',boot_load_size=8,boot_info_table=False)
iso.write(str(ISO));iso.close()
iso=pycdlib.PyCdlib();iso.open(str(ISO))
for name in ('/SOURCES/BOOT.WIM;1','/BOOT/BCD;1','/BOOTMGR;1'):
    with iso.open_file_from_iso(iso_path=name) as stream:assert hashlib.file_digest(stream,'sha256').hexdigest()==sha(files[name])
iso.close()
kit=ROOT/'documentation-windows7-20261021/kit'
spec=importlib.util.spec_from_file_location('overdrive_seed',kit/'restore_preserved_vm.py')
seed=importlib.util.module_from_spec(spec);spec.loader.exec_module(seed)
helper=seed.helper_bytes()
assert hashlib.sha256(helper).hexdigest()=='34ba83c3e0fdd66315511b793c9ee678a036527338a80e89b2bea77aa773fce2'
VM.mkdir()
(VM/'grub2-win7-paging.img').write_bytes(helper)
(VM/'acpi-boot-paging.img').write_bytes(helper[:1440*1024])
source_cfg=ROOT/'vm/overdrive-256/86box.cfg';before_cfg=sha(source_cfg)
cfg=configparser.ConfigParser(interpolation=None);cfg.read(source_cfg,encoding='utf-8-sig')
cfg['General']['uuid']=str(uuid.uuid4())
for key in list(cfg['Hard disks']):
    if not key.startswith('hdd_01_'):del cfg['Hard disks'][key]
cfg['Hard disks']['hdd_01_fn']='grub2-win7-paging.img'
cfg['Floppy and CD-ROM drives']['cdrom_01_image_path']=str(ISO.resolve())
cfg['Floppy and CD-ROM drives']['fdd_01_fn']='acpi-boot-paging.img'
with (VM/'86box.cfg').open('x',encoding='utf-8') as stream:cfg.write(stream)
(VM/'nvr').mkdir()
for source in (ROOT/'vm/overdrive-256/nvr').glob('*'):
    if source.is_file():shutil.copy2(source,VM/'nvr'/source.name)
assert sha(source_cfg)==before_cfg
assert cfg['Machine']['cpu_family']=='pentium_p24t' and cfg['Machine']['cpu_use_dynarec']=='0' and cfg['Machine']['mem_size']=='262144'
assert list(k for k in cfg['Hard disks'] if k.endswith('_fn'))==['hdd_01_fn']
assert not (VM/'disk.img').exists()
identity={'iso':str(ISO),'iso_sha256':sha(ISO),'iso_bytes':ISO.stat().st_size,
    'embedded_wim_bcd_bootmgr_verified':True,'vm':str(VM),'single_new_helper_only':True,
    'installed_os_disk_connected':False,'installed_vm_config_sha256_unchanged':before_cfg,
    'testsigning':False,'nointegritychecks':True,'alternate_loader':report['alternate_path'],
    'cpu':'Pentium OverDrive 83 MHz','board':'HOT-433A','ram_mib':256,'dynarec':False,
    'candidate_iso_modified':False,'runtime_validated':False}
(OUT/'build.json').write_text(json.dumps(identity,indent=2));print(json.dumps(identity,indent=2))
if not (OUT/'originals-before-trial.json').exists():
    original=ROOT/'vm/overdrive-256/disk.img'
    with original.open('rb') as f:
        first=f.read(1024*1024);f.seek(-1024*1024,2);last=f.read(1024*1024)
    (OUT/'originals-before-trial.json').write_text(json.dumps({'config_sha256':before_cfg,
        'installed_helper_sha256':sha(ROOT/'vm/overdrive-256/grub2-win7-paging.img'),
        'os_disk_bytes':original.stat().st_size,'os_disk_mtime_ns':original.stat().st_mtime_ns,
        'os_disk_head_tail_sha256':hashlib.sha256(first+last).hexdigest()},indent=2))
