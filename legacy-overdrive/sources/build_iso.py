"""Rebuild a BIOS DVD with real ISO9660/Joliet/UDF trees and patched WIMs."""
import hashlib
import io
import json
import sys
import argparse
import re
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'tools/python'))
import pycdlib


def stream_hash(stream):
    digest=hashlib.sha256()
    while block:=stream.read(1024*1024):digest.update(block)
    return digest.hexdigest()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--winpe-only',action='store_true')
    parser.add_argument('--paging',action='store_true')
    parser.add_argument('--paging-standard',action='store_true')
    parser.add_argument('--winlogon-timeout',action='store_true',
                        help='Build the current candidate with verified persistent Winlogon timeout patch')
    parser.add_argument('--output',type=Path,help='Explicit new ISO destination; existing files are refused')
    args=parser.parse_args()
    if args.winlogon_timeout:args.paging_standard=True
    if args.paging_standard:args.paging=True
    if args.paging and args.winpe_only:raise ValueError('Paging trial requires the full install source')
    if not args.winpe_only:
        log=(ROOT/'work/build-wims.log').read_text(encoding='utf-8',errors='replace')
        required='"/mnt/c/Users/user/Downloads/windows7-overdrive-acpi/work/patched/install.wim" was successfully verified.'
        if required not in log:
            raise ValueError('Patched install.wim has not passed full verification')
    report=json.loads((ROOT/'source-inventory.json').read_text())
    source=None
    if Path(report['source_iso']).exists():
        source=pycdlib.PyCdlib(); source.open(report['source_iso'])
    integration=None
    if args.winlogon_timeout:
        integration=json.loads((ROOT/'work/winlogon-integration/wim-integration.json').read_text())
        signature=json.loads((ROOT/'work/winlogon-integration/signed-validation.json').read_text())
        if not integration['completed'] or not signature['all_passed']:
            raise ValueError('Winlogon integration/signature validation is incomplete')
        if integration['patched_sha256']!=signature['signed_sha256']:
            raise ValueError('Winlogon signature/integration hash mismatch')
        for relative in ('work/patched/install.wim','work/paging-standard/boot.wim'):
            row=next(r for r in integration['images'] if r['image']==relative)
            with (ROOT/relative).open('rb') as f:actual=hashlib.file_digest(f,'sha256').hexdigest()
            if not row['wim_verified'] or actual!=row['wim_sha256']:
                raise ValueError('WIM changed after verification: '+relative)
    elif (ROOT/'work/winlogon-integration/wim-integration.json').exists():
        raise ValueError('Cached WIMs may include the timeout patch; use --winlogon-timeout')
    destination=ROOT/('windows7-overdrive-winlogon-timeout-candidate.iso' if args.winlogon_timeout else
                     'windows7-overdrive-paging-standard-test.iso' if args.paging_standard else
                     'windows7-overdrive-paging-test.iso' if args.paging else
                     'windows7-overdrive-winpe-test.iso' if args.winpe_only else 'windows7-overdrive-test.iso')
    if args.output:destination=args.output.resolve()
    if not destination.parent.is_dir():raise ValueError('ISO output parent directory does not exist')
    if destination.exists(): raise FileExistsError(destination)
    tree=ROOT/'work/iso-root'; tree.mkdir(parents=True,exist_ok=True)
    replacements={
      '/sources/boot.wim':ROOT/'work/patched/boot.wim',
      '/sources/install.wim':ROOT/'work/patched/install.wim',
      '/sources/winsetup.dll':ROOT/'work/patched/dvd/winsetup.dll',
      '/boot/bcd':ROOT/'work/patched/boot/bcd'}
    if args.paging:
        variant='paging-standard' if args.paging_standard else 'paging'
        paging_log=(ROOT/f'work/{variant}-build.log').read_text(encoding='utf-8',errors='replace')
        if f'work/{variant}/boot.wim" was successfully verified.' not in paging_log:
            raise ValueError('Paging WinPE image has not passed verification')
        replacements['/sources/boot.wim']=ROOT/f'work/{variant}/boot.wim'
    if args.winpe_only:replacements.pop('/sources/install.wim')
    files={}
    for path in report['files']:
        if path.lower()=='/autounattend.xml': continue
        if args.winpe_only and path.lower()=='/sources/install.wim':continue
        if path.lower() in replacements:
            files[path]=replacements[path.lower()]
            continue
        target=tree/path.lstrip('/')
        target.parent.mkdir(parents=True,exist_ok=True)
        if source:
            source.get_file_from_iso(str(target),udf_path=path)
        elif not target.exists():
            raise FileNotFoundError('Missing source ISO and cached file: '+str(target))
        files[path]=target
    # The exported install.wim contains only Ultimate, now index 1.
    ei=tree/'sources/ei.cfg'
    ei.parent.mkdir(exist_ok=True)
    ei.write_text('[EditionID]\nUltimate\n[Channel]\nRetail\n[VL]\n0\n',encoding='ascii')
    files['/sources/ei.cfg']=ei
    output=pycdlib.PyCdlib()
    output.new(interchange_level=3,joliet=3,udf='2.60',vol_ident='WIN7_OVERDRIVE')
    aliases={'/':'/'}
    occupied=set()
    def alias(path,is_file):
        parent,name=path.rsplit('/',1)
        parent=parent or '/'
        if is_file and '.' in name:
            stem,extension=name.upper().rsplit('.',1)
            candidate=re.sub('[^A-Z0-9_]','_',stem)+'.'+re.sub('[^A-Z0-9_]','_',extension)
        else:
            candidate=re.sub('[^A-Z0-9_]','_',name.upper())
        if len(candidate)>30:
            candidate=candidate[:21]+'_'+hashlib.sha256(name.encode()).hexdigest()[:7].upper()
        result=aliases[parent].rstrip('/')+'/'+candidate+(';1' if is_file else '')
        if result in occupied: raise ValueError('ISO alias collision: '+result)
        occupied.add(result)
        return result
    directories=set()
    for path in files:
        parent=Path(path).parent.as_posix()
        while parent!='/':
            directories.add(parent)
            parent=Path(parent).parent.as_posix()
    for path in sorted(directories,key=lambda p:(p.count('/'),p)):
        aliases[path]=alias(path,False)
        output.add_directory(iso_path=aliases[path],joliet_path=path,udf_path=path)
    for path,target in sorted(files.items()):
        aliases[path]=alias(path,True)
        parent,name=path.rsplit('/',1)
        joliet_path=path if len(name)<=64 else parent+'/'+name[:54]+'_'+hashlib.sha256(name.encode()).hexdigest()[:8]
        output.add_file(str(target),iso_path=aliases[path],joliet_path=joliet_path,udf_path=path)
    boot_path=next(p for p in files if p.lower()=='/boot/etfsboot.com')
    output.add_eltorito(aliases[boot_path],bootcatfile='/BOOT.CAT;1',
                       joliet_bootcatfile='/boot.cat',udf_bootcatfile='/boot.cat',
                       boot_load_size=8,boot_info_table=False)
    output.write(str(destination))
    output.close()
    if source:source.close()
    check=pycdlib.PyCdlib();check.open(str(destination))
    checks={}
    for path,target in replacements.items():
        with target.open('rb') as f: expected=hashlib.file_digest(f,'sha256').hexdigest()
        with check.open_file_from_iso(udf_path=path) as stream:actual=stream_hash(stream)
        if actual!=expected: raise AssertionError(path)
        checks[path]=actual
    buffer=io.BytesIO();check.get_file_from_iso_fp(buffer,iso_path='/BOOTMGR;1')
    if hashlib.sha256(buffer.getvalue()).hexdigest()!=hashlib.sha256((ROOT/'work/source/bootmgr').read_bytes()).hexdigest():
        raise AssertionError('ISO9660 BOOTMGR differs')
    check.close()
    with destination.open('rb') as f: digest=hashlib.file_digest(f,'sha256').hexdigest()
    result={'iso':str(destination),'bytes':destination.stat().st_size,'sha256':digest,
            'verified_embedded_files':checks,'original_bootmgr_preserved':True,
            'source_autounattend_disabled':True,'edition':'Ultimate',
            'installation_source_present':not args.winpe_only,
            'native_installation_validated':False}
    if integration:
        result.update(winlogon_timeout_ms=600000,winlogon_sha256=integration['patched_sha256'],
                      clean_installation_validated=False,installed_vm_disk_updated=False)
    (ROOT/('iso-winlogon-timeout-build.json' if args.winlogon_timeout else
           'iso-paging-standard-build.json' if args.paging_standard else 'iso-paging-build.json' if args.paging else
           'winpe-iso-build.json' if args.winpe_only else 'iso-build.json')).write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
