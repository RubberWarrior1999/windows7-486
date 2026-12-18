import datetime
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent
inventory=json.loads((ROOT/'source-inventory.json').read_text(encoding='utf-8'))
source_log=(ROOT/'work/source-install-verification.log').read_text(encoding='utf-8',errors='replace')
build_log=(ROOT/'work/build-wims.log').read_text(encoding='utf-8',errors='replace')
runtime=json.loads((ROOT/'clean-install-runtime.json').read_text(encoding='utf-8-sig'))
previous=json.loads((ROOT/'implementation-status.json').read_text(encoding='utf-8-sig'))
report={
 'updated_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
 'target':{'cpu':'Pentium OverDrive 83 MHz','board':'Shuttle HOT-433A','ram_mb':256,
           'emulator':'86Box 6.0 build 9001, private UMC IDE correction','dynarec':False},
 'source_iso':{'filename':Path(inventory['source_iso']).name,'sha256':inventory['sha256'],
     'original_install_wim_verified':'was successfully verified.' in source_log},
 'rejected_first_iso':{'filename':'windows7-ultimate-sp1-x32-esp.iso',
    'sha256':'4a558659301f39b30807742b78c43ac163cd0bf7a75b32e6a13983e176dae4e0',
    'install_wim_sha256':'183cc0e4853418d52351e324d802de381ac7973819a920134f201f24a3a68005',
    'independent_extraction_tools':['pycdlib 1.22.0','PowerISO 9.4'],
    'independent_extractions_identical':True,
    'original_wim_integrity_check_passed':False,
    'failed_resource':{'path':'/Program Files/Common Files/microsoft shared/ink/hwruklm.dat',
       'uncompressed_bytes':3053984,'expected_sha1':'defea5af60140f362d81e33c314ff77e1061346d',
       'actual_sha1':'7e2ff64203e80c642d6a31483b054edf1f93dcc7'},
    'status':'Replaced by the verified English ISO; old large WIM copies removed'},
 'implemented':{**previous['implemented'],
    'ramtech_patch':{'dvd_winsetup':True,'boot_wim_index2_winsetup':True,
       'file_offset_hex':'0x8e7f5','rva_hex':'0x8f1f5',
       'before':'77 07 3D 78 01','after':'E9 04 00 00 00'},
    'hal_timer':{'own_windows7_binary':True,'calls_patched':5,'shim_rva_hex':'0x120f0',
                  'signed_for_guest_test_mode':True,'host_trust_store_modified':False},
    'lfh':{'ntdll_code_modified':False,'per_process_heap_tail_check_workaround':True,
           'necessity_on_windows7_proven':False},
    'wim_targets':['boot/1','boot/2','install/Ultimate'],
    'bcd_templates':True,'microcode_loader_omitted':True,
    'acpi_helper_mb':previous['implemented']['acpi_helper_mb'],'new_target_sparse_gib':20,
    'floppy_bootstrap':'Experimental: runtime verification pending'},
 'validation':{'isolated_ram_cases':32,'isolated_timer_cases':1006,
    'patched_boot_wim_verified':'work/patched/boot.wim" was successfully verified.' in build_log,
    'patched_install_wim_verified':'work/patched/install.wim" was successfully verified.' in build_log,
    **{key:previous['validation'][key] for key in
       ('clean_installation_completed','oobe_completed','desktop_reached')}},
 'runtime':{'pid':runtime['ProcessId'],
    'stage':previous['runtime']['stage'],
    'iso':runtime['Iso'],'install_wim_included':True},
 'next':['Observe native Windows Setup UI and install to the empty target',
         'Verify the floppy/ACPI boot chain after the first native reboot',
         'Complete OOBE and first login without repairs']}
(ROOT/'implementation-status.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('Saved implementation-status.json')
