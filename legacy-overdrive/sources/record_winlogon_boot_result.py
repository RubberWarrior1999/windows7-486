"""Record the read-only persistent-image check without claiming a clean install."""
from pathlib import Path
import datetime,json,shutil
ROOT=Path(__file__).resolve().parent
MAINT=ROOT/'work/winlogon-integration/maintenance'
proof=json.loads((MAINT/'loaded-winlogon-verification.json').read_text())
assert proof['fresh_process_loaded_persistent_patch'] and not proof['memory_written']
assert proof['timeout_ms']==600000 and proof['exact_relocated_fragment_match']
assert proof['source_sha256']=='a75fd3213f5e8d2eddd3109bf9bf48bbd3f7a96862ae9e457c47b44cbd682692'
status=json.loads((ROOT/'implementation-status.json').read_text(encoding='utf-8-sig'))
status['updated_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
status['implemented']['winlogon_timeout_installed_disk'].update(
    post_repair_boot_validated=True,
    post_repair_boot_validation_scope='Fresh guest Winlogon loaded the exact persistent timeout fragment; subsequent login/desktop completion is not established by this check')
status['validation']['installed_persistent_winlogon_loaded_after_reboot']=True
status['validation']['post_repair_login_completed']=False
status['runtime']['pid']=proof['host_pid']
status['runtime']['stage']='Fresh OverDrive boot loaded the persistent signed Winlogon timeout of 600000 ms from disk, verified read-only with no RAM write. New login/desktop completion remains unverified. Full repair-free empty-disk installation remains unvalidated.'
status['next']=['Confirm the repaired existing installation completes login and reaches desktop after this reboot',
    'Fix initial first-reboot GRUB prompt and repeat an entire empty-disk-to-desktop installation without repairs']
(ROOT/'implementation-status.json').write_text(json.dumps(status,indent=2)+'\n',encoding='utf-8')
es='''## Arranque posterior verificado — 18:50:36 UTC (14:50 EDT)

El nuevo proceso de 86Box iniciado a las 18:37:12 UTC cargó Winlogon (PID invitado 424, base 0x680000) desde el disco reparado. Una lectura de memoria sin permisos de escritura confirmó el fragmento completo reubicado y el inmediato de 600.000 ms. No se reaplicó el parche en RAM. Esta prueba confirma la carga del arreglo permanente, pero todavía no confirma que este nuevo login haya terminado ni valida una instalación limpia de la candidata. Evidencia: work/winlogon-integration/maintenance/loaded-winlogon-verification.json.

'''
en='''## Subsequent boot verified — 18:50:36 UTC (14:50 EDT)

The fresh 86Box process started at 18:37:12 UTC loaded Winlogon (guest PID 424, base 0x680000) from the repaired disk. A read-only memory check with no write permissions confirmed the entire relocated fragment and its 600,000 ms immediate. No RAM patch was reapplied. This proves the persistent correction loaded, but does not yet establish completion of this new login or a clean installation of the candidate. Evidence: work/winlogon-integration/maintenance/loaded-winlogon-verification.json.

'''
for name,note in [('DOCUMENTATION-ES-20261021.md',es),('DOCUMENTATION-EN-20261021.md',en),
                  ('WINLOGON-INSTALLED-DISK-20261021.md',es+en)]:
    path=ROOT/name
    old=path.read_text(encoding='utf-8-sig')
    if note.splitlines()[0] not in old:
        first,rest=old.split('\n',1)
        path.write_text(first+'\n\n'+note+rest.lstrip('\n'),encoding='utf-8')
    shutil.copy2(path,ROOT/'documentation-windows7-20261021'/name)
print(json.dumps({'boot_proof_recorded':True,'memory_written':False,'clean_installation_validated':False}))
