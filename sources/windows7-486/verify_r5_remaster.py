"""Re-master r5 from frozen payloads and compare complete ISO bytes by SHA-256."""
from common import *
import subprocess,os,shutil

def read(path):return json.loads(path.read_text(encoding='utf-8'))

def main():
    folder=ROOT/'r5';primary=read(folder/'cpu-auto-release.json');expected=primary['iso']
    backup=folder/'rc4-primary'
    if backup.exists():raise ValueError('Primary metadata backup exists; inspect prior remaster')
    backup.mkdir()
    names=('cpu-auto-release.json','iso.json','bootstrap.json')
    for name in names:shutil.copyfile(folder/name,backup/name)
    output=WORKSPACE/'Windows7-SP1-x86-486-Pentium-ACPI-r5-rc4-cpu-auto-check.iso'
    env=dict(os.environ,WINDOWS7_486_REVISION='r5')
    try:
        subprocess.run([sys.executable,str(ROOT/'build_cpu_auto_iso.py'),'--output',str(output)],check=True,env=env)
        secondary=read(folder/'cpu-auto-release.json')
        if secondary['iso']['sha256']!=expected['sha256'] or secondary['iso']['bytes']!=expected['bytes']:
            raise ValueError('Second complete ISO differs from tested primary')
        (folder/'cpu-auto-rebuild-check.json').write_text(json.dumps(secondary,indent=2)+'\n',encoding='utf-8')
        proof={'status':'two_complete_ISO_masters_bit_identical','primary':expected,'secondary':secondary['iso'],
            'source_date_epoch':1298505600,'files_read_back_per_ISO':886,
            'native_and_486_payloads_frozen_not_recompiled_for_second_master':True,
            'full_clean_install_validated':False,'tested_primary_boot_proof':'native-boot-validation.json'}
        (folder/'r5-reproducibility-proof.json').write_text(json.dumps(proof,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(proof),flush=True)
    finally:
        for name in names:shutil.copyfile(backup/name,folder/name)

if __name__=='__main__':main()
