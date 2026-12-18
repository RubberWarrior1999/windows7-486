"""Record the user's post-repair reboot confirmation and synchronize the docs."""
from pathlib import Path
import datetime,json,shutil
ROOT=Path(__file__).resolve().parent
MAINT=ROOT/'work/winlogon-integration/maintenance'
now=datetime.datetime.now(datetime.timezone.utc).isoformat()
loaded=json.loads((MAINT/'loaded-winlogon-verification.json').read_text())
assert loaded['fresh_process_loaded_persistent_patch'] and not loaded['memory_written']
report={
    'recorded_utc':now,'date_local':'2026-10-21','timezone':'America/New_York',
    'milestone':'First confirmed successful reboot to desktop after permanent installed-disk Winlogon correction',
    'confirmation_source':'User report in chat, following the read-only loaded-image verification',
    'user_message':'si, es verdad, arranco. ajustaste la documentacion para poner el booteo al escritorio y tambien el primer reinicio exitoso ademas de lo de los arreglos y todo eso?',
    'independent_new_desktop_screenshot':False,
    'host_pid_at_loaded_image_check':loaded['host_pid'],
    'persistent_timeout_ms':loaded['timeout_ms'],'runtime_memory_patch_applied':False,
    'exact_desktop_arrival_time_measured':False,
    'candidate_clean_installation_validated':False,
    'initial_setup_grub_reboot_issue_resolved':False}
(MAINT/'post-repair-desktop-confirmation.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
status=json.loads((ROOT/'implementation-status.json').read_text(encoding='utf-8-sig'))
status['updated_utc']=now
status['implemented']['winlogon_timeout_installed_disk']['post_repair_boot_validation_scope']='Exact persistent timeout fragment verified in loaded Winlogon, then successful reboot/desktop confirmed by user; no fresh independent desktop screenshot'
status['validation'].update(post_repair_login_completed=True,
    post_repair_desktop_reached=True,post_repair_desktop_confirmation_source=report['confirmation_source'],
    first_successful_post_repair_reboot_confirmed=True)
status['runtime']['stage']='User confirmed successful reboot to desktop after permanent installed-disk Winlogon repair. The fresh loaded image was independently verified read-only at 18:50:36 UTC with timeout 600000 ms and no RAM patch. This does not validate a fresh installation from the candidate ISO.'
status['next']=['Fix initial first-reboot GRUB prompt and repeat an entire empty-disk-to-desktop installation without repairs']
(ROOT/'implementation-status.json').write_text(json.dumps(status,indent=2)+'\n',encoding='utf-8')
es='''## Estado actual — primer escritorio y primer reinicio posterior exitoso

El primer escritorio se confirmó el 21 de octubre aproximadamente a las 13:38 EDT, después del arreglo temporal en RAM. Posteriormente se integró el plazo de Winlogon de 30.000 a 600.000 ms de forma permanente en System32/WinSxS del disco instalado y en las fuentes de la ISO candidata. El nuevo arranque de 86Box comenzó a las 14:37:12 EDT; a las 14:50:36 EDT se verificó, mediante lectura de memoria, que Winlogon había cargado el código permanente desde disco, sin reaplicar el parche en RAM. Después el usuario confirmó el arranque exitoso en el contexto del regreso al escritorio. Se registra así el primer reinicio posterior a la reparación que llegó al escritorio, con confirmación del usuario; no se tomó una nueva captura independiente ni se midió la hora exacta de llegada.

Esto es distinto del primer reinicio automático de Setup, que anteriormente cayó en GRUB y necesitó intervención: ese problema sigue pendiente. Tampoco demuestra todavía una instalación completa desde disco vacío usando la candidata. Los detalles de RAM, HAL/temporizador, ACPI, IDE, heap/IFEO, firmas, Winlogon, reparación NTFS, offsets, hashes y limitaciones se conservan en este registro y sus informes. No hubo parche de código de ntdll en Windows 7; la necesidad del ajuste heap/IFEO en una instalación limpia sigue sin demostrarse mediante A/B.

Las entradas inferiores son instantáneas históricas: las frases «pendiente», «solo en RAM» o «disco sin modificar» describen su momento y quedan superadas por este estado actual. Evidencia nueva: work/winlogon-integration/maintenance/post-repair-desktop-confirmation.json y loaded-winlogon-verification.json.

'''
en='''## Current status — first desktop and first successful subsequent reboot

The first desktop was confirmed on October 21 at approximately 13:38 EDT, following the temporary RAM correction. The Winlogon deadline increase from 30,000 to 600,000 ms was then integrated permanently into System32/WinSxS on the installed disk and into the candidate ISO sources. The fresh 86Box boot began at 14:37:12 EDT; at 14:50:36 EDT a read-only memory check verified that Winlogon loaded the persistent code from disk without reapplying a RAM patch. The user then confirmed successful startup in the context of returning to the desktop. This records the first user-confirmed successful reboot to desktop after the repair; no new independent desktop screenshot or exact desktop-arrival measurement was obtained.

This differs from the initial automatic Setup reboot, which previously stopped at GRUB and required intervention; that issue remains unresolved. It also does not yet demonstrate a complete installation from an empty disk using the candidate. RAM, HAL/timer, ACPI, IDE, heap/IFEO, signatures, Winlogon, native NTFS repair, offsets, hashes and limitations remain documented here and in the supporting reports. Windows 7 ntdll code was not patched; clean-installation necessity of the heap/IFEO workaround remains unproven by an A/B test.

Entries below are historical snapshots: pending, RAM-only and unmodified-disk statements describe their original time and are superseded by this current status. New evidence: work/winlogon-integration/maintenance/post-repair-desktop-confirmation.json and loaded-winlogon-verification.json.

'''
for name,note in [('DOCUMENTATION-ES-20261021.md',es),('DOCUMENTATION-EN-20261021.md',en),
    ('WINLOGON-INSTALLED-DISK-20261021.md',es+en),('WINLOGON-INTEGRATION-20261021.md',es+en)]:
    path=ROOT/name
    old=path.read_text(encoding='utf-8-sig')
    if note.splitlines()[0] not in old:
        first,rest=old.split('\n',1)
        path.write_text(first+'\n\n'+note+rest.lstrip('\n'),encoding='utf-8')
    shutil.copy2(path,ROOT/'documentation-windows7-20261021'/name)
print(json.dumps({'user_reboot_confirmation_recorded':True,'clean_installation_validated':False}))
