import configparser
import hashlib
import json
import shutil
import uuid
from pathlib import Path
from fat_image import FatImage, expand_root_image

ROOT=Path(__file__).resolve().parent
VISTA=ROOT.parent/'vista-overdrive-acpi'


def main():
    destination=ROOT/'vm/overdrive-256'
    destination.mkdir(parents=True,exist_ok=True)
    source=VISTA/'clean-lfh-20261007/full-control-vm/grub2-vista.img'
    image=FatImage(source)
    config=image.read('/G2VISTA').decode().replace('\r','')
    config=config.replace('original Vista DVD','Windows 7 SP1 test DVD')
    image.replace('/G2VISTA',config.encode())
    menu=(b'timeout 0\ndefault 0\nfallback 1\n'
          b'title Installed Windows 7\nfind --ignore-floppies --ignore-cd --set-root /BOOTMGR\nchainloader /BOOTMGR\nboot\n'
          b'title Windows 7 Setup\ncdrom --init\nmap --hook\nroot (cd0)\nchainloader /BOOTMGR\nboot\n')
    image.replace('/MENU.LST',menu)
    expand_root_image(image)
    if (destination/'grub2-win7.img').exists():
        if (destination/'grub2-win7.img').read_bytes()!=bytes(image.data):
            # The first preparation stopped before writing a VM config.
            # Preserve that 32 MB trial helper and write the expanded one.
            if (destination/'86box.cfg').exists():
                raise ValueError('Existing configured helper differs; refusing overwrite')
            (destination/'grub2-win7.img').rename(destination/'grub2-win7-32mb-before-expansion.img')
            image.save_new(destination/'grub2-win7.img')
    else:
        image.save_new(destination/'grub2-win7.img')
    check=FatImage(destination/'grub2-win7.img')
    for path in ['/FADT','/DSDT','/GRLDR','/IORW']:
        if check.read(path)!=FatImage(source).read(path): raise AssertionError(path)
    nvr=destination/'nvr'
    nvr.mkdir(exist_ok=True)
    for path in (VISTA/'vm/vista-acpi-injection-86box60/nvr').glob('*'):
        shutil.copy2(path,nvr/path.name)
    cfg=configparser.ConfigParser(interpolation=None)
    cfg.read(VISTA/'clean-lfh-20261007/full-control-vm/86box.cfg',encoding='utf-8-sig')
    cfg['General']['uuid']=str(uuid.uuid4())
    cfg['Hard disks']['hdd_01_fn']='grub2-win7.img'
    cfg['Hard disks']['hdd_01_parameters']='32, 16, 512, 0, ide'
    cfg['Floppy and CD-ROM drives']['fdd_01_fn']='acpi-boot.img'
    cfg['Floppy and CD-ROM drives']['cdrom_01_image_path']='../../windows7-overdrive-test.iso'
    with (destination/'86box.cfg').open('x') as f: cfg.write(f)
    (ROOT/'grub2-win7.cfg').write_text(config,encoding='utf-8')
    report={'helper':str(destination/'grub2-win7.img'),
            'helper_sha256':hashlib.sha256((destination/'grub2-win7.img').read_bytes()).hexdigest(),
            'emulator':str(VISTA/'emulator-86box60-idefix/86Box.exe'),
            'emulator_sha256':hashlib.sha256((VISTA/'emulator-86box60-idefix/86Box.exe').read_bytes()).hexdigest(),
            'hardware':{'machine':'hot433a','cpu':'pentium_p24t','cpu_hz':83333333,
                        'ram_kib':262144,'cpu_use_dynarec':0},
            'target_disk_created':False,'runtime_validated':False}
    (ROOT/'vm-preparation.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))


if __name__=='__main__': main()
