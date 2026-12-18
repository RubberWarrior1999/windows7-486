"""Prepare an isolated P24T CD boot test with no installed OS disk attached."""
from media_common import *
import configparser,shutil,uuid

def main():
    if REVISION!='r5':raise ValueError('Select r5')
    report=json.loads((R2/'cpu-auto-release.json').read_text());iso=Path(report['iso']['path'])
    if digest(iso)!=report['iso']['sha256']:raise ValueError('ISO changed')
    vm=R2/'vm'
    if vm.exists():raise ValueError('Probe VM already exists')
    origin=ROOT/'r4/vm/86box.cfg';before=digest(origin)
    config=configparser.ConfigParser(interpolation=None);config.read(origin,encoding='utf-8-sig')
    config['General']['uuid']=str(uuid.uuid4())
    config['Machine'].update(cpu_family='pentium_p24t',cpu_speed='83333333',cpu_multi='2.5',cpu_use_dynarec='0',mem_size='262144',fpu_type='internal')
    # Only a new disposable paging helper is attached; never the current disk.
    disks={k:v for k,v in config['Hard disks'].items() if k.startswith('hdd_02_')}
    config.remove_section('Hard disks');config.add_section('Hard disks')
    config['Hard disks'].update({k.replace('hdd_02_','hdd_01_'):v for k,v in disks.items()})
    config['Hard disks']['hdd_01_fn']='swap.img'
    config['Floppy and CD-ROM drives']['cdrom_01_image_path']=str(iso)
    vm.mkdir();(vm/'nvr').mkdir()
    for source in (ROOT/'r4/vm/nvr').iterdir():
        if source.is_file():shutil.copyfile(source,vm/'nvr'/source.name)
    helper=WORKSPACE/'Windows7-486-swap-256MB.img'
    if digest(helper)!='05b9424684081f6ea791a93bb63d04dbbee493f3fc976c22f0a562187a131ca4':raise ValueError('Paging seed changed')
    shutil.copyfile(helper,vm/'swap.img')
    with (vm/'86box.cfg').open('x',encoding='utf-8') as stream:config.write(stream)
    old=json.loads((ROOT/'r4/trial-prepared.json').read_text())
    record('trial-prepared.json',{'vm':str(vm),'emulator':old['emulator'],'emulator_sha256':old['emulator_sha256'],
        'cpu':'Pentium OverDrive P24T 83 MHz','derived_from_r3_first_stage':False,
        'current_installed_os_disk_connected':False,'only_disk':'new disposable paging helper','iso':report['iso']})
    if digest(origin)!=before:raise ValueError('Current VM configuration changed')
    record('native-probe-prepared.json',{'vm':str(vm),'current_vm_config_before_and_after_sha256':before,
        'current_vm_disk_not_opened':True,'installed_os_disk_connected':False,'native_boot_validated':False})
    print(json.dumps({'vm':str(vm),'installed_disk_connected':False}))

if __name__=='__main__':main()
