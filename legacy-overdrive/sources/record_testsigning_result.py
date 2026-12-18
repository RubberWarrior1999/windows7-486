"""Record the observed signature rejection and verified BCD restoration."""
from pathlib import Path
import datetime,json
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'work/testsigning-off-20261021'
restored=json.loads((OUT/'restored-state.json').read_text(encoding='utf-8-sig'))
assert restored['original_bcd_restored_byte_for_byte'] and restored['testsigning'] and not restored['vm_running']
normal=json.loads((OUT/'normal-no-recovery/restore.json').read_text())
original=json.loads((OUT/'restore.json').read_text())
assert normal['completed'] and original['completed'] and original['bcd_sha256']=='4516cbae3f5bb45356a7020c64e2368e4047ac2ca972f7a0c818e5a5b27bddba'
proof={'recorded_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'observation':'Windows Boot Manager error independently seen through VM UI during the normal-no-recovery trial',
    'status':'0xc0000428','file':'\\Windows\\system32\\halacpi-tsc.dll',
    'message':'Windows cannot verify the digital signature for this file.',
    'trial_pid':13224,'testsigning_in_trial':False,'recoveryenabled_in_trial':False,
    'testsigning_off_boot_succeeded':False,'testsigning_restored':True,'recoveryenabled_restored':True,
    'original_bcd_restored_byte_for_byte':True,'guest_executables_modified_by_trial':False,
    'candidate_iso_modified_by_trial':False,'vm_left_stopped_for_research':True,
    'winre_loop_observation':'The earlier stuck attempt had installed WinRE WIM GUID b33d0860-544e-4553-bc30-83517e7bac73 in RAM and no match for the patched HAL. The exact instruction causing its stall was not traced.'}
(OUT/'runtime-validation.json').write_text(json.dumps(proof,indent=2))
status=json.loads((ROOT/'implementation-status.json').read_text(encoding='utf-8-sig'))
status['updated_utc']=proof['recorded_utc']
status['implemented']['installed_testsigning_trial'].update(enabled=True,reboot_validation_pending=False,
    testsigning_off_boot_succeeded=False,failure_status=proof['status'],failure_file=proof['file'],
    settings_restored=True,recoveryenabled=True,original_bcd_restored_byte_for_byte=True)
status['runtime']['pid']=None
status['runtime']['stage']='VM stopped for research. TESTSIGNING-off normal boot conclusively rejected halacpi-tsc.dll with 0xc0000428. TESTSIGNING and recoveryenabled restored; original BCD verified byte-for-byte. Prior successful desktop/reboot with TESTSIGNING remains valid. No alternate loader or hardware timer change deployed.'
status['validation']['testsigning_off_desktop_validated']=False
status['validation']['testsigning_off_signature_rejection_observed']=True
status['next']=['Research an isolated BIOS x86 alternative without TESTSIGNING, preserving the working original BCD and loader',
    'Fix initial first-reboot GRUB prompt and validate the candidate empty-disk-to-desktop without repairs']
(ROOT/'implementation-status.json').write_text(json.dumps(status,indent=2)+'\n')
print(json.dumps(proof,indent=2))
