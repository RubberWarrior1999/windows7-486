"""Recreate a NEW empty VM using the preserved seed and patched ISO.

Run this from an extracted preservation kit. Existing directories are refused.
This does not repair or reproduce the installed disk's personal state.
"""
import argparse
import configparser
import ctypes as C
from ctypes import wintypes as W
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys

kit=Path(__file__).resolve().parent
sys.path.insert(0,str(kit/'scripts'))
from fat_image import expand_root_image, FatImage

def helper_bytes():
    meta=json.loads((kit/'seed/helper-seed.json').read_text(encoding='utf-8'))
    prefix=(kit/'seed/boot-prefix.bin').read_bytes()
    files=[(item['path'],(kit/'seed/root-files'/item['file']).read_bytes()) for item in meta['files']]
    class Seed:
        partition=meta['partition_offset']
        data=bytearray(prefix)
        def list(self):return ({'path':path} for path,data in files)
        def read(self,path):return next(data for name,data in files if name==path)
    image=Seed()
    expand_root_image(image,256*1024*1024,{'/O7SWAP.TAG':b'WIN7-OVERDRIVE-SWAP-7C795F9B-6FCE-40E2'})
    if hashlib.sha256(image.data).hexdigest()!=meta['clean_helper_sha256']:
        raise ValueError('Reconstructed helper hash mismatch')
    if hashlib.sha256(image.data[:1440*1024]).hexdigest()!=meta['floppy_sha256']:
        raise ValueError('Reconstructed floppy hash mismatch')
    return image.data

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--iso',type=Path)
    parser.add_argument('--new-vm',type=Path)
    parser.add_argument('--verify-seed',action='store_true')
    args=parser.parse_args()
    helper=helper_bytes()
    if args.verify_seed:
        print(json.dumps({'seed_verified':True,'helper_bytes':len(helper),'writes_to_vm':False}))
        return
    if os.name!='nt':raise RuntimeError('Creating the sparse OS image requires Windows')
    if args.iso is None or args.new_vm is None:parser.error('--iso and --new-vm are required')
    iso=args.iso.resolve(strict=True)
    media=json.loads((kit/'seed/media.json').read_text(encoding='utf-8'))
    with iso.open('rb') as source:actual=hashlib.file_digest(source,'sha256').hexdigest()
    if actual!=media['patched_iso_sha256']:raise ValueError('Wrong patched ISO')
    destination=args.new_vm.resolve()
    if destination.exists():raise FileExistsError('A new VM directory is required: '+str(destination))
    if not destination.parent.is_dir():raise ValueError('Parent directory must already exist')
    destination.mkdir()
    with (destination/'grub2-win7-paging.img').open('xb') as out:out.write(helper)
    with (destination/'acpi-boot-paging.img').open('xb') as out:out.write(helper[:1440*1024])
    target=destination/'disk.img'
    import msvcrt
    kernel=C.WinDLL('kernel32',use_last_error=True)
    kernel.DeviceIoControl.argtypes=[W.HANDLE,W.DWORD,W.LPVOID,W.DWORD,W.LPVOID,W.DWORD,C.POINTER(W.DWORD),W.LPVOID]
    kernel.DeviceIoControl.restype=W.BOOL
    kernel.SetFilePointerEx.argtypes=[W.HANDLE,C.c_longlong,C.POINTER(C.c_longlong),W.DWORD]
    kernel.SetFilePointerEx.restype=W.BOOL
    kernel.SetEndOfFile.argtypes=[W.HANDLE];kernel.SetEndOfFile.restype=W.BOOL
    with target.open('xb',buffering=0) as out:
        handle=W.HANDLE(msvcrt.get_osfhandle(out.fileno()));returned=W.DWORD()
        if not kernel.DeviceIoControl(handle,0x900c4,None,0,None,0,C.byref(returned),None):raise C.WinError(C.get_last_error())
        if not kernel.SetFilePointerEx(handle,63*16*41610*512,None,0) or not kernel.SetEndOfFile(handle):raise C.WinError(C.get_last_error())
    cfg=configparser.ConfigParser(interpolation=None)
    cfg.read(kit/'seed/86box.cfg',encoding='utf-8-sig')
    cfg['Floppy and CD-ROM drives']['cdrom_01_image_path']=str(iso)
    with (destination/'86box.cfg').open('x',encoding='utf-8') as out:cfg.write(out)
    (destination/'nvr').mkdir()
    for path in (kit/'seed/nvr').glob('*'):
        shutil.copy2(path,destination/'nvr'/path.name)
    with target.open('rb') as source:
        if any(source.read(16384)):raise ValueError('New target head is not empty')
        source.seek(-16384,2)
        if any(source.read(16384)):raise ValueError('New target tail is not empty')
    print(json.dumps({'new_vm':str(destination),'target_bytes':target.stat().st_size,
                      'target_initially_empty':True,'iso_verified':True,
                      'installation_started':False,'installation_success_guaranteed':False},indent=2))

if __name__=='__main__':main()
