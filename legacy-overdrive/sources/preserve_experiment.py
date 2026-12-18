"""Create a small preservation archive, never copying or changing live VM disks.

No deletion, VM launch, pause, disk repair or target-disk content read occurs.
The immutable 128 MiB helper is read to extract a reproducible compact seed.
"""
from pathlib import Path
import ctypes as C
from ctypes import wintypes as W
import hashlib
import importlib.util
import json
import shutil
import sys
import zipfile
from datetime import datetime
from fat_image import FatImage

ROOT=Path(__file__).resolve().parent
VISTA=ROOT.parent/'vista-overdrive-acpi'
OUT=ROOT/'documentation-windows7-20261021'
KIT=OUT/'kit'
ARCHIVE=OUT/'WINDOWS7-RECONSTRUCTION-KIT-20261021.zip'
VM=ROOT/'vm/overdrive-256'
ISO=ROOT/'windows7-overdrive-paging-standard-test.iso'

def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def write_json(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')

def copy(source,relative):
    target=KIT/relative
    target.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(source,target)

def allocated(path):
    kernel=C.WinDLL('kernel32',use_last_error=True)
    kernel.GetCompressedFileSizeW.argtypes=[W.LPCWSTR,C.POINTER(W.DWORD)]
    kernel.GetCompressedFileSizeW.restype=W.DWORD
    upper=W.DWORD();C.set_last_error(0)
    lower=kernel.GetCompressedFileSizeW(str(path),C.byref(upper))
    if lower==0xffffffff and C.get_last_error():raise C.WinError(C.get_last_error())
    return (upper.value<<32)|lower

def main():
    if ARCHIVE.exists():raise FileExistsError('Preservation archive already exists; use a new dated snapshot')
    KIT.mkdir(parents=True,exist_ok=True)
    expected=json.loads((ROOT/'iso-paging-standard-build.json').read_text())
    actual=digest(ISO)
    if actual!=expected['sha256']:raise ValueError('Retained patched ISO does not match its verified build')
    write_json(KIT/'seed/media.json',{'patched_iso_name':ISO.name,'patched_iso_bytes':ISO.stat().st_size,'patched_iso_sha256':actual,
        'original_iso_name':'Win7_Ult_SP1_English_x32.iso','original_iso_sha256':'e2c009a66d63a742941f5087acae1aa438dcbe87010bddd53884b1af6b22c940'})
    pristine=FatImage(VM/'grub2-win7.img')
    seed=KIT/'seed';(seed/'root-files').mkdir(parents=True,exist_ok=True)
    (seed/'boot-prefix.bin').write_bytes(pristine.data[:pristine.partition+512])
    files=[]
    for entry in pristine.list():
        relative=entry['path'].removeprefix('/')
        if '/' in relative:raise ValueError('Unexpected directory in clean helper')
        (seed/'root-files'/relative).write_bytes(pristine.read(entry['path']))
        files.append({'path':entry['path'],'file':relative})
    previous=json.loads((ROOT/'paging-helper.json').read_text())
    write_json(seed/'helper-seed.json',{'partition_offset':pristine.partition,'files':files,
        'clean_helper_sha256':previous['sha256'],'floppy_sha256':previous['floppy_sha256'],
        'source_128mib_sha256':hashlib.sha256(pristine.data).hexdigest(),
        'description':'Untouched helper seed, before Setup changed MBR/VBR or wrote BOOTMGR/pagefiles'})
    del pristine
    copy(VM/'86box.cfg','seed/86box.cfg')
    for source in (VM/'nvr').glob('*'):
        if source.is_file() and source.stat().st_size<=1024*1024:copy(source,'seed/nvr/'+source.name)
    copy(ROOT/'restore_preserved_vm.py','restore_preserved_vm.py')
    copy(ROOT/'Launch-VM.ps1','Launch-VM.ps1')
    # Original scripts preserve exact historical paths; see documentation before rebuilding.
    for source in ROOT.iterdir():
        if source.is_file() and source.suffix.lower() in ('.py','.sh','.ps1','.c','.cfg'):
            copy(source,'scripts/'+source.name)
        elif source.is_file() and source.suffix.lower() in ('.json','.md','.txt'):
            copy(source,'reports/'+source.name)
    for name in ('DOCUMENTATION-ES-20261021.md','DOCUMENTATION-EN-20261021.md'):
        copy(ROOT/name,name)
        shutil.copy2(ROOT/name,OUT/name)
    # Selected historical logs; no WIMs, ISOs, OS disks, private signing keys or full RAM dumps.
    evidence_dirs=[ROOT/'runs',ROOT/'work/night-20261021',ROOT/'work/cbs-20261021-125047',
                   ROOT/'work/cbs-20261021-134729']
    for parent in evidence_dirs:
        if not parent.exists():continue
        for source in parent.rglob('*'):
            if source.is_file() and source.stat().st_size<=16*1024*1024 and source.suffix.lower() in ('.log','.json','.txt','.md','.xml'):
                copy(source,'evidence/'+source.relative_to(ROOT).as_posix())
    bcd=ROOT/'work/night-20261021'
    if bcd.exists():
        for source in bcd.rglob('*'):
            if source.is_file() and source.name.lower()=='bcd' and source.stat().st_size<1024*1024:
                copy(source,'evidence/'+source.relative_to(ROOT).as_posix())
    # Small exact modified outputs, including signed HAL; do not archive private signing keys.
    for relative in ('halacpi-tsc.dll','halacpi-tsc-unsigned.dll','odboot.exe','dvd/winsetup.dll','boot2/winsetup.dll','dvd/bcd'):
        source=ROOT/'work/patched'/relative
        if source.is_file():copy(source,'components/'+relative)
    for source in (ROOT/'work/patched').rglob('*'):
        if source.is_file() and source.suffix.lower() in ('.txt','.json','.log','.xml','.ini') and source.stat().st_size<=2*1024*1024:
            copy(source,'evidence/'+source.relative_to(ROOT).as_posix())
    for source in (ROOT/'work').glob('*.log'):
        if source.stat().st_size<=16*1024*1024:copy(source,'evidence/work/'+source.name)
    old_docs=VISTA/'documentation-first-vista-20261007'
    if old_docs.exists():
        for source in old_docs.rglob('*'):
            if source.is_file() and source.suffix.lower() in ('.md','.json','.txt','.py','.ps1') and source.stat().st_size<=4*1024*1024:
                copy(source,'previous-vista/'+source.relative_to(old_docs).as_posix())
    tool_roots=[ROOT/'tools',VISTA/'tools/packages',VISTA/'clean-lfh-20261007/cross',VISTA/'tools/root/usr/bin']
    tool_inventory=[]
    for parent in tool_roots:
        if parent.exists():
            for source in parent.rglob('*'):
                try:
                    if source.is_file():tool_inventory.append({'path':str(source),'bytes':source.stat().st_size})
                except OSError as error:
                    # WSL symlinks may be unreadable through the Windows API.
                    tool_inventory.append({'path':str(source),'metadata_unavailable':str(error)})
    write_json(KIT/'BUILD-DEPENDENCIES-INVENTORY.json',{'included_as_binaries':False,'files':tool_inventory})
    # Only file metadata is queried for live images. Allocated size is a snapshot, not a deletion promise.
    inventory=[]
    candidates=list(ROOT.glob('*.iso'))+[ROOT.parent/'Win7_Ult_SP1_English_x32.iso',VM/'disk.img',VM/'grub2-win7-paging.img']
    candidates+=list((ROOT/'work').rglob('*.wim'))
    for source in candidates:
        if source.is_file():inventory.append({'path':str(source),'logical_bytes':source.stat().st_size,'allocated_bytes':allocated(source),'deleted':False})
    write_json(KIT/'SPACE-INVENTORY.json',{'captured':datetime.now().astimezone().isoformat(),'files':inventory,'live_disk_contents_hashed_or_copied':False})
    # Import the preserved script itself, exercising the actual archived seed layout.
    spec=importlib.util.spec_from_file_location('preserved_restore',KIT/'restore_preserved_vm.py')
    restored=importlib.util.module_from_spec(spec);spec.loader.exec_module(restored)
    data=restored.helper_bytes()
    write_json(KIT/'SEED-VERIFICATION.json',{'verified':True,'helper_bytes':len(data),'helper_sha256':hashlib.sha256(data).hexdigest(),
        'floppy_sha256':hashlib.sha256(data[:1440*1024]).hexdigest(),'new_vm_created':False,'live_vm_changed':False})
    del data
    readme='''Keep this ZIP AND windows7-overdrive-paging-standard-test.iso. / Conservar este ZIP Y la ISO actual.
Read DOCUMENTATION-ES-20261021.md or DOCUMENTATION-EN-20261021.md first.
Status: provisional; OOBE processes observed, first desktop and unattended clean installation NOT validated.
Estado: provisional; OOBE ejecutandose, primer escritorio e instalacion limpia desatendida NO validados.
The ISO is experimental and is NOT validated for bare metal. / ISO experimental, NO validada en hardware real.
Extract all files. Python >=3.11: python restore_preserved_vm.py --verify-seed
Fresh attempt: python restore_preserved_vm.py --iso "PATH/current.iso" --new-vm "PATH/new-directory"
Then: powershell -File Launch-VM.ps1 -VmPath "PATH/new-directory"
No deletion has been performed. Existing accounts/files are NOT restored by this kit.
No se borro ningun archivo. El kit NO recupera las cuentas o archivos del disco instalado.
BUILD-DEPENDENCIES-INVENTORY.json lists historical build tools NOT included as binaries.
MANIFEST-SHA256.json covers archive entries except itself. Archive SHA256 is provided separately.
'''
    (KIT/'READ-ME-FIRST.txt').write_text(readme,encoding='utf-8')
    # Include full existing emulator directly in ZIP: no second 238 MB staging copy.
    entries=[(source,source.relative_to(KIT).as_posix()) for source in KIT.rglob('*') if source.is_file() and '__pycache__' not in source.parts]
    emulator=VISTA/'emulator-86box60-idefix'
    entries += [(source,'emulator/'+source.relative_to(emulator).as_posix()) for source in emulator.rglob('*') if source.is_file()]
    names=[name for source,name in entries]
    if len(set(names))!=len(names):raise ValueError('Duplicate archive entry')
    manifest={name:{'bytes':source.stat().st_size,'sha256':digest(source)} for source,name in sorted(entries,key=lambda pair:pair[1])}
    write_json(KIT/'MANIFEST-SHA256.json',manifest)
    entries.append((KIT/'MANIFEST-SHA256.json','MANIFEST-SHA256.json'))
    with zipfile.ZipFile(ARCHIVE,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for source,name in entries:archive.write(source,name)
    # Validate each entry's size and digest; reading also validates its CRC.
    with zipfile.ZipFile(ARCHIVE) as archive:
        if len(archive.infolist())!=len(entries):raise ValueError('Archive entry count mismatch')
        for name,meta in manifest.items():
            with archive.open(name) as stream:
                value=hashlib.file_digest(stream,'sha256').hexdigest()
            if archive.getinfo(name).file_size!=meta['bytes'] or value!=meta['sha256']:raise ValueError('Archive verification failed: '+name)
        if json.loads(archive.read('MANIFEST-SHA256.json'))!=manifest:raise ValueError('Manifest readback mismatch')
    report={'archive':str(ARCHIVE),'archive_bytes':ARCHIVE.stat().st_size,'archive_sha256':digest(ARCHIVE),
        'entries_verified':len(entries),'all_entry_hashes_and_crc_verified':True,'clean_helper_seed_verified':True,
        'retained_iso_hash_verified':actual,'live_os_disk_read_or_copied':False,'files_deleted':False,
        'status':'provisional; OOBE executing; first desktop and unattended clean install unvalidated'}
    write_json(OUT/'PRESERVATION-VERIFIED.json',report)
    (OUT/(ARCHIVE.name+'.sha256')).write_text(report['archive_sha256']+'  '+ARCHIVE.name+'\n',encoding='ascii')
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
