"""Small read-back-verified CD to isolate pre-kernel native boot failures.

Identical BOOTNAT/BCD/boot.wim/bootstrap bytes to r5; omits install images.
Not an installation ISO. Used only to distinguish file placement from payload.
"""
from media_common import *
import pycdlib,io,argparse,copy

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--default-bcd-path',action='store_true');parser.add_argument('--permissive-bcd',action='store_true');args=parser.parse_args()
    if args.permissive_bcd:args.default_bcd_path=True
    release=json.loads((R2/'cpu-auto-release.json').read_text());source_iso=Path(release['iso']['path'])
    suffix='permissive-bcd' if args.permissive_bcd else 'default-bcd' if args.default_bcd_path else ''
    source=pycdlib.PyCdlib();source.open(str(source_iso));output=R2/('native-boot-control'+('-'+suffix if suffix else '')+'.iso')
    if output.exists():raise ValueError('Control ISO exists')
    iso=pycdlib.PyCdlib();iso.new(interchange_level=3,joliet=3,udf='2.60',vol_ident='W7_R5_CONTROL')
    manifest=json.loads((R2/'iso.json').read_text());selected=[]
    permissive_path=None
    if args.permissive_bcd:
        from guest_hive import Hive
        permissive_path=ROOT/'r4/hives/r5-native/DVD-BCD-permissive'
        with Hive(ROOT/'r4/hives/r5-native/DVD-BCD') as hive:
            before=hive.snapshot()
            for guid,obj in before.items():
                kind=int.from_bytes(obj['type'][1],'little')
                if kind in (0x10100002,0x10200003,0x20200003):
                    hive.put('Objects\\'+guid+'\\Elements\\16000048','Element',3,b'\1')
                    if kind!=0x10100002:hive.put('Objects\\'+guid+'\\Elements\\26000010','Element',3,b'\0')
            hive.save(permissive_path)
    for row in manifest['verified_files']:
        path=row['path'];lower=path.lower()
        if lower in {'/bootnat','/natv/bcd','/nativex/boot.wim','/boot/acpiboot.img','/boot/boot.sdi'} or lower.startswith('/boot/fonts/'):
            row=copy.deepcopy(row)
            if args.default_bcd_path and lower=='/natv/bcd':row['path']='/boot/bcd'
            if args.permissive_bcd and lower=='/natv/bcd':
                row['local_source']=str(permissive_path);row['sha256']=digest(permissive_path);row['bytes']=permissive_path.stat().st_size
            if args.default_bcd_path and lower=='/bootnat':
                row['local_source']=str(R2/'native/BOOTMGR');row['sha256']=digest(row['local_source']);row['bytes']=Path(row['local_source']).stat().st_size
            selected.append(row)
    directories=set()
    for row in selected:
        p=Path(row['path']).parent.as_posix()
        while p!='/':directories.add(p);p=Path(p).parent.as_posix()
    for path in sorted(directories,key=lambda x:(x.count('/'),x)):
        iso.add_directory(iso_path=path.upper(),joliet_path=path,udf_path=path)
    aliases={};streams=[]
    for row in selected:
        stream=io.BytesIO()
        if row.get('local_source'):stream.write(Path(row['local_source']).read_bytes())
        else:source.get_file_from_iso_fp(stream,iso_path=row['iso9660'])
        if sha(stream.getvalue())!=row['sha256']:raise ValueError('Control payload mismatch')
        stream.seek(0);streams.append(stream);alias=row['path'].upper()+';1';aliases[row['path']]=alias
        iso.add_fp(stream,row['bytes'],iso_path=alias,joliet_path=row['path'],udf_path=row['path'])
    optical=next(path for path in aliases if path.lower()=='/boot/acpiboot.img')
    iso.add_eltorito(aliases[optical],bootcatfile='/ACPIBOOT.CAT;1',joliet_bootcatfile='/ACPIBOOT.CAT',udf_bootcatfile='/ACPIBOOT.CAT',
        boot_load_size=1,boot_load_seg=0x7c0,boot_info_table=False,media_name='hdemul')
    iso.write(str(output));iso.close();source.close()
    check=pycdlib.PyCdlib();check.open(str(output));offsets=[]
    for row in selected:
        for kwargs in ({'iso_path':aliases[row['path']]},{'joliet_path':row['path']},{'udf_path':row['path']}):
            with check.open_file_from_iso(**kwargs) as stream:
                if hashlib.file_digest(stream,'sha256').hexdigest()!=row['sha256']:raise ValueError('Control ISO readback mismatch')
        offsets.append({'path':row['path'],'offset':check.get_record(iso_path=aliases[row['path']]).extent_location()*2048})
    check.close()
    result={'purpose':'diagnostic small CD; not an installer','path':str(output),'bytes':output.stat().st_size,'sha256':digest(output),
        'same_boot_wim_hash_as_full_iso':True,'native_BCD_unchanged':not args.permissive_bcd,'default_BCD_lookup_path':args.default_bcd_path,
        'loader_nointegritychecks_enabled':args.permissive_bcd,'no_kernel_CI_hook_added':True,
        'all_selected_files_read_back':True,'file_offsets':offsets,'full_install_wim_included':False}
    record('native-boot-control'+('-'+suffix if suffix else '')+'.json',result);print(json.dumps(result))

if __name__=='__main__':main()
