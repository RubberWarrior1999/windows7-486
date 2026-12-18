"""Diagnostic DX4 CD with the benchmark driver; never a release installer."""
from media_common import *
from wim_read import Wim
from guest_hive import Hive
import shutil,pycdlib,io,configparser,uuid

def main():
    assert REVISION=='r6' and R2==ROOT/'r6'
    full='--full-detour' in sys.argv
    folder=R2/('benchmark-full' if full else 'benchmark');meta=json.loads((folder/'driver.json').read_text());tests=json.loads((folder/'harness-tests.json').read_text())
    assert tests['status']=='pass' and tests['driver_sha256']==meta['sha256']
    driver=folder/'w7casbench.sys';assert digest(driver)==meta['sha256']
    release=json.loads((R2/'direct-driver-release.json').read_text());assert release['revision']=='r6 RC2'
    state=json.loads((R2/'wim-build.json').read_text());boot=next(w for w in state['wims'] if w['wim']=='boot')
    assert digest(boot['path'])==boot['sha256']
    wim=folder/'bench-boot.wim';output=folder/'W7-r6-CAS-benchmark-DX4.iso'
    if wim.exists() or output.exists():raise ValueError('Diagnostic media already exists')
    stage=ROOT/'r4/hives'/('r6-benchmark-full' if full else 'r6-benchmark');stage.mkdir(exist_ok=True)
    original=stage/'SYSTEM-input';target=stage/'SYSTEM-bench'
    with Wim(boot['path']) as source:original.write_bytes(source.read(source.image(2),'Windows/System32/config/SYSTEM'))
    with Hive(original) as hive:
        current=struct.unpack('<I',hive.get('Select','Current')[1])[0];key=f'ControlSet{current:03d}\\Services\\W7CasBench'
        for name,value in {'Type':1,'Start':0,'ErrorControl':1}.items():hive.put(key,name,4,struct.pack('<I',value))
        hive.put(key,'Group',1,'Base\0'.encode('utf-16le'))
        hive.put(key,'ImagePath',2,'\\SystemRoot\\System32\\drivers\\w7casbench.sys\0'.encode('utf-16le'))
        hive.save(target)
    shutil.copyfile(boot['path'],wim)
    script=f'add "{driver.as_posix()}" "/Windows/System32/drivers/w7casbench.sys"\nadd "{target.as_posix()}" "/Windows/System32/config/SYSTEM"\n'
    command(['update',wim,2,'--check','--no-acls','--threads=2'],'benchmark-wim-update',script)
    command(['optimize',wim,'--check','--threads=2'],'benchmark-wim-optimize');command(['verify',wim],'benchmark-wim-verify')
    with Wim(wim) as source:
        handle=source.image(2)
        assert sha(source.read(handle,'Windows/System32/drivers/w7casbench.sys'))==meta['sha256']
        assert sha(source.read(handle,'Windows/System32/config/SYSTEM'))==digest(target)
    # Copy only BIOS boot files from the full, read-back verified installer.
    manifest=json.loads((R2/'iso.json').read_text());source=pycdlib.PyCdlib();source.open(release['iso']['path'])
    selected=[r for r in manifest['verified_files'] if r['path'].lower() in {'/bootmgr','/boot/bcd','/sources/boot.wim','/boot/acpiboot.img','/boot/boot.sdi'} or r['path'].lower().startswith('/boot/fonts/')]
    iso=pycdlib.PyCdlib();iso.new(interchange_level=3,joliet=3,udf='2.60',vol_ident='W7_CAS_BENCH')
    dirs=set()
    for row in selected:
        parent=Path(row['path']).parent.as_posix()
        while parent!='/':dirs.add(parent);parent=Path(parent).parent.as_posix()
    for path in sorted(dirs,key=lambda v:(v.count('/'),v)):iso.add_directory(iso_path=path.upper(),joliet_path=path,udf_path=path)
    streams=[];expected={}
    for row in selected:
        path=row['path'];stream=io.BytesIO()
        if path.lower()=='/sources/boot.wim':stream.write(wim.read_bytes())
        else:
            source.get_file_from_iso_fp(stream,iso_path=row['iso9660']);assert sha(stream.getvalue())==row['sha256']
        data=stream.getvalue();expected[path]=sha(data);stream.seek(0);streams.append(stream)
        iso.add_fp(stream,len(data),iso_path=path.upper()+';1',joliet_path=path,udf_path=path)
    optical=next(p for p in expected if p.lower()=='/boot/acpiboot.img')
    iso.add_eltorito(optical.upper()+';1',bootcatfile='/ACPIBOOT.CAT;1',joliet_bootcatfile='/ACPIBOOT.CAT',udf_bootcatfile='/ACPIBOOT.CAT',boot_load_size=1,boot_load_seg=0x7c0,media_name='hdemul')
    iso.write(str(output));iso.close();source.close()
    check=pycdlib.PyCdlib();check.open(str(output))
    for path,digest_expected in expected.items():
        for kwargs in ({'iso_path':path.upper()+';1'},{'joliet_path':path},{'udf_path':path}):
            with check.open_file_from_iso(**kwargs) as stream:assert hashlib.file_digest(stream,'sha256').hexdigest()==digest_expected
    check.close()
    config=configparser.ConfigParser(interpolation=None);config.read(R2/'vm/86box.cfg',encoding='utf-8-sig')
    config['General']['uuid']=str(uuid.uuid4());config['Machine'].update(cpu_family='idx4',cpu_speed='100000000',cpu_multi='3',cpu_use_dynarec='0')
    config['Floppy and CD-ROM drives']['cdrom_01_image_path']=str(output)
    config['Hard disks']={'hdd_01_fn':'swap.img','hdd_01_ide_channel':'0:1','hdd_01_parameters':'32, 16, 1024, 0, ide','hdd_01_speed':'ramdisk'}
    vm=folder/'vm';vm.mkdir(exist_ok=False)
    with (vm/'86box.cfg').open('x',encoding='utf-8') as stream:config.write(stream)
    shutil.copytree(WORKSPACE/'vista-486-plan-20261026/ejecuciones/20261128-I486-advanced-first/nvr',vm/'nvr')
    shutil.copyfile(WORKSPACE/'Windows7-486-swap-256MB.img',vm/'swap.img')
    (vm/'86box_global.cfg').write_text('[Emulator]\nconfirm_exit = 0\nconfirm_reset = 1\nconfirm_save = 0\n',encoding='ascii')
    old=json.loads((R2/'trial-prepared.json').read_text())
    prepared={'vm':str(vm),'emulator':old['emulator'],'emulator_sha256':old['emulator_sha256'],'cpu':'DX4 100 MHz CAS '+('full ' if full else '')+'benchmark','derived_from_r3_first_stage':False,
        'current_installed_os_disk_connected':False,'only_disk':'new disposable paging helper','iso':{'path':str(output),'bytes':output.stat().st_size,'sha256':digest(output)}}
    (folder/'trial-prepared.json').write_text(json.dumps(prepared,indent=2)+'\n')
    for name in ('components.json','bootstrap.json'):shutil.copyfile(R2/name,folder/name)
    result={'purpose':'kernel microbenchmark only; not an installer','driver':meta['sha256'],'wim':{'path':str(wim),'sha256':digest(wim)},'iso':prepared['iso'],
        'original_installer_modified':False,'current_VM_modified':False,'original_system_hive':digest(original),'benchmark_system_hive':digest(target),'selected_files':expected}
    (folder/'media.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({'iso':prepared['iso'],'current_VM_modified':False}))

if __name__=='__main__':main()
