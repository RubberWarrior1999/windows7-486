"""Master r5 with automatic CPU selection and separate native/486 payloads."""
from media_common import *
from cpu_route import build_router, ROUTES
from grub_cpu_selector import patch_grub
import copy,shutil,argparse

def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))

def main():
    if REVISION!='r5':raise ValueError('Select revision r5')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=WORKSPACE/'Windows7-SP1-x86-486-Pentium-ACPI-r5-cpu-auto.iso')
    args=parser.parse_args();output=args.output.resolve()
    if output.exists():raise ValueError('Refuse to overwrite existing ISO')
    native=read(ROOT/'r5/native/native-profile.json')
    install=next(w for w in native['wims'] if w['wim']=='install')
    registry_report=R2/'native-installer-registry-check.json'
    if not registry_report.exists() or read(registry_report)['source_wim_sha256']!=install['sha256']:
        extract=ROOT/'r4/repro-registry-checks'/('r5-native-'+install['sha256'][:12])
        subprocess.run([sys.executable,str(ROOT/'verify_installer_registry.py'),'--wim',install['path'],
            '--extract-dir',str(extract),'--report',str(registry_report)],check=True)
        checked=read(registry_report);checked['source']='/NATIVEX/install.wim index 1; r5 native CPU profile'
        registry_report.write_text(json.dumps(checked,indent=2)+'\n',encoding='utf-8')
    verified_registry=read(registry_report)
    if len(verified_registry['required_registry_values'])!=8 or len(verified_registry['service_dlls'])!=5 or verified_registry['precreated_regular_accounts']:
        raise ValueError('Native installer registry invariant failed')
    tests=read(ROOT/'r5/selector-native-tests.json')
    if tests['status']!='pass' or tests['native_hal_sha256']!=native['hal']['sha256']:raise ValueError('Matching native tests required')
    router,labels=build_router()
    if sha(router)!=tests['router_sha256']:raise ValueError('Matching selector tests required')
    router_path=R2/'CPUROUTE';router_path.write_bytes(router)
    for name in ('components.json','media-plan.json','wim-build.json'):
        state=read(ROOT/'r96'/name);(R2/name).write_text(json.dumps(state,indent=2)+'\n',encoding='utf-8')
    sys.path.insert(0,str(OLD));from fat_image import FatImage
    bootstrap=read(ROOT/'r96/bootstrap.json');origin=Path(bootstrap['optical_image'])
    if digest(origin)!=bootstrap['optical_sha256']:raise ValueError('Original bootstrap changed')
    fat=FatImage(origin)
    menu=b'''timeout 5
default 0
title Automatic start or install - CPU profile selection
errorcheck off
find --ignore-floppies --ignore-cd --set-root /BOOTMGR && chainloader /BOOTMGR && boot
errorcheck on
cdrom --init
map --hook
root (cd0)
checkrange 2:6 checktype && chainloader /BOOTNAT && boot
checkrange 1 checktype && chainloader /BOOTMGR && boot
title Install Windows 7 - automatic CPU profile
cdrom --init
map --hook
root (cd0)
checkrange 2:6 checktype && chainloader /BOOTNAT && boot
checkrange 1 checktype && chainloader /BOOTMGR && boot
title Start an installed Windows only
find --ignore-floppies --ignore-cd --set-root /BOOTMGR
chainloader /BOOTMGR
boot
'''
    fat.replace('/MENU.LST',menu)
    patched_grub,grub_report=patch_grub(fat.read('/GRLDR'));fat.replace('/GRLDR',patched_grub)
    optical=R2/'ACPIBOOT.IMG';optical.write_bytes(fat.data)
    if FatImage(optical).read('/MENU.LST')!=menu:raise ValueError('Bootstrap menu readback mismatch')
    for entry in FatImage(origin).list():
        if entry['path'] not in ('/MENU.LST','/GRLDR') and FatImage(optical).read(entry['path'])!=FatImage(origin).read(entry['path']):
            raise ValueError('Unintended bootstrap file change')
    bootstrap.update(optical_image=str(optical),optical_sha256=digest(optical),grub_menu=menu.decode())
    (R2/'bootstrap.json').write_text(json.dumps(bootstrap,indent=2)+'\n',encoding='utf-8')
    note=R2/'CPU-PROFILES.TXT'
    note.write_text('''Windows 7 SP1 x86 r5 - automatic CPU installation profiles

No CPUID or family <=4: frozen RC4/CAS4 486 payloads.
Family >=5: original kernel, NTDLL and CI, with native CPU instructions and
native timing routines. No 486 feature mask, CAS software worker or synthetic
100 MHz clock is installed in that profile.

Intel GenuineIntel family5/model3 is P24T OverDrive, independent of stepping.
It has a separate CPU classification. Its five HAL PM-port reads use a bounded
PIT calibration of the native TSC, instead of an 83 MHz-only scale. Other
family >=5 models delegate those reads to the original HAL port routine.
The CPUID model does not identify the motherboard or provide clock MHz.

The native profile still needs the user-authorized platform fallback:
minimal loader signature filters for its HAL, the low-RAM Setup helper and
the extended Winlogon timeout. It is not a stock, unmodified Windows image.
Original kernel and CI files are retained; no WIN7_486_CI_OFF marker is added.
The modified bootmgr requires its boot-library NoIntegrityChecks option.
Effective kernel CI state is recorded separately: the WinPE control showed
g_CiEnabled=0 even with the original kernel/CI, so enforcement is not claimed.

This bootstrap's ACPI injection is HOT-433A-specific. It is not a universal
motherboard detector or a hardware ACPI implementation. A normal Pentium CPU
on another board still requires that board's valid platform/ACPI support.

The CPU is selected before Setup; each profile uses its own boot/install WIM.
The native WinPE launcher explicitly uses /installfrom for NATIVEX/install.wim.
Changing CPU later does not rewrite an installed Windows into the other profile.
Use another empty disk for a fresh test; keep the existing working disk intact.

Component/device-model tests and WIM/ISO readback are recorded separately from
real boot/installation validation. Do not infer a successful fresh install from
the checksum or this automatic selector. The original NTFS corruption remains
under investigation.
''',encoding='utf-8')
    marker=R2/'W7NAT.TAG';marker.write_text('WINDOWS7-NATIVE-PROFILE-R5\n',encoding='ascii')
    paths={'/BOOTNAT':Path(native['dvd_bootmgr']['path']),'/Natv/BCD':Path(native['dvd_bcd']),
        '/NATIVEX/boot.wim':next(Path(w['path']) for w in native['wims'] if w['wim']=='boot'),
        '/NATIVEX/install.wim':next(Path(w['path']) for w in native['wims'] if w['wim']=='install'),
        '/CPUROUTE':router_path,'/W7NAT.TAG':marker,'/CPU-PROFILES.TXT':note}
    extras={'files':{path:{'path':str(source),'sha256':digest(source)} for path,source in paths.items()}}
    extra_manifest=R2/'cpu-extra-files.json';extra_manifest.write_text(json.dumps(extras,indent=2)+'\n',encoding='utf-8')
    subprocess.run([sys.executable,str(ROOT/'master_iso.py'),'--output',str(output),'--content-revision','r5',
        '--single-boot-entry','--source-date-epoch','1298505600','--extra-files-manifest',str(extra_manifest)],check=True)
    iso=read(R2/'iso.json');legacy=read(ROOT/'r96/iso.json')
    old_files={row['path'].casefold():row for row in legacy['verified_files']}
    new_files={row['path'].casefold():row for row in iso['verified_files']}
    changed=[path for path,row in old_files.items() if new_files[path]['sha256']!=row['sha256']]
    if set(changed)!={'/boot/acpiboot.img','/486-readme.txt'}:raise ValueError('Unexpected legacy payload change: '+str(changed))
    tag=re.search(r'-(rc[0-9]+)-cpu-auto',output.name,re.I)
    report={'candidate':'r5 '+(tag[1].upper()+' ' if tag else '')+'CPU-auto','iso':{k:iso[k] for k in ('path','bytes','sha256')},
        'native_profile':'native/native-profile.json','routes':ROUTES,'router_sha256':sha(router),
        'router_labels':labels,'grub_selector':grub_report,'native_hal_sha256':native['hal']['sha256'],'legacy_Windows_payloads_unchanged':True,
        'changed_legacy_iso_files':changed,'all_iso_files_read_back':True,'native_boot_validated':False,
        'overdrive_boot_validated':False,'clean_install_validated':False,'current_installed_vm_modified':False,
        'selector_scope':'new installation from this DVD; not dynamic replacement of an existing installed OS'}
    (R2/'cpu-auto-release.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report),flush=True)

if __name__=='__main__':main()
