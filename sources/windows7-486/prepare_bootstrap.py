"""Create an optional-swap WinPE launcher and a separate marked FAT helper."""
from media_common import *
import shutil

def main():
    source=OLD/'odboot.c';text=source.read_text(encoding='utf-8')
    assert text.count('if(!found)fail(')==1
    old='if(!found)fail(L"The marked ACPI auxiliary volume was not found. Setup was not started.",ERROR_PATH_NOT_FOUND);'
    assert old in text
    text=text.replace(old,'if(!found)goto launch_setup;')
    text=text.replace('attempt<30','attempt<5')
    text=text.replace('WIN7-OVERDRIVE-SWAP-7C795F9B-6FCE-40E2','WIN7-486-SWAP-7C795F9B-6FCE-40E2')
    text=text.replace('logline("Pagefile created; starting original DVD welcome launcher");',
        'launch_setup:\n    logline("Starting original DVD welcome launcher; optional paging stage finished");')
    (R2/'486boot.c').write_text(text,encoding='utf-8')
    root='/mnt/c/Users/user/Downloads/windows7-486/r2'
    script=f'''#!/bin/bash
set -euo pipefail
task_root={root}
task_cross=/mnt/c/Users/user/Downloads/vista-overdrive-acpi/clean-lfh-20261007/cross/root
export LD_LIBRARY_PATH=/mnt/c/Users/user/Downloads/vista-overdrive-acpi/tools/root/usr/lib/x86_64-linux-gnu
"$task_cross/usr/lib/gcc/i686-w64-mingw32/13-win32/cc1" -quiet -Os -march=i486 -mno-sse -mno-sse2 -mno-mmx -ffreestanding -fno-builtin -fno-stack-protector -fno-asynchronous-unwind-tables -I "$task_cross/usr/share/mingw-w64/include" -I "$task_cross/usr/lib/gcc/i686-w64-mingw32/13-win32/include" "$task_root/486boot.c" -o "$task_root/486boot.s"
/mnt/c/Users/user/Downloads/windows7-overdrive-acpi/tools/cross/usr/bin/i686-w64-mingw32-as "$task_root/486boot.s" -o "$task_root/486boot.o"
/mnt/c/Users/user/Downloads/windows7-overdrive-acpi/tools/cross/usr/bin/i686-w64-mingw32-ld --subsystem windows:6.0 --entry '_entry@0' --disable-auto-import -L "$task_cross/usr/i686-w64-mingw32/lib" "$task_root/486boot.o" -lkernel32 -luser32 -o "$task_root/bin/486boot.exe"
'''
    (R2/'build-bootstrap.sh').write_text(script,encoding='utf-8',newline='\n')
    (R2/'winpeshl.ini').write_text('[LaunchApp]\nAppPath = %SYSTEMROOT%\\System32\\486boot.exe\n',encoding='ascii')
    sys.path.insert(0,str(OLD));from fat_image import FatImage,expand_root_image
    original=WORKSPACE/'vista-overdrive-acpi/clean-lfh-20261007/full-control-vm/grub2-vista.img'
    image=FatImage(original)
    roots={r['path']:image.read(r['path']) for r in image.list()}
    assert not any(p.lower().endswith('bootmgr') for p in roots)
    config=roots['/G2VISTA'].decode('ascii').replace('original Vista DVD','Windows 7 486 experimental DVD')
    image.replace('/G2VISTA',config.encode('ascii'))
    menu=b'''timeout 5
default 0
fallback 1
title Start installed Windows 7 486
find --ignore-floppies --ignore-cd --set-root /BOOTMGR
chainloader /BOOTMGR
boot
title Install Windows 7 486 SP1 - experimental
cdrom --init
map --hook
root (cd0)
chainloader /BOOTMGR
boot
'''
    image.replace('/MENU.LST',menu)
    optical=MEDIA/'ACPIBOOT.IMG';optical.write_bytes(image.data)
    expand_root_image(image,256*1024*1024,{'/O7SWAP.TAG':b'WIN7-486-SWAP-7C795F9B-6FCE-40E2'})
    image.data[446]=0 # auxiliary remains inactive; Setup should boot the target disk
    helper=WORKSPACE/'Windows7-486-swap-256MB.img'
    if helper.exists():assert helper.read_bytes()==bytes(image.data)
    else:image.save_new(helper)
    check=FatImage(helper);assert check.read('/O7SWAP.TAG')==b'WIN7-486-SWAP-7C795F9B-6FCE-40E2'
    for p in ['/FADT','/DSDT','/IORW','/GRLDR']:assert check.read(p)==roots[p]
    record('bootstrap.json',{'generated_utc':now(),'source':str(original),'source_sha256':digest(original),
        'optical_image':str(optical),'optical_sha256':digest(optical),'helper':str(helper),
        'helper_sha256':digest(helper),'helper_bytes':helper.stat().st_size,'helper_partition_active':False,
        'pagefile_mib':96,'paging_optional_if_helper_absent':True,'original_target_not_partitioned_or_formatted_by_launcher':True,
        'grub_menu':menu.decode(),'config':config,'source_c_sha256':digest(source)})
    print(json.dumps({'optical_bytes':optical.stat().st_size,'optional_swap_helper':str(helper)}))

if __name__=='__main__':main()
