"""Rebuild the frozen r3 or r4 payload into a NEW workspace and ISO.

Default: reuse the SHA-256-verified, already integrated WIMs which completed
Setup stage one. --reintegrate-wims rebuilds WIM containers from their original
sources and frozen operations. Original Windows media/tools remain prerequisites.
"""
from pathlib import Path
import argparse,hashlib,json,os,re,subprocess,sys,shutil

ROOT=Path(__file__).resolve().parent
def digest(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--build-revision',default='r90')
    p.add_argument('--source-revision',choices=['r3','r4'],default='r3')
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--reintegrate-wims',action='store_true')
    p.add_argument('--verify-only',action='store_true')
    a=p.parse_args();assert re.fullmatch(r'r[2-9][0-9]*',a.build_revision)
    assert a.build_revision not in ['r2','r3','r4']
    source=ROOT/a.source_revision;work=ROOT/a.build_revision;output=a.output.resolve()
    assert not work.exists(),'Build workspace must be new'
    assert not output.exists(),'Output ISO must be new'
    assert output.parent.is_dir()
    iso=read(source/'iso.json')
    frozen_hashes={'r3':'1f80eafc851b58fe5f225c5f63823389a8a1f5bb493442072febd37b4347a939',
        'r4':'e2f189c1ee9a62ff13f2464474a49cc555f03ada394365445c5ffa1547d1f2b1'}
    assert iso['sha256']==frozen_hashes[a.source_revision]
    assert digest(iso['path'])==iso['sha256']
    components=read(source/'components.json')['components'];plan=read(source/'media-plan.json')
    wims=read(source/'wim-build.json');assert wims['status']=='final_wims_integrated_verified'
    bootstrap=read(source/'bootstrap.json');inputs=read(ROOT.parent/'windows7-overdrive-acpi/source-inventory.json')
    checked={}
    def check(path,expected):
        path=Path(path).resolve()
        if path in checked:assert checked[path]==expected;return
        assert digest(path)==expected,str(path);checked[path]=expected
    for row in components.values():check(row['path'],row['sha256'])
    for row in wims['wims']:check(row['path'],row['sha256'])
    for key in ['dvd_bcd','dvd_winsetup']:check(plan[key]['path'],plan[key]['sha256'])
    check(bootstrap['optical_image'],bootstrap['optical_sha256'])
    if a.reintegrate_wims:
        for image in plan['images']:
            for operation in image['operations']:check(operation['source'],operation['sha256'])
        for row in read(source/'source-wims.json')['wims']:check(row['path'],row['sha256'])
    print(json.dumps({'verified_inputs':len(checked),'mode':'reintegrate' if a.reintegrate_wims else 'frozen_wims','verify_only':a.verify_only}),flush=True)
    if a.verify_only:return
    work.mkdir();(work/'bin').mkdir()
    for name in ['components.json','media-plan.json','bootstrap.json','admission-tests.json']:
        shutil.copyfile(source/name,work/name)
    if a.reintegrate_wims:
        for name in ['486boot.c','build-bootstrap.sh','winpeshl.ini']:shutil.copyfile(source/name,work/name)
        shutil.copyfile(source/'bin/486boot.exe',work/'bin/486boot.exe')
    else:shutil.copyfile(source/'wim-build.json',work/'wim-build.json')
    env=dict(os.environ,WINDOWS7_486_REVISION=a.build_revision)
    def run(script,*args):subprocess.run([sys.executable,str(ROOT/script),*args],env=env,cwd=ROOT.parent,check=True)
    if a.reintegrate_wims:run('build_wims.py')
    catalog_args=['--single-boot-entry'] if iso.get('boot_catalog_entries')==1 else []
    run('master_iso.py','--output',str(output),'--content-revision',a.source_revision,*catalog_args)
    new=read(work/'iso.json');old_files={r['path']:(r['bytes'],r['sha256']) for r in iso['verified_files']}
    new_files={r['path']:(r['bytes'],r['sha256']) for r in new['verified_files']}
    assert old_files.keys()==new_files.keys()
    assert new['boot_catalog_entries']==iso.get('boot_catalog_entries',2)
    container_paths={'/sources/boot.wim','/sources/install.wim'} if a.reintegrate_wims else set()
    assert all(old_files[path]==new_files[path] for path in old_files if path.lower() not in container_paths)
    result={'status':'pass','mode':'reintegrate' if a.reintegrate_wims else 'frozen_wims',
        'frozen_revision':a.source_revision,'source_iso_sha256':iso['sha256'],'output':str(output),
        'output_sha256':new['sha256'],'payload_files':len(new_files),
        'every_payload_file_identical_to_source':not a.reintegrate_wims,
        'wim_paths_and_preserved_files_verified':True,'byte_identical_iso_required':False,
        'boot_catalog_entries':new['boot_catalog_entries'],
        'note':'New ISO/WIM creation timestamps may change container hashes; source revision is preserved.'}
    if a.source_revision=='r3':result['every_payload_file_identical_to_r3']=not a.reintegrate_wims
    (work/'first-stage-rebuild-check.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result),flush=True)

if __name__=='__main__':main()
