"""Second r6 master from frozen WIMs; preserve metadata of the tested primary."""
from media_common import *
import shutil

def main():
    assert REVISION=='r6'
    release=json.loads((R2/'direct-driver-release.json').read_text());primary=release['iso']
    assert digest(primary['path'])==primary['sha256']
    output=WORKSPACE/'Windows7-SP1-x86-486-Pentium-ACPI-r6-rc2-direct-drivers-check.iso'
    if output.exists():raise ValueError('Second master already exists')
    metadata=(R2/'iso.json').read_bytes();backup=R2/'rc2-primary';backup.mkdir(exist_ok=False)
    (backup/'iso.json').write_bytes(metadata)
    try:
        subprocess.run([sys.executable,str(ROOT/'master_iso.py'),'--output',str(output),'--content-revision','r6',
            '--single-boot-entry','--source-date-epoch','1298505600','--extra-files-manifest',str(R2/'cpu-extra-files.json')],check=True)
        second=json.loads((R2/'iso.json').read_text())
        (R2/'rc2-secondary-iso.json').write_bytes((R2/'iso.json').read_bytes())
        if second['bytes']!=primary['bytes'] or second['sha256']!=primary['sha256']:raise ValueError('ISO masters differ')
        record('r6-reproducibility-proof.json',{'status':'two_complete_ISO_masters_bit_identical','primary':primary,
            'secondary':{k:second[k] for k in ('path','bytes','sha256')},'source_date_epoch':1298505600,
            'files_read_back_per_ISO':len(second['verified_files']),'payloads_frozen_not_recompiled_for_second_master':True,
            'clean_install_validated':False})
        print(json.dumps({'status':'pass','sha256':primary['sha256']}))
    finally:(R2/'iso.json').write_bytes(metadata)

if __name__=='__main__':main()
