"""Point the stopped isolated DX4 probe at r6 RC2; preserve RC1 evidence."""
from media_common import *
import configparser

def main():
    assert REVISION=='r6'
    release=json.loads((R2/'direct-driver-release.json').read_text());assert release['revision']=='r6 RC2'
    assert digest(release['iso']['path'])==release['iso']['sha256']
    previous=json.loads((R2/'trial-process.json').read_text());exited=json.loads((R2/'trial-exit.json').read_text())
    assert previous['pid']==exited['pid'] and exited['exit_code']==0
    # launch_trial additionally verifies this exact process has really exited.
    vm=R2/'vm';cfg=configparser.ConfigParser(interpolation=None);cfg.read(vm/'86box.cfg',encoding='utf-8-sig')
    assert cfg['Machine']['cpu_family']=='idx4'
    disks=cfg['Hard disks'];assert disks['hdd_01_fn']=='swap.img' and not any(k.startswith('hdd_02_') for k in disks)
    cfg['Floppy and CD-ROM drives']['cdrom_01_image_path']=release['iso']['path']
    with (vm/'86box.cfg').open('w',encoding='utf-8') as f:cfg.write(f)
    prepared=json.loads((R2/'trial-prepared.json').read_text());prepared['iso']=release['iso'];prepared['candidate']='r6 RC2';record('trial-prepared.json',prepared)
    print(json.dumps({'vm':str(vm),'iso':release['iso']['path'],'existing_user_disk_connected':False}))

if __name__=='__main__':main()
