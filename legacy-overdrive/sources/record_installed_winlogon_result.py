"""Record completed offline repair; never equate it to a clean installation."""
from pathlib import Path
import datetime,json,shutil
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'work/winlogon-integration/maintenance'
verification=json.loads((OUT/'installed-verification.json').read_text())
commit=json.loads((OUT/('commit-native.json' if (OUT/'commit-native.json').exists() else 'commit.json')).read_text())
assert verification['disk_readback_verified'] and verification['ntfs_clean_probe_passed']
assert commit['completed'] and (commit.get('modified_ranges_readback_verified') or commit.get('overlay_and_disk_identical'))
status_path=ROOT/'implementation-status.json'
status=json.loads(status_path.read_text(encoding='utf-8-sig'))
status['updated_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
status['implemented']['winlogon_timeout_persistent_media']['installed_disk_integrated']=True
status['implemented']['winlogon_timeout_installed_disk']=dict(
    permanent=True,timeout_ms=600000,sha256=verification['files'][0]['sha256'],
    paths=[row['path'] for row in verification['files']],shared_ntfs_inode=19501,
    hard_links=2,security_id_preserved=451,native_windows_pe_update=True,
    qemu_overlay_used=True,original_sector_backup_bytes=commit['backup_bytes'],
    file_readback_verified=True,ntfs_clean_probe_passed=True,
    post_repair_boot_validated=False)
status['validation']['installed_persistent_winlogon_files_verified']=True
status['validation']['clean_installation_completed']=False
status['runtime']['current_dvd']='C:/Users/user/Downloads/Windows7-SP1-x86-OverDrive-83MHz-256MB-candidate.iso'
status['runtime']['stage']='Permanent signed Winlogon now verified on the installed disk in both hard-linked paths after native WinPE journal recovery/shutdown and overlay commit. Next boot on the original OverDrive configuration is pending; no runtime memory patch is required to load the new file. The existing desktop result predates this disk repair. A complete repair-free clean installation remains unvalidated.'
status['next']=['Boot the repaired disk on the unchanged OverDrive hardware and verify loaded Winlogon timeout from disk',
    'Fix initial first-reboot GRUB prompt and repeat an entire empty-disk-to-desktop installation without repairs']
status_path.write_text(json.dumps(status,indent=2),encoding='utf-8')
spanish='''# Winlogon permanente en el disco instalado — 21 de octubre de 2026

La corrección de 600.000 ms ya está en archivos del disco instalado, además de la ISO candidata. Tras el reinicio del usuario, el archivo antiguo seguía en el disco y el arreglo en RAM se había perdido. Se cerró 86Box durante el arranque; la comprobación NTFS rechazó el volumen sin cierre limpio (15), sin escrituras forzadas ni ntfsfix.

Para recuperarlo se creó un WinPE de mantenimiento con su HAL original y un ejecutable i486 específico. Se ejecutó en QEMU TCG sin red, 768 MiB, sobre una capa qcow2 con el disco original como base de solo lectura. Solo arrancó WinPE: el Windows instalado NO se ejecutó con otra CPU. La configuración OverDrive de 86Box no cambió; se actualizó la ruta del DVD a la candidata en Descargas.

El programa habilitó privilegios de copia/restauración únicamente en su propio proceso WinPE, identificó un único volumen por comparación completa del binario original y exigió dos enlaces al mismo archivo. Windows recuperó el diario NTFS con su controlador nativo. El programa escribió el Winlogon firmado, verificó sus bytes y ambos enlaces y solicitó wpeutil shutdown. QEMU terminó normalmente: 18:20:47–18:23:57 UTC, unos 3 minutos 10 segundos. No se modificaron cuentas, contraseñas, registro, ntdll ni políticas de autenticación.

Antes de aplicar la capa se guardaron y verificaron 2.359.296 bytes de sectores originales. qemu-img comprobó la capa y realizó un primer commit, pero su comparación global falló al leer el offset 12.993.953.792, fuera de todas las regiones modificadas. Se restauraron y verificaron todos los sectores originales. Windows nativo y una lectura pequeña con Python/WSL devolvieron ceros en esa región; la causa concreta del fallo de la comparación QEMU no quedó aislada. No se considera superada una comparación global de los 20 GB.

Se exportaron las 29 regiones de cambios (2.359.296 bytes), se comprobaron sus hashes y los originales y se aplicaron con I/O nativa de Windows, leyendo después íntegramente cada región. La lectura posterior del volumen confirmó las dos rutas con SHA256 `a75fd3213f5e8d2eddd3109bf9bf48bbd3f7a96862ae9e457c47b44cbd682692`, 288.296 bytes, mismo inode 19501, dos enlaces y Security ID 451 conservado. La comprobación NTFS posterior fue correcta (0). Ver work/winlogon-integration/maintenance/{guest-repair.log,commit.json,commit-native.json,installed-verification.json}.

Los originales de Winlogon se conservan fuera de la VM. La copia de sectores es privada y corresponde al instante anterior al commit: NO es una copia general del sistema ni debe restaurarse sobre un disco que haya recibido escrituras posteriores. No se incluye en el ZIP porque puede contener metadatos privados del volumen. La capa y los discos de mantenimiento tampoco se incluyen. Se conservan código, ejecutable de reparación y registros técnicos pertinentes.

El parche de archivos está verificado offline; el nuevo arranque se registra por separado. Esto sigue siendo una reparación de esta instalación, no una prueba de «disco vacío → Setup → OOBE → escritorio sin reparaciones». La candidata ya contiene Winlogon permanente, pero falta resolver el primer GRUB y validar todo el recorrido limpio. Los límites de SFC/catálogos originales descritos en WINLOGON-INTEGRATION-20261021.md siguen vigentes.
'''
english='''# Permanent Winlogon on the installed disk — October 21, 2026

The 600,000 ms correction now exists in the installed disk's files as well as the candidate ISO. The user's reboot had lost the RAM-only patch and reloaded the old file. 86Box was closed during that boot; NTFS write-readiness rejected the unclean volume (15). No forced write or ntfsfix was used.

A dedicated stock-HAL WinPE with an i486 maintenance executable ran under QEMU TCG, 768 MiB and no network, using a qcow2 overlay over the original read-only backing disk. Only WinPE booted: the installed Windows did NOT run with another CPU. The original 86Box OverDrive hardware remained unchanged; its DVD path was updated to the candidate in Downloads.

The program enabled backup/restore privileges only in its own WinPE process, identified one unique target by full original-file comparison and required two links to the same file. Native Windows NTFS recovered the journal. The program wrote the signed Winlogon, verified bytes and both hard links and requested wpeutil shutdown. QEMU exited normally, 18:20:47–18:23:57 UTC, approximately 3 minutes 10 seconds. No account, password, registry, ntdll or authentication-policy change was made.

Before committing the overlay, 2,359,296 bytes of original sectors were saved and verified. qemu-img checked the overlay and committed once, but its full-image comparison failed reading offset 12,993,953,792, outside all modified ranges. Original sectors were restored and their hashes verified. Native Windows and a small Python/WSL read returned zeros there; the precise cause of the QEMU comparison failure was not isolated. A full 20 GB comparison is NOT recorded as passing.

All 29 modified ranges (2,359,296 bytes) were exported, guarded against both source/original hashes, applied with native Windows I/O and completely read back. Installed-volume readback confirmed both paths contain SHA256 `a75fd3213f5e8d2eddd3109bf9bf48bbd3f7a96862ae9e457c47b44cbd682692`, 288,296 bytes, shared inode 19501, two hard links and preserved Security ID 451. NTFS write-readiness then passed (0). See work/winlogon-integration/maintenance/{guest-repair.log,commit.json,commit-native.json,installed-verification.json}.

Original Winlogon binaries remain outside the VM. The private sector backup represents the pre-commit instant: it is NOT a general OS backup and must not be restored after later guest writes. It is excluded from archives because it can contain private filesystem metadata. Overlay and maintenance disks are also excluded; source code, repair executable and relevant technical logs are retained.

Offline file integration is verified; subsequent boot is recorded separately. This is still a repair of the existing installation, not an empty-disk → Setup → OOBE → desktop run without repairs. The candidate includes persistent Winlogon, but the initial GRUB issue and complete clean-installation validation remain pending. Original servicing-catalog/SFC limitations documented in WINLOGON-INTEGRATION-20261021.md still apply.
'''
document=ROOT/'WINLOGON-INSTALLED-DISK-20261021.md'
document.write_text(spanish+'\n'+english,encoding='utf-8')
shutil.copy2(document,ROOT/'documentation-windows7-20261021'/document.name)
for language,block in [('ES','## Corrección permanente confirmada en el disco instalado\n\nEl disco ya contiene Winlogon con el máximo de 600.000 ms en System32 y WinSxS. Tras recuperación nativa de NTFS en WinPE, se verificaron bytes, dos enlaces, seguridad conservada y estado limpio del volumen. No depende ya de volver a escribir ese cambio en RAM. El arranque posterior se valida por separado; no equivale a una instalación limpia sin reparaciones. Ver WINLOGON-INSTALLED-DISK-20261021.md. Se eliminaron las cuatro ISO de prueba viejas tras verificar la candidata y el kit; la candidata está en Descargas.\n\n'),
                       ('EN','## Permanent correction confirmed on the installed disk\n\nThe disk now contains the 600,000 ms Winlogon deadline in System32/WinSxS. Native WinPE NTFS recovery was followed by verified bytes, two hard links, preserved security and clean-volume readiness. The file no longer depends on rewriting this change in RAM. Subsequent boot is validated separately; this is not a repair-free clean installation. See WINLOGON-INSTALLED-DISK-20261021.md. Four old test ISOs were deleted after candidate/kit verification; the candidate is in Downloads.\n\n')]:
    path=ROOT/f'DOCUMENTATION-{language}-20261021.md';text=path.read_text(encoding='utf-8-sig')
    if block.splitlines()[0] not in text:
        at=text.index('## ');path.write_text(text[:at]+block+text[at:],encoding='utf-8')
    shutil.copy2(path,ROOT/'documentation-windows7-20261021'/path.name)
print('Permanent installed files, native repair evidence and limitations recorded in both languages.')
