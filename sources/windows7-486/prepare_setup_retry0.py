"""Prepare a single private SYSTEM-hive change to retry interrupted Setup.

Windeploy launches Setup for completion values 0, 1 and 2, and skips it for 3.
The internal interrupted-run guard in Setup is a separate question: changing
1 to 0 is an experimental retry, not a proven correction of that guard.
No host registry access and no write to the VM disk in this script.
"""
from media_common import *
from guest_hive import Hive
import ctypes as C,shutil
from ctypes import wintypes as W

KEY='Setup\\Status\\ChildCompletion';VALUE='setup.exe'

def logical_snapshot(hive):
    api=hive.api;api.OREnumValue.argtypes=[W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD),C.POINTER(W.DWORD),C.c_void_p,C.POINTER(W.DWORD)]
    api.OREnumValue.restype=W.DWORD
    name_buffer=C.create_unicode_buffer(65536);data_buffer=C.create_string_buffer(1024*1024)
    pending=[''];keys=set();values={}
    while pending:
        path=pending.pop();assert path not in keys and len(keys)<100000;keys.add(path)
        pending.extend((path+'\\' if path else '')+name for name in hive.children(path))
        handle=W.HANDLE() if path else hive.h
        if path:hive.check(api.OROpenKey(hive.h,path,C.byref(handle)))
        try:
            for index in range(10000):
                length=W.DWORD(len(name_buffer));kind=W.DWORD();size=W.DWORD(len(data_buffer))
                status=api.OREnumValue(handle,index,name_buffer,C.byref(length),C.byref(kind),data_buffer,C.byref(size))
                if status==259:break
                hive.check(status);assert length.value<len(name_buffer) and size.value<=len(data_buffer)
                name=C.wstring_at(C.addressof(name_buffer),length.value);data=C.string_at(data_buffer,size.value)
                values[(path,name)]=(kind.value,len(data),sha(data))
            else:raise ValueError('Too many values in one key')
        finally:
            if path:hive.check(api.ORCloseKey(handle))
    return keys,values

def main():
    assert REVISION=='r4'
    assert json.loads((R2/'trial-stopped.json').read_text())['pid']==json.loads((R2/'trial-process.json').read_text())['pid']
    assert json.loads((R2/'setup-child-retry-tests.json').read_text())['status']=='pass'
    data=json.loads((R2/'installed-readback/readback.json').read_text())
    row=next(f for p in data['partitions'] for f in p['files'] if f['guest_path']=='/Windows/System32/config/SYSTEM' and f['exit_code']==0)
    source=R2/'installed-readback'/row['saved'];assert digest(source)==row['sha256']
    backup=R2/'hives/SYSTEM-before-child-retry0';target=R2/'hives/SYSTEM-child-retry0'
    assert not target.exists()
    if backup.exists():assert digest(backup)==row['sha256']
    else:shutil.copyfile(source,backup)
    with Hive(backup) as hive:
        assert hive.get(KEY,VALUE)==(4,struct.pack('<I',1))
        before_keys,before=logical_snapshot(hive)
        hive.put(KEY,VALUE,4,struct.pack('<I',0));hive.save(target)
    with Hive(target) as hive:
        after_keys,after=logical_snapshot(hive);assert hive.get(KEY,VALUE)==(4,bytes(4))
    assert before_keys==after_keys and before.keys()==after.keys()
    changed=[key for key in before if before[key]!=after[key]];assert changed==[(KEY,VALUE)]
    record('setup-child-retry0.json',{'generated_utc':now(),'guest_only':True,'backup':str(backup),'backup_sha256':digest(backup),
        'replacement':str(target),'replacement_sha256':digest(target),'keys_checked':len(before_keys),'values_checked':len(before),
        'only_logical_value_changed':KEY+'\\'+VALUE,'before':1,'after':0,'completion_success_value_3_not_written':True,
        'native_setup_retry_requested':True,'retry_outcome_validated':False,
        'offreg_enum_source':'https://learn.microsoft.com/en-us/windows/win32/devnotes/orenumvalue'})
    record('offline-setup-retry0-plan.json',{'generated_utc':now(),'disk':str(R2/'vm/disk.img'),'source':str(target),
        'expected_old_sha256':digest(backup),'sha256':digest(target),'guest_path':'/Windows/System32/config/SYSTEM','partition':1})
    print(json.dumps({'private_hive_ready':True,'keys_verified':len(before_keys),'values_verified':len(before),'only_change':'ChildCompletion setup.exe 1 -> 0'}),flush=True)

if __name__=='__main__':main()
