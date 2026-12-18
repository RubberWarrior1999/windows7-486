"""Master and read back the BIOS/ACPI experimental Windows 7 486 DVD."""
from media_common import *
import pycdlib,re,io,logging,posixpath
import argparse

OUTPUT=WORKSPACE/f'Windows7-SP1-x86-486-ACPI-{REVISION}.iso'

def stream_hash(stream):return hashlib.file_digest(stream,'sha256').hexdigest()

def main():
    global OUTPUT
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--content-revision',default=REVISION)
    parser.add_argument('--single-boot-entry',action='store_true',help='Only ACPI entry; avoid the HOT433A BIOS multi-image choice prompt')
    parser.add_argument('--source-date-epoch',type=int,help='Use fixed UTC timestamps and UDF identifiers for reproducible ISO bytes')
    parser.add_argument('--extra-files-manifest',type=Path,help='Hash-pinned additional documentation/source files under the project')
    args=parser.parse_args()
    reproducibility=None
    if args.source_date_epoch is not None:
        from iso_reproducible import configure
        reproducibility=configure(args.source_date_epoch)
    assert re.fullmatch(r'r[2-9][0-9]*',args.content_revision)
    content_revision=args.content_revision
    if args.output:OUTPUT=args.output.resolve()
    state=json.loads((R2/'wim-build.json').read_text());assert state['status']=='final_wims_integrated_verified'
    assert not OUTPUT.exists(),'Refuse to replace an existing ISO'
    plan=json.loads((R2/'media-plan.json').read_text());bootstrap=json.loads((R2/'bootstrap.json').read_text())
    rows=json.loads((R2/'components.json').read_text())['components']
    assert all(digest(v['path'])==v['sha256'] for v in rows.values())
    wims={v['wim']:v for v in state['wims']}
    for w in wims.values():assert digest(w['path'])==w['sha256'] and w['full_verify']=='pass'
    inputs=json.loads((OLD/'source-inventory.json').read_text())
    replacements={'/sources/boot.wim':Path(wims['boot']['path']),'/sources/install.wim':Path(wims['install']['path']),
        '/bootmgr':Path(rows['BOOTMGR']['path']),'/boot/bcd':Path(plan['dvd_bcd']['path']),
        '/sources/winsetup.dll':Path(plan['dvd_winsetup']['path'])}
    files={}
    for path in inputs['files']:
        if path.lower()=='/autounattend.xml':continue
        target=replacements.get(path.lower(),OLD/'work/iso-root'/path.lstrip('/'))
        if not target.exists():raise FileNotFoundError(target)
        files[path]=target
    files['/boot/ACPIBOOT.IMG']=Path(bootstrap['optical_image'])
    ei=MEDIA/'ei.cfg';ei.write_text('[EditionID]\nUltimate\n[Channel]\nRetail\n[VL]\n0\n',encoding='ascii')
    edition_path=next(p for p in files if p.lower()=='/sources/ei.cfg');files[edition_path]=ei
    note=MEDIA/'486-README.TXT'
    note.write_text(f'Windows 7 Ultimate SP1 x86 - 486 experimental {content_revision}\r\n'
        'BIOS / HOT-433A / 486DX with FPU / one CPU / non-PAE.\r\n'
        'Boot the ACPI entry from this DVD on each boot.\r\n'
        'For 256 MiB RAM, attach the separate marked 256 MiB swap helper;\r\n'
        'WinPE can create 96 MiB paging there without partitioning the target.\r\n'
        'Keep the helper inactive and choose the intended large disk in Setup.\r\n'
        'Modified kernel/HAL/loader/NTDLL/CI and guest signature filtering.\r\n'
        'Not Microsoft-signed. Physical hardware and full clean install unvalidated.\r\n',encoding='ascii')
    files['/486-README.TXT']=note
    if args.extra_files_manifest:
        extras=json.loads(args.extra_files_manifest.read_text(encoding='utf-8'))
        for path,row in extras['files'].items():
            assert path.startswith('/') and posixpath.normpath(path)==path and '..' not in path.split('/')
            assert path.casefold() not in {p.casefold() for p in files}
            target=Path(row['path']).resolve();assert target.is_relative_to(ROOT.resolve()) and digest(target)==row['sha256']
            files[path]=target
    out=pycdlib.PyCdlib();out.new(interchange_level=3,joliet=3,udf='2.60',vol_ident='WIN7_486_SP1_'+content_revision.upper())
    aliases={'/':'/'};occupied=set();names={};expected={}
    def alias(path,leaf):
        parent,name=path.rsplit('/',1);parent=parent or '/'
        if leaf and '.' in name:
            stem,extension=name.upper().rsplit('.',1)
            candidate=re.sub('[^A-Z0-9_]','_',stem)+'.'+re.sub('[^A-Z0-9_]','_',extension)
        else:candidate=re.sub('[^A-Z0-9_]','_',name.upper())
        if len(candidate)>30:candidate=candidate[:21]+'_'+sha(name.encode())[:7].upper()
        value=aliases[parent].rstrip('/')+'/'+candidate+(';1' if leaf else '')
        assert value not in occupied,value
        occupied.add(value);return value
    directories=set()
    for path in files:
        parent=posixpath.dirname(path)
        while parent!='/':directories.add(parent);parent=posixpath.dirname(parent)
    for p in sorted(directories,key=lambda p:(p.count('/'),p)):
        aliases[p]=alias(p,False);out.add_directory(iso_path=aliases[p],joliet_path=p,udf_path=p)
    for path,target in sorted(files.items()):
        aliases[path]=alias(path,True);parent,name=path.rsplit('/',1)
        joliet=path if len(name)<=64 else parent+'/'+name[:54]+'_'+sha(name.encode())[:8]
        out.add_file(str(target),iso_path=aliases[path],joliet_path=joliet,udf_path=path)
        names[path]=joliet;expected[path]=digest(target)
    optical='/boot/ACPIBOOT.IMG'
    out.add_eltorito(aliases[optical],bootcatfile='/ACPIBOOT.CAT;1',joliet_bootcatfile='/ACPIBOOT.CAT',
        udf_bootcatfile='/ACPIBOOT.CAT',boot_load_size=1,boot_load_seg=0x7c0,boot_info_table=False,media_name='hdemul')
    direct=next(p for p in files if p.lower()=='/boot/etfsboot.com')
    if not args.single_boot_entry:
        out.add_eltorito(aliases[direct],boot_load_size=(files[direct].stat().st_size+511)//512,boot_info_table=False)
    progress={'last':-20}
    def update(done,total,*args):
        percent=int(done*100/total)
        if percent>=progress['last']+20 or done==total:
            progress['last']=percent;print(json.dumps({'iso_write_percent':percent}),flush=True)
    out.write(str(OUTPUT),blocksize=1024*1024,progress_cb=update);out.close()
    check=pycdlib.PyCdlib();check.open(str(OUTPUT));verified=[]
    for path,target in files.items():
        for kwargs in [{'iso_path':aliases[path]},{'joliet_path':names[path]},{'udf_path':path}]:
            with check.open_file_from_iso(**kwargs) as f:assert stream_hash(f)==expected[path],(path,kwargs)
        verified.append({'path':path,'bytes':target.stat().st_size,'sha256':expected[path],
            'iso9660':aliases[path],'joliet':names[path]})
    extent=check.get_record(iso_path='/ACPIBOOT.CAT;1').extent_location()
    with OUTPUT.open('rb') as f:f.seek(extent*2048);cat=f.read(2048)
    assert cat[30:32]==b'\x55\xaa' and sum(struct.unpack('<16H',cat[:32]))&65535==0
    assert cat[32:34]==b'\x88\x04' and struct.unpack_from('<H',cat,38)[0]==1
    assert struct.unpack_from('<I',cat,40)[0]==check.get_record(iso_path=aliases[optical]).extent_location()
    check.close();hash_value=digest(OUTPUT)
    OUTPUT.with_suffix('.iso.sha256').write_text(hash_value+'  '+OUTPUT.name+'\n',encoding='ascii')
    record('iso.json',{'generated_utc':now(),'status':'iso_mastered_all_files_verified','path':str(OUTPUT),
        'bytes':OUTPUT.stat().st_size,'sha256':hash_value,'verified_files':verified,'namespaces':['ISO9660','Joliet','UDF'],
        'boot_catalog_checksum_valid':True,'boot_catalog_entries':1 if args.single_boot_entry else 2,'default_boot':'BIOS hard disk emulation with ACPI injection',
        'boot_validated':False,'clean_install_validated':False})
    if reproducibility or args.extra_files_manifest:
        iso_record=json.loads((R2/'iso.json').read_text())
        iso_record['reproducibility']=reproducibility
        iso_record['extra_files_manifest_sha256']=digest(args.extra_files_manifest) if args.extra_files_manifest else None
        record('iso.json',iso_record)
    print(json.dumps({'status':'iso_mastered_all_files_verified','path':str(OUTPUT),'bytes':OUTPUT.stat().st_size,
        'sha256':hash_value,'files':len(verified)}),flush=True)

if __name__=='__main__':main()
