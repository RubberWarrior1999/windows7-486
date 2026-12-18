"""Create an isolated DX4/256 MiB validation VM; no previous VM disks reused."""
from media_common import *
import configparser,shutil,uuid,ctypes as C
from ctypes import wintypes as W
import msvcrt

VM=R2/'vm';EMU=WORKSPACE/'vista-overdrive-acpi/emulator-86box60-idefix'

def main():
    iso=json.loads((R2/'iso.json').read_text());assert digest(iso['path'])==iso['sha256']
    VM.mkdir(exist_ok=True);disk=VM/'disk.img';size=41610*16*63*512
    if disk.exists():raise FileExistsError('Do not reset an existing trial disk')
    with disk.open('xb') as f:
        api=C.WinDLL('kernel32',use_last_error=True)
        api.DeviceIoControl.argtypes=[W.HANDLE,W.DWORD,C.c_void_p,W.DWORD,C.c_void_p,W.DWORD,C.POINTER(W.DWORD),C.c_void_p]
        n=W.DWORD();sparse=bool(api.DeviceIoControl(msvcrt.get_osfhandle(f.fileno()),0x900c4,None,0,None,0,C.byref(n),None))
        assert sparse,'Sparse target creation failed'
        f.truncate(size)
    with disk.open('rb') as f:
        for pos in [0,size//2,size-1048576]:f.seek(pos);assert not any(f.read(1048576))
    helper=json.loads((R2/'bootstrap.json').read_text())
    shutil.copyfile(helper['helper'],VM/'swap.img');assert digest(VM/'swap.img')==helper['helper_sha256']
    cfg=configparser.ConfigParser(interpolation=None)
    cfg.read(WORKSPACE/'vista-486-plan-20261026/ejecuciones/20261128-I486-advanced-first/setup.cfg',encoding='utf-8-sig')
    cfg['General']['uuid']=str(uuid.uuid4());cfg['General']['confirm_exit']='0'
    cfg['Machine'].update({'cpu_family':'idx4','cpu_speed':'100000000','cpu_multi':'3','cpu_use_dynarec':'0',
        'fpu_type':'internal','mem_size':'262144','machine':'hot433a','time_sync':'disabled'})
    cfg['Hard disks']={'hdd_01_fn':'disk.img','hdd_01_ide_channel':'0:0','hdd_01_parameters':'63, 16, 41610, 0, ide','hdd_01_speed':'ramdisk',
        'hdd_02_fn':'swap.img','hdd_02_ide_channel':'0:1','hdd_02_parameters':'32, 16, 1024, 0, ide','hdd_02_speed':'ramdisk'}
    cfg['Floppy and CD-ROM drives']['cdrom_01_image_path']=Path(iso['path']).as_posix()
    cfg['Floppy and CD-ROM drives'].pop('fdd_01_fn',None)
    with (VM/'86box.cfg').open('x',encoding='utf-8') as f:cfg.write(f)
    (VM/'86box_global.cfg').write_text('[Emulator]\nconfirm_exit = 0\nconfirm_reset = 1\nconfirm_save = 0\n',encoding='ascii')
    nvr=VM/'nvr';nvr.mkdir()
    prior=WORKSPACE/'vista-486-plan-20261026/ejecuciones/20261128-I486-advanced-first/nvr'
    for p in prior.glob('*'):
        if p.is_file():shutil.copy2(p,nvr/p.name)
    record('trial-prepared.json',{'generated_utc':now(),'vm':str(VM),'emulator':str(EMU/'86Box.exe'),
        'emulator_sha256':digest(EMU/'86Box.exe'),'iso_sha256':iso['sha256'],'blank_target_bytes':size,
        'target_sparse':True,'ram_mib':256,'cpu':'Intel DX4 100 MHz','engine':'interpreter',
        'previous_vm_disks_modified':False,'swap_delivery_image_preserved':True})
    print(json.dumps({'vm':str(VM),'target_sparse':True,'ram_mib':256,'cpu':'DX4 100 MHz'}))

if __name__=='__main__':main()
