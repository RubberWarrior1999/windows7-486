"""Restore the preserved repaired VM after stopping the separate checkpoint test."""
from media_common import *
import shutil,ctypes as C
from ctypes import wintypes as W

def main():
    assert REVISION=='r4'
    proof=json.loads((R2/'trial-process.json').read_text())
    assert json.loads((R2/'trial-stopped.json').read_text())['pid']==proof['pid']
    api=C.WinDLL('kernel32',use_last_error=True)
    api.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];api.OpenProcess.restype=W.HANDLE
    api.GetExitCodeProcess.argtypes=[W.HANDLE,C.POINTER(W.DWORD)];api.CloseHandle.argtypes=[W.HANDLE]
    handle=api.OpenProcess(0x1000,False,proof['pid'])
    if handle:
        code=W.DWORD();assert api.GetExitCodeProcess(handle,C.byref(code));api.CloseHandle(handle)
        assert code.value!=259
    else:assert C.get_last_error()==87
    activated=json.loads((R2/'clean-checkpoint-activated.json').read_text())
    vm=R2/'vm';preserved=R2/'current-working-preserved'
    backup=preserved/'disk.img';active=vm/'disk.img';test=R2/'clean-checkpoint-test/disk-after-native-test.img'
    for path in [backup,active,test]:assert path.resolve().is_relative_to(R2.resolve())
    assert active.resolve()==(ROOT/'r4/vm/disk.img').resolve()
    assert not test.exists() and active.stat().st_size==backup.stat().st_size==21474754560
    assert digest(backup)==activated['current_working_disk_sha256']
    test_config=R2/'clean-checkpoint-test/86box-after-test.cfg';assert not test_config.exists()
    shutil.copyfile(vm/'86box.cfg',test_config)
    active.rename(test)
    try:backup.rename(active)
    except BaseException:test.rename(active);raise
    for name in ['86box.cfg','86box_global.cfg']:
        if (preserved/name).exists():shutil.copyfile(preserved/name,vm/name)
    if (preserved/'nvr').exists():shutil.copytree(preserved/'nvr',vm/'nvr',dirs_exist_ok=True)
    for name in ['trial-prepared.json','trial-process.json','trial-stopped.json','runtime-component-override.json']:
        shutil.copyfile(preserved/name,R2/name)
    record('repaired-working-vm-restored.json',{'utc':now(),'working_disk':str(active),
        'working_disk_sha256':activated['current_working_disk_sha256'],'preserved_test_result':str(test),
        'original_checkpoint_unchanged':True,'working_config_and_nvr_restored':True,'vm_not_yet_relaunched':True})
    print(json.dumps({'working_vm_restored':True,'test_result_preserved':str(test)}),flush=True)

if __name__=='__main__':main()
