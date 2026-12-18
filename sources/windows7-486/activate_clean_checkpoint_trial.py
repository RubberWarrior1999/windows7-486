"""Swap to the prepared checkpoint COPY only after a verified clean guest shutdown.

The repaired working disk and its configuration/NVR are preserved for restoration.
The immutable original checkpoint is never opened for writing.
"""
from media_common import *
import shutil,configparser
import ctypes as C
from ctypes import wintypes as W

def main():
    assert REVISION=='r4'
    process=json.loads((R2/'trial-process.json').read_text())
    assert json.loads((R2/'trial-stopped.json').read_text())['pid']==process['pid']
    api=C.WinDLL('kernel32',use_last_error=True)
    api.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];api.OpenProcess.restype=W.HANDLE
    api.GetExitCodeProcess.argtypes=[W.HANDLE,C.POINTER(W.DWORD)];api.CloseHandle.argtypes=[W.HANDLE]
    handle=api.OpenProcess(0x1000,False,process['pid'])
    if handle:
        code=W.DWORD();assert api.GetExitCodeProcess(handle,C.byref(code));api.CloseHandle(handle)
        assert code.value!=259,'VM process is still running'
    else:assert C.get_last_error()==87
    shutdown=json.loads((R2/'current-vm-clean-shutdown.json').read_text())
    assert shutdown['pid']==process['pid'] and shutdown['guest_shutdown_observed']
    desktop=json.loads((R2/'current-vm-desktop-validated.json').read_text())
    assert desktop['pid']==process['pid'] and desktop['desktop_ui_observed']
    assert json.loads((R2/'clean-checkpoint-applied.json').read_text())['independent_read_only_verification_passed']
    scan=json.loads((R2/'temp-cluster-owners-clean-checkpoint-1428164-prepared.json').read_text())
    assert scan['overlap_ranges_count']==scan['referenced_cluster_marked_free_count']==0
    vm=R2/'vm';working=vm/'disk.img';trial=R2/'clean-checkpoint-test/disk.img'
    preserved=R2/'current-working-preserved';backup=preserved/'disk.img'
    for p in [working,trial,backup]:assert p.resolve().is_relative_to(R2.resolve())
    assert working.resolve()==(ROOT/'r4/vm/disk.img').resolve()
    assert trial.resolve()==(ROOT/'r4/clean-checkpoint-test/disk.img').resolve()
    assert working.stat().st_size==trial.stat().st_size==21474754560
    assert not preserved.exists();preserved.mkdir()
    for name in ['86box.cfg','86box_global.cfg']:
        if (vm/name).exists():shutil.copyfile(vm/name,preserved/name)
    if (vm/'nvr').exists():shutil.copytree(vm/'nvr',preserved/'nvr')
    for name in ['trial-prepared.json','trial-process.json','trial-stopped.json','runtime-component-override.json']:
        shutil.copyfile(R2/name,preserved/name)
    config=configparser.ConfigParser(interpolation=None);config.read(vm/'86box.cfg',encoding='utf-8-sig')
    assert config['Machine']['cpu_family'] in ['idx4','am5x86','i486dx2']
    assert config['Machine']['cpu_use_dynarec']=='0' and config['Machine']['mem_size']=='262144'
    assert config['Hard disks']['hdd_01_fn']=='disk.img' and config['Hard disks']['hdd_02_fn']=='swap.img'
    reproducible=R2/'rc4-reproducibility-proof.json'
    iso=(json.loads(reproducible.read_text())['primary'] if reproducible.exists()
         else json.loads((R2/'rc4-build-check.json').read_text())['iso'])
    assert digest(iso['path'])==iso['sha256']
    old=(working.stat().st_size,working.stat().st_mtime_ns);moved_working=False;moved_trial=False
    try:
        working.rename(backup);moved_working=True
        assert old==(backup.stat().st_size,backup.stat().st_mtime_ns)
        trial.rename(working);moved_trial=True
        config['Floppy and CD-ROM drives']['cdrom_01_image_path']=Path(iso['path']).as_posix()
        with (vm/'86box.cfg').open('w',encoding='utf-8') as f:config.write(f)
        prep=json.loads((R2/'trial-prepared.json').read_text())
        family=config['Machine']['cpu_family'];speed=int(config['Machine']['cpu_speed'])//1000000
        cpu_name={'idx4':'Intel DX4','am5x86':'AMD Am5x86','i486dx2':'Intel i486DX2'}[family]
        prep.update(cpu=cpu_name+f' {speed} MHz',
            active_source='COPY of preserved second-phase checkpoint',current_working_disk_preserved=str(backup))
        (R2/'trial-prepared.json').write_text(json.dumps(prep,indent=2)+'\n',encoding='utf-8')
    except BaseException:
        if moved_trial:working.rename(trial)
        if moved_working:backup.rename(working)
        shutil.copyfile(preserved/'86box.cfg',vm/'86box.cfg')
        shutil.copyfile(preserved/'trial-prepared.json',R2/'trial-prepared.json')
        raise
    result={'utc':now(),'current_working_disk_preserved':str(backup),'current_working_disk_sha256':digest(backup),
        'active_test_disk':str(working),'prepared_copy_sha256':digest(working),
        'original_checkpoint_unchanged':True,'current_user_credentials_not_injected_into_test':True,
        'config_and_nvr_preserved':True,'cd_iso':iso['path'],'test_runtime_started':False,'prior_pid':process['pid']}
    record('clean-checkpoint-activated.json',result);print(json.dumps(result),flush=True)

if __name__=='__main__':main()
