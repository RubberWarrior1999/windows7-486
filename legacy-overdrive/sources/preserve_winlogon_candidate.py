"""Create an updated, complete preservation kit without private keys/live disks.

Reuses the verified historical kit as a base; replaces current documentation,
media identity, builder and status. The old archive is not edited or deleted.
"""
from pathlib import Path
import argparse, datetime, hashlib, io, json, os, zipfile
ROOT = Path(__file__).resolve().parent
DOC = ROOT/'documentation-windows7-20261021'
OLD = DOC/'WINDOWS7-RECONSTRUCTION-KIT-20261021.zip'
NEW = DOC/'WINDOWS7-RECONSTRUCTION-KIT-20261021-DESKTOP.zip'

def sha_file(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--refresh',action='store_true')
    args=parser.parse_args()
    if NEW.exists():
        previous=json.loads((DOC/'DESKTOP-KIT-VERIFIED.json').read_text())
        if not args.refresh or sha_file(NEW)!=previous['sha256']:
            raise FileExistsError('Existing kit cannot be replaced without verified --refresh')
    stage=NEW.with_suffix('.building.zip')
    if stage.exists():raise FileExistsError(stage)
    build = json.loads((ROOT/'iso-winlogon-timeout-build.json').read_text(encoding='utf-8-sig'))
    verify = json.loads((ROOT/'work/winlogon-integration/candidate-verification.json').read_text())
    assert verify['all_passed'] and verify['sha256'] == build['sha256']
    assert sha_file(Path(build['iso'])) == build['sha256']
    prior = json.loads((DOC/'PRESERVATION-VERIFIED.json').read_text())
    assert sha_file(OLD) == prior['archive_sha256']
    sources = {}
    for name in ('DOCUMENTATION-ES-20261021.md', 'DOCUMENTATION-EN-20261021.md',
                 'WINLOGON-STARTUP-TIMEOUT-20261021.md', 'WINLOGON-INTEGRATION-20261021.md'):
        sources[name] = ROOT/name
        sources['reports/'+name] = ROOT/name
    if (ROOT/'WINLOGON-INSTALLED-DISK-20261021.md').exists():
        sources['WINLOGON-INSTALLED-DISK-20261021.md']=ROOT/'WINLOGON-INSTALLED-DISK-20261021.md'
    sources['NO-TESTMODE-RESEARCH-20261021.md']=ROOT/'NO-TESTMODE-RESEARCH-20261021.md'
    if (ROOT/'NO-TESTMODE-TRIAL-20261021.md').exists():
        sources['NO-TESTMODE-TRIAL-20261021.md']=ROOT/'NO-TESTMODE-TRIAL-20261021.md'
    if (ROOT/'NO-TESTMODE-IMPLEMENTATION-20261021.md').exists():
        sources['NO-TESTMODE-IMPLEMENTATION-20261021.md']=ROOT/'NO-TESTMODE-IMPLEMENTATION-20261021.md'
    for name in ('BOOT-TIME-COMPARISON-20261021.md','HAL-CLOCK-PORTABILITY-20261021.md'):
        if (ROOT/name).exists():sources[name]=ROOT/name
    if (ROOT/'obsolete-test-isos-cleanup-20261021.json').exists():
        sources['reports/obsolete-test-isos-cleanup-20261021.json']=ROOT/'obsolete-test-isos-cleanup-20261021.json'
    for name in ('implementation-status.json', 'iso-winlogon-timeout-build.json'):
        sources['reports/'+name] = ROOT/name
    for name in ('patch_winlogon_timeout.py', 'audit_winlogon_sources.py',
                 'validate_signed_winlogon.py', 'integrate_winlogon_wims.py',
                 'verify_winlogon_candidate.py', 'preserve_winlogon_candidate.py',
                 'build_iso.py', 'test_winlogon_timeout.py', 'remove_obsolete_test_isos.ps1',
                 'record_winlogon_integration.py','patch_installed_winlogon.py','audit_installed_winlogon.py'):
        sources['scripts/'+name] = ROOT/name
    for name in ('winpe_winlogon_repair.c','build_winpe_repair.sh','build_maintenance_iso.py',
                 'run_winpe_maintenance.py','query_winpe_maintenance.py','read_maintenance_result.py',
                 'commit_winpe_maintenance.py','verify_installed_winlogon.py'):
        sources['scripts/'+name]=ROOT/name
    sources['scripts/record_installed_winlogon_result.py']=ROOT/'record_installed_winlogon_result.py'
    for name in ('export_maintenance_changes.py','apply_maintenance_native.py',
                 'verify_loaded_winlogon_timeout.py','record_winlogon_boot_result.py',
                 'record_post_repair_desktop.py','set_installed_testsigning.py','record_testsigning_trial.py',
                 'inspect_boot_source.py','identify_recovery_header.py','record_testsigning_recovery.py',
                 'repair_document_encoding.py','research_no_testmode_sources.py','extract_loader_research.py',
                 'audit_loader_signature_path.py','record_testsigning_result.py','record_no_testmode_research.py','kernel_types.py'):
        sources['scripts/'+name]=ROOT/name
    for name in ('patch_trial_winload.py','prepare_no_testmode_wim.py','no_testmode_probe.c',
                 'build_no_testmode_probe.sh','finish_no_testmode_wim.py','build_no_testmode_trial.py',
                 'observe_no_testmode_trial.py','record_no_testmode_trial.py',
                 'audit_winpe_integrity_runtime.py','prepare_installed_no_testmode.py',
                 'prepare_installed_no_testmode_bcd.py','finish_installed_no_testmode_helper.py',
                 'observe_installed_no_testmode.py','extract_no_testmode_ci.py',
                 'record_no_testmode_implementation.py','record_installed_no_testmode_result.py','Launch-NoTestMode.ps1',
                 'Create-NoTestMode-Shortcut.ps1','compare_win7_boot_times.py'):
        if (ROOT/name).exists():sources['scripts/'+name]=ROOT/name
    integration = ROOT/'work/winlogon-integration'
    for name in ('patch.json', 'source-audit.json', 'signed-validation.json',
                 'signature-verification.log', 'wim-integration.json',
                 'wim-integration.log', 'candidate-verification.json', 'winlogon.exe',
                 'winlogon-unsigned.exe'):
        sources['components/winlogon/'+name] = integration/name
    sources['components/winlogon/winlogon-original.exe'] = ROOT/'work/oobe-diagnosis/winlogon.exe'
    sources['evidence/winlogon-timeout-runtime.json'] = ROOT/'work/oobe-diagnosis/winlogon-timeout-runtime.json'
    maintenance=integration/'maintenance'
    boot_proof=json.loads((maintenance/'loaded-winlogon-verification.json').read_text())
    assert boot_proof['fresh_process_loaded_persistent_patch'] and not boot_proof['memory_written']
    assert boot_proof['timeout_ms']==600000 and boot_proof['exact_relocated_fragment_match']
    installed_verified=False
    if (maintenance/'installed-verification.json').exists():
        installed_verified=json.loads((maintenance/'installed-verification.json').read_text())['disk_readback_verified']
    for name in ('repair.exe','iso-build.json','run.json','guest-repair.log','commit.json','commit-native.json',
                 'installed-verification.json','installed-after-0.log','installed-after-1.log',
                 'loaded-winlogon-verification.json','overdrive-reboot.json','temporary-media-cleanup.json',
                 'post-repair-desktop-confirmation.json'):
        if (maintenance/name).exists():sources['evidence/maintenance/'+name]=maintenance/name
    trial=ROOT/'work/testsigning-off-20261021'
    for name in ('extraction.json','hive-edit.json','apply.json','boot.json','runtime-validation.json',
                 'recovery-source-confirmed.json','boot-source.json','normal-retry.json',
                 'restore.json','restored-state.json'):
        if (trial/name).exists():sources['evidence/testsigning-off/'+name]=trial/name
    for name in ('extraction.json','hive-edit.json','apply.json','boot.json','restore.json'):
        sources['evidence/testsigning-off/normal-no-recovery/'+name]=trial/'normal-no-recovery'/name
    for name in ('primary-sources.json','loader-extraction.json','loader-signature-audit.json'):
        sources['evidence/no-testmode-research/'+name]=ROOT/'work/no-testmode-research'/name
    sources['evidence/no-testmode-research/symbols-winload.json']=ROOT/'work/oobe-diagnosis/symbols-winload.json'
    isolated=ROOT/'work/no-testmode-trial'
    isolated_passed=False
    if (isolated/'runtime.json').exists():
        isolated_passed=json.loads((isolated/'runtime.json').read_text())['native_probe_passed']
    for name in ('loader-patch.json','preparation.json','wim-build.json','build.json','run.json',
                 'runtime.json','loader-first-seen.json','hal-first-seen.json','probe-first-passed.json',
                 'observations.jsonl','loaded-winlogon.json','candidate-preservation.json','originals-before-trial.json',
                 'integrity-runtime-audit.json','boot-validation.json'):
        if (isolated/name).exists():sources['evidence/no-testmode-trial/'+name]=isolated/name
    for name in ('odload.exe','odprobe.exe'):
        if (isolated/name).exists():sources['components/no-testmode-trial/'+name]=isolated/name
    if (isolated/'original/winload.exe').exists():
        sources['components/no-testmode-trial/winload-original.exe']=isolated/'original/winload.exe'
    installed_trial=ROOT/'work/no-testmode-installed'
    installed_alternate_result={}
    if (installed_trial/'runtime-validation.json').exists():
        installed_alternate_result=json.loads((installed_trial/'runtime-validation.json').read_text())
        if installed_alternate_result.get('desktop_visually_observed'):
            assert installed_alternate_result['runtime_testsigning_off_confirmed'] and not installed_alternate_result['runtime_memory_patch_used']
            assert sha_file(installed_trial/'desktop-no-testmode.png')==installed_alternate_result['desktop_visual_evidence']['native_screenshot_sha256']
    for name in ('preflight.json','bcd-preparation.json','vm-preparation.json','helper-build.json',
                 'run.json','runtime.json','observations.jsonl','loader-first-seen.json','hal-first-seen.json',
                 'explorer-first-seen.json','integrity-runtime-audit.json','ci-extraction.json',
                 'BCD-original','BCD-trial','BCD-runtime','cpu-initialization.json','runtime-validation.json',
                 'cpu-initialization-second.json','loaded-winlogon.json','desktop-visual.json',
                 'please-wait-visual.json','launcher-guard-test.json','desktop-no-testmode.png',
                 'boot-time-comparison.json','shortcut.json','restart-deferred.json'):
        if (installed_trial/name).exists():sources['evidence/no-testmode-installed/'+name]=installed_trial/name
    for epoch in (installed_trial/'epochs').glob('reboot-*'):
        for name in ('run.json','runtime.json','observations.jsonl','loader-first-seen.json','hal-first-seen.json',
                     'explorer-first-seen.json','integrity-runtime-audit.json','loaded-winlogon.json',
                     'desktop-visual.json','runtime-validation.json','desktop-no-testmode.png','BCD-runtime'):
            if (epoch/name).exists():sources['evidence/no-testmode-installed/epochs/'+epoch.name+'/'+name]=epoch/name
    if (ROOT/'work/oobe-diagnosis/symbols-ci.json').exists():
        sources['evidence/no-testmode-installed/symbols-ci.json']=ROOT/'work/oobe-diagnosis/symbols-ci.json'
        sources['components/no-testmode-installed/ci-original.dll']=ROOT/'work/oobe-diagnosis/ci.dll'
    media = dict(patched_iso_name=Path(build['iso']).name, patched_iso_bytes=build['bytes'],
                 patched_iso_sha256=build['sha256'], original_iso_name='Win7_Ult_SP1_English_x32.iso',
                 original_iso_sha256='e2c009a66d63a742941f5087acae1aa438dcbe87010bddd53884b1af6b22c940',
                 original_iso_available_on_disk=(ROOT.parent/'Win7_Ult_SP1_English_x32.iso').exists(),
                 desktop_reached_on_previous_iso_with_ram_patch=True,
                 candidate_clean_installation_validated=False)
    generated = {'seed/media.json': json.dumps(media, indent=2).encode(),
                 'READ-ME-FIRST.txt': (
        'Keep this updated complete kit AND '+Path(build['iso']).name+'.\n'
        'Conservar este kit completo actualizado Y la ISO candidata indicada.\n'
        'This replaces the earlier main kit for reconstruction with the new candidate ISO.\n'
        'Sustituye al kit principal anterior para reconstruir con la ISO candidata nueva.\n'
        'Historical evidence remains explicitly historical. Current reports supersede earlier pending desktop states.\n'
        'Windows 7 reached desktop on October 21, with manual first-GRUB reset and a RAM-only Winlogon repair.\n'
        'The new ISO contains persistent Winlogon files, verified offline; clean installation is NOT yet validated.\n'
        'La nueva ISO integra Winlogon en archivos, verificados; NO se ha validado una instalacion limpia.\n'+
        ('Installed disk also contains the permanent signed Winlogon file; see its native-NTFS verification report.\n'
         'El disco instalado tambien contiene Winlogon permanente; ver informe de verificacion NTFS nativa.\n'
         if installed_verified else 'Installed-disk repair is still pending; the ISO build alone does NOT update it.\n')+
        'Read WINLOGON-INTEGRATION-20261021.md and the bilingual documentation.\n'
        'Python >=3.11: python restore_preserved_vm.py --verify-seed\n'
        'Fresh empty VM: python restore_preserved_vm.py --iso "PATH/candidate.iso" --new-vm "PATH/new-directory"\n'
        'Then: powershell -File Launch-VM.ps1 -VmPath "PATH/new-directory"\n'
        'Includes original emulator/ROMs and compact helper seed; no live OS disk, ISO/WIM files or private keys.\n'
        'Stock Microsoft servicing catalogs/manifests were NOT regenerated for modified Winlogon payloads.\n'
        'A fresh OverDrive boot loaded the persistent 600000 ms code without a RAM write; see loaded-winlogon-verification.json.\n'
        'Un arranque nuevo del OverDrive cargo el codigo de 600000 ms desde disco, sin escritura en RAM.\n'
        'The user subsequently confirmed the first successful reboot to desktop after this permanent repair.\n'
        'El usuario confirmo despues el primer reinicio exitoso al escritorio tras la reparacion permanente.\n'
        'This is an existing-installation result; the initial Setup GRUB issue and repair-free clean installation remain pending.\n'
        'A later installed-disk-only TESTSIGNING-off trial is recorded separately; the candidate ISO still enables TESTSIGNING.\n'
        'That trial failed with 0xc0000428 for the TSC HAL; the original installed BCD was restored and VM stopped for research.\n'
        'La prueba sin Test Mode fallo por la firma de la HAL; BCD original restaurado y VM apagada durante la investigacion.\n'
        'A later alternate-loader WinPE experiment uses a separate VM with no installed OS disk attached; see NO-TESTMODE-TRIAL-20261021.md.\n'+
        ('Its native WinPE probe passed with Test Signing off; installed-system login/reboot remains unvalidated.\n'
         if isolated_passed else 'Its native WinPE probe is not yet recorded as passing.\n')+
        'The later installed alternate-loader trial reached a visually verified desktop with live Test Mode OFF.\n'
        'Its requested follow-up restart was deferred by the user; do not count a prepared epoch as a completed boot.\n'
        'See NO-TESTMODE-IMPLEMENTATION-20261021.md and no-testmode-installed/runtime-validation.json for desktop/reboot milestones.\n'
        'This uses a modified loader validation path, not a Microsoft signature or normal trust enforcement.\n'
        'Never start original and alternate configurations simultaneously: they share one installed NTFS disk.\n'
        'SFC/servicing compatibility and physical hardware remain unvalidated.\n').encode()}
    manifest = {}
    with zipfile.ZipFile(OLD) as old, zipfile.ZipFile(stage, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as new:
        if old.testzip() is not None:
            raise ValueError('Old kit CRC failure')
        for entry in old.infolist():
            if entry.filename in sources or entry.filename in generated or entry.filename == 'MANIFEST-SHA256.json':
                continue
            data = old.read(entry)
            new.writestr(entry.filename, data)
            manifest[entry.filename] = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        for name, source in sources.items():
            data = source.read_bytes()
            new.writestr(name, data)
            manifest[name] = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        for name, data in generated.items():
            new.writestr(name, data)
            manifest[name] = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        new.writestr('MANIFEST-SHA256.json', json.dumps(manifest, indent=2))
    with zipfile.ZipFile(stage) as archive:
        assert len(set(archive.namelist())) == len(archive.namelist())
        if archive.testzip() is not None:
            raise ValueError('Updated kit CRC failure')
        for name, row in manifest.items():
            with archive.open(name) as stream:
                assert hashlib.file_digest(stream, 'sha256').hexdigest() == row['sha256']
    os.replace(stage,NEW)
    report = dict(archive=str(NEW), bytes=NEW.stat().st_size, sha256=sha_file(NEW),
                  verified_entries=len(manifest), all_hashes_and_crc_passed=True,
                  candidate_iso_sha256=build['sha256'], old_archive_unchanged=True,
                  live_disk_included=False, private_keys_included=False,
                  clean_installation_validated=False,
                  alternate_loader_isolated_winpe_probe_passed=isolated_passed,
                  alternate_loader_isolated_winpe_loader_hal_boot_passed=(isolated/'boot-validation.json').exists(),
                  alternate_loader_installed_live_testmode_off=installed_alternate_result.get('runtime_testsigning_off_confirmed',False),
                  alternate_loader_installed_desktop_observed=installed_alternate_result.get('desktop_visually_observed',False),
                  alternate_loader_followup_restart_deferred=(installed_trial/'restart-deferred.json').exists(),
                  verified_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    (DOC/'DESKTOP-KIT-VERIFIED.json').write_text(json.dumps(report, indent=2))
    (DOC/(NEW.name+'.sha256')).write_text(report['sha256']+'  '+NEW.name+'\n')
    print(json.dumps(report, indent=2))

if __name__ == '__main__':
    main()
