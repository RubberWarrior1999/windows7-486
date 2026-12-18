"""Create one empty sparse VM image, never truncate an existing file."""
import ctypes as C
from ctypes import wintypes as W
import hashlib
import json
import msvcrt
from pathlib import Path

ROOT=Path(__file__).resolve().parent
VM=ROOT/'vm/overdrive-256'
SIZE=63*16*41610*512
kernel=C.WinDLL('kernel32',use_last_error=True)
kernel.DeviceIoControl.argtypes=[W.HANDLE,W.DWORD,W.LPVOID,W.DWORD,W.LPVOID,W.DWORD,C.POINTER(W.DWORD),W.LPVOID]
kernel.DeviceIoControl.restype=W.BOOL
kernel.SetFilePointerEx.argtypes=[W.HANDLE,C.c_longlong,C.POINTER(C.c_longlong),W.DWORD]
kernel.SetFilePointerEx.restype=W.BOOL
kernel.SetEndOfFile.argtypes=[W.HANDLE];kernel.SetEndOfFile.restype=W.BOOL

target=VM/'disk.img'
with target.open('xb',buffering=0) as stream:
    handle=W.HANDLE(msvcrt.get_osfhandle(stream.fileno()))
    returned=W.DWORD()
    if not kernel.DeviceIoControl(handle,0x900c4,None,0,None,0,C.byref(returned),None):
        raise C.WinError(C.get_last_error())
    if not kernel.SetFilePointerEx(handle,SIZE,None,0) or not kernel.SetEndOfFile(handle):
        raise C.WinError(C.get_last_error())
with target.open('rb') as stream:
    if any(stream.read(512)): raise AssertionError('Target MBR is not empty')
    stream.seek(SIZE-512)
    if any(stream.read(512)): raise AssertionError('Target end is not empty')
# An A: bootstrap retains GRUB even if Setup replaces the HDD's MBR.
# The embedded GRUB sectors and disk helper remain at their original LBAs.
helper=(VM/'grub2-win7.img').read_bytes()
floppy=helper[:1440*1024]
with (VM/'acpi-boot.img').open('xb') as stream:stream.write(floppy)
report={'disk':str(target),'bytes':SIZE,'sparse':True,'initial_mbr_empty':True,
        'floppy_bootstrap':str(VM/'acpi-boot.img'),
        'floppy_sha256':hashlib.sha256(floppy).hexdigest(),
        'floppy_boot_validated':False,'installation_validated':False}
(ROOT/'target-disk.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report,indent=2))
