"""Isolated r6 486 WinPE probe: only a new disposable paging helper."""
from media_common import *
import configparser,shutil,uuid

def main():
    assert REVISION=='r6'
    release=json.loads((R2/'direct-driver-release.json').read_text());iso=release['iso']
    assert digest(iso['path'])==iso['sha256']
    vm=R2/'vm'
    if vm.exists():raise ValueError('Probe already prepared')
    cfg=configparser.ConfigParser(interpolation=None);cfg.read(ROOT/'r5/vm/86box.cfg',encoding='utf-8-sig')
    cfg['General']['uuid']=str(uuid.uuid4())
    cfg['Machine'].update(cpu_family='idx4',cpu_speed='100000000',cpu_multi='3',cpu_use_dynarec='0',fpu_type='internal')
    cfg['Video']['gfxcard']='s3_trio64_pci'
    cfg['Floppy and CD-ROM drives']['cdrom_01_image_path']=str(iso['path'])
    cfg['Hard disks']={'hdd_01_fn':'swap.img','hdd_01_ide_channel':'0:1','hdd_01_parameters':'32, 16, 1024, 0, ide','hdd_01_speed':'ramdisk'}
    seed=WORKSPACE/'Windows7-486-swap-256MB.img';assert digest(seed)=='05b9424684081f6ea791a93bb63d04dbbee493f3fc976c22f0a562187a131ca4'
    vm.mkdir();shutil.copytree(WORKSPACE/'vista-486-plan-20261026/ejecuciones/20261128-I486-advanced-first/nvr',vm/'nvr');shutil.copyfile(seed,vm/'swap.img')
    with (vm/'86box.cfg').open('x',encoding='utf-8') as f:cfg.write(f)
    (vm/'86box_global.cfg').write_text('[Emulator]\nconfirm_exit = 0\nconfirm_reset = 1\nconfirm_save = 0\n',encoding='ascii')
    old=json.loads((ROOT/'r5/trial-prepared.json').read_text())
    record('trial-prepared.json',{'vm':str(vm),'emulator':old['emulator'],'emulator_sha256':old['emulator_sha256'],
        'cpu':'Intel DX4 100 MHz','derived_from_r3_first_stage':False,'current_installed_os_disk_connected':False,
        'only_disk':'new disposable paging helper','iso':iso,'cpu_engine':'interpreter','graphics':'s3_trio64_pci'})
    print(json.dumps({'vm':str(vm),'only_disk':'new disposable paging helper'}))

if __name__=='__main__':main()
