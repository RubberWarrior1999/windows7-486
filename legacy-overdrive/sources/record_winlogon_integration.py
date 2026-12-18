"""Record verified media integration; distinguish it from installed-disk state."""
from pathlib import Path
import datetime, json, shutil
ROOT = Path(__file__).resolve().parent
def read(name):
    return json.loads((ROOT/name).read_text(encoding='utf-8-sig'))
build = read('iso-winlogon-timeout-build.json')
verify = read('work/winlogon-integration/candidate-verification.json')
images = read('work/winlogon-integration/wim-integration.json')
assert verify['all_passed'] and images['completed']
status = read('implementation-status.json')
status['updated_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
status['implemented']['winlogon_timeout_persistent_media'] = dict(
    timeout_ms=600000, image_indices=5, file_paths=10, winlogon_sha256=build['winlogon_sha256'],
    iso=build['iso'], iso_sha256=build['sha256'], source_wims_integrated=True,
    iso_integrated=True, installed_disk_integrated=False,
    original_microsoft_servicing_catalogs_regenerated=False)
status['validation']['candidate_offline_media_integrity_verified'] = True
status['validation']['candidate_runtime_validated'] = False
status['validation']['clean_installation_completed'] = False
status['runtime']['stage'] = ('Desktop was reached and confirmed by the user; an independent screenshot also showed taskbar, System and Task Manager. '
    'User then restarted Windows; old disk Winlogon lost its RAM patch. Emulator was closed during that boot for offline maintenance. '
    'NTFS read-write probe returned 15 (unclean volume), so no forced write was performed. Preparing native Windows PE recovery/patching. '
    'New candidate ISO is already integrated and fully verified offline; installed-disk update and subsequent boot remain pending.')
status['next'] = ['Recover the NTFS journal with native Windows, integrate Winlogon into the existing disk, and verify reboot',
    'Delete verified obsolete test ISOs after replacement/kit verification',
    'Fix initial first-reboot GRUB prompt and repeat a complete empty-disk-to-desktop installation without repairs']
(ROOT/'implementation-status.json').write_text(json.dumps(status, indent=2), encoding='utf-8')
blocks = {
 'ES': '''## Integración verificada de los medios — 21 de octubre, después del primer escritorio

La ISO candidata ya está en Descargas: Windows7-SP1-x86-OverDrive-83MHz-256MB-candidate.iso, 2.448.736.256 bytes, SHA256 `6de7e9ab779e647fec48b064f3b558d9986b2e3f7d2df47601bf52337d4de0ef`. Contiene el timeout de Winlogon de 600.000 ms en System32 y WinSxS de WinPE e instalación. Se actualizaron diez rutas en cinco índices de tres WIM, con firma experimental, comprobaciones aisladas y verificación completa. La lectura de la ISO comparó 878 archivos: 876 idénticos; solo boot.wim e install.wim difieren. También se verificaron ambos WIM por ISO9660 y UDF, BOOTMGR y el catálogo de arranque.

Ver WINLOGON-INTEGRATION-20261021.md para offsets, hashes, scripts, firma y límites de mantenimiento/SFC. No se modificó ntdll en esta integración. La ISO es una candidata: su instalación desde cero y la aceptación del archivo por Windows no están validadas todavía.

El usuario reinició la VM después del escritorio, antes de parchear su disco; volvió la barra de arranque. Se cerró el emulador durante ese arranque para preparar mantenimiento offline; no fue un apagado limpio confirmado de Windows. La comprobación NTFS detectó volumen sin cierre limpio (código 15). Se guardaron y verificaron los originales; NO se forzó ninguna escritura ni se ejecutó ntfsfix. El disco instalado todavía no se ha actualizado: se prepara una sesión WinPE nativa para recuperar el diario y aplicar el archivo. Cualquier resultado posterior debe registrarse por separado.

''',
 'EN': '''## Verified media integration — October 21, after the first desktop

The candidate ISO is now in Downloads: Windows7-SP1-x86-OverDrive-83MHz-256MB-candidate.iso, 2,448,736,256 bytes, SHA256 `6de7e9ab779e647fec48b064f3b558d9986b2e3f7d2df47601bf52337d4de0ef`. It contains the 600,000 ms Winlogon timeout in System32/WinSxS for WinPE and installation. Ten paths in five indices of three WIMs were updated, test-signed, checked with isolated execution and fully WIM-verified. ISO readback compared 878 files: 876 unchanged; only boot.wim/install.wim differ. Both WIMs were also verified through ISO9660 and UDF; BOOTMGR and boot catalog were checked.

See WINLOGON-INTEGRATION-20261021.md for offsets, hashes, scripts, signature and servicing/SFC limitations. No ntdll modification was made in this integration. This is a candidate: a fresh installation and Windows acceptance of the integrated binary remain unvalidated.

The user rebooted after reaching the desktop, before the installed-disk patch; the Windows boot bar returned. The emulator was closed during that boot to prepare offline maintenance; a clean Windows shutdown was not confirmed. The NTFS write-readiness probe detected an unclean volume (exit 15). Original files were preserved and verified; no force/ntfsfix or guest-disk write was performed. The installed disk is still unmodified; a native WinPE maintenance session is being prepared to recover the journal and apply the file. Record subsequent outcomes separately.

'''}
for language, block in blocks.items():
    path = ROOT/f'DOCUMENTATION-{language}-20261021.md'
    text = path.read_text(encoding='utf-8-sig')
    if block.splitlines()[0] not in text:
        offset = text.index('## ')
        path.write_text(text[:offset]+block+text[offset:], encoding='utf-8')
    shutil.copy2(path, ROOT/'documentation-windows7-20261021'/path.name)
shutil.copy2(ROOT/'WINLOGON-INTEGRATION-20261021.md', ROOT/'documentation-windows7-20261021/WINLOGON-INTEGRATION-20261021.md')
print('Verified media and current pending disk state recorded in both languages.')
