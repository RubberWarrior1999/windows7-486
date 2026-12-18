"""Native Windows: preserve original helper and stage a separate installed-OS trial.

No NTFS write, original BCD/config change, ISO change, or Windows credential edit.
The installed OS disk is attached only to the new trial VM for its normal boot.
"""
from pathlib import Path
import argparse,configparser,datetime,hashlib,json,os,shutil,subprocess,uuid
from fat_image import FatImage
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'work/no-testmode-installed'
ORIGINAL=ROOT/'vm/overdrive-256';VM=ROOT/'vm/no-testmode-installed'
def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def stopped():
    assert os.name=='nt'
    result=subprocess.run(['tasklist.exe','/FI','IMAGENAME eq 86Box.exe','/FO','CSV','/NH'],capture_output=True,check=True)
    assert b'86box.exe' not in result.stdout.lower(),'Stop the isolated emulator before staging the installed trial'
def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['extract','build']);args=p.parse_args();stopped()
    if args.mode=='extract':
        assert not OUT.exists();OUT.mkdir()
        helper=ORIGINAL/'grub2-win7-paging.img';fat=FatImage(helper);bcd=fat.read('/Boot/BCD')
        assert hashlib.sha256(bcd).hexdigest()=='4516cbae3f5bb45356a7020c64e2368e4047ac2ca972f7a0c818e5a5b27bddba'
        (OUT/'BCD-original').write_bytes(bcd)
        cfg=ORIGINAL/'86box.cfg';disk=ORIGINAL/'disk.img'
        report={'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'trial_guid':'{'+str(uuid.uuid4())+'}','original_config_sha256':sha(cfg),
            'original_helper_sha256':sha(helper),'original_bcd_sha256':hashlib.sha256(bcd).hexdigest(),
            'os_disk_bytes':disk.stat().st_size,'os_disk_mtime_ns':disk.stat().st_mtime_ns,
            'installed_disk_written':False,'emulator_stopped':True}
        (OUT/'preflight.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2));return
    pre=json.loads((OUT/'preflight.json').read_text());bcd=json.loads((OUT/'bcd-preparation.json').read_text())
    assert sha(ORIGINAL/'86box.cfg')==pre['original_config_sha256']
    assert sha(ORIGINAL/'grub2-win7-paging.img')==pre['original_helper_sha256']
    assert sha(OUT/'BCD-trial')==bcd['output_sha256']
    assert sha(OUT/'installed-winload.exe')=='1a516bc932b16ae132cc8a59791abd28b3b343f94b522e2491409dc689c4c8d4'
    assert not VM.exists();VM.mkdir()
    # mtools operates only on this new copy. Windows performs the copy so host NTFS
    # image I/O does not repeat the earlier WSL writeback issue on the OS image.
    shutil.copyfile(ORIGINAL/'grub2-win7-paging.img',VM/'grub2-win7-paging.img')
    cfg=configparser.ConfigParser(interpolation=None);cfg.read(ORIGINAL/'86box.cfg',encoding='utf-8-sig')
    cfg['General']['uuid']=str(uuid.uuid4())
    cfg['Hard disks']['hdd_02_fn']=str((ORIGINAL/'disk.img').resolve())
    cfg['Floppy and CD-ROM drives']['fdd_01_fn']=str((ORIGINAL/'acpi-boot-paging.img').resolve())
    with (VM/'86box.cfg').open('x',encoding='utf-8') as stream:cfg.write(stream)
    (VM/'nvr').mkdir()
    for source in (ORIGINAL/'nvr').glob('*'):
        if source.is_file():shutil.copy2(source,VM/'nvr'/source.name)
    report={'prepared_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'vm':str(VM),
        'shares_original_os_disk_for_normal_boot':True,'os_disk':str(ORIGINAL/'disk.img'),
        'os_disk_written_by_preparation':False,'original_config_unchanged':True,'original_helper_unchanged':True,
        'trial_bcd_ready':True,'trial_helper_not_yet_patched':True,'testsigning':False,
        'original_winload_untouched':True,'alternate_loader_on_helper':True,'candidate_iso_modified':False}
    (OUT/'vm-preparation.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
if __name__=='__main__':main()
