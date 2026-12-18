> Historical cumulative report. Earlier pending statements describe earlier stages; see ../README.md and the repository root for the final scope.

# Windows 7 OverDrive — persistent media integration / integración en los medios

## Estado actual — primer escritorio y primer reinicio posterior exitoso

El primer escritorio se confirmó el 21 de octubre aproximadamente a las 13:38 EDT, después del arreglo temporal en RAM. Posteriormente se integró el plazo de Winlogon de 30.000 a 600.000 ms de forma permanente en System32/WinSxS del disco instalado y en las fuentes de la ISO candidata. El nuevo arranque de 86Box comenzó a las 14:37:12 EDT; a las 14:50:36 EDT se verificó, mediante lectura de memoria, que Winlogon había cargado el código permanente desde disco, sin reaplicar el parche en RAM. Después el usuario confirmó el arranque exitoso en el contexto del regreso al escritorio. Se registra así el primer reinicio posterior a la reparación que llegó al escritorio, con confirmación del usuario; no se tomó una nueva captura independiente ni se midió la hora exacta de llegada.

Esto es distinto del primer reinicio automático de Setup, que anteriormente cayó en GRUB y necesitó intervención: ese problema sigue pendiente. Tampoco demuestra todavía una instalación completa desde disco vacío usando la candidata. Los detalles de RAM, HAL/temporizador, ACPI, IDE, heap/IFEO, firmas, Winlogon, reparación NTFS, offsets, hashes y limitaciones se conservan en este registro y sus informes. No hubo parche de código de ntdll en Windows 7; la necesidad del ajuste heap/IFEO en una instalación limpia sigue sin demostrarse mediante A/B.

Las entradas inferiores son instantáneas históricas: las frases «pendiente», «solo en RAM» o «disco sin modificar» describen su momento y quedan superadas por este estado actual. Evidencia nueva: work/winlogon-integration/maintenance/post-repair-desktop-confirmation.json y loaded-winlogon-verification.json.

## Current status — first desktop and first successful subsequent reboot

The first desktop was confirmed on October 21 at approximately 13:38 EDT, following the temporary RAM correction. The Winlogon deadline increase from 30,000 to 600,000 ms was then integrated permanently into System32/WinSxS on the installed disk and into the candidate ISO sources. The fresh 86Box boot began at 14:37:12 EDT; at 14:50:36 EDT a read-only memory check verified that Winlogon loaded the persistent code from disk without reapplying a RAM patch. The user then confirmed successful startup in the context of returning to the desktop. This records the first user-confirmed successful reboot to desktop after the repair; no new independent desktop screenshot or exact desktop-arrival measurement was obtained.

This differs from the initial automatic Setup reboot, which previously stopped at GRUB and required intervention; that issue remains unresolved. It also does not yet demonstrate a complete installation from an empty disk using the candidate. RAM, HAL/timer, ACPI, IDE, heap/IFEO, signatures, Winlogon, native NTFS repair, offsets, hashes and limitations remain documented here and in the supporting reports. Windows 7 ntdll code was not patched; clean-installation necessity of the heap/IFEO workaround remains unproven by an A/B test.

Entries below are historical snapshots: pending, RAM-only and unmodified-disk statements describe their original time and are superseded by this current status. New evidence: work/winlogon-integration/maintenance/post-repair-desktop-confirmation.json and loaded-winlogon-verification.json.

## Español

El 21 de octubre de 2026 el usuario confirmó el primer escritorio de Windows 7 Ultimate SP1 x86 en Pentium OverDrive 83 MHz, 256 MiB y Shuttle HOT-433A, con el 86Box 6.0 privado. Después se inició la integración en archivos del arreglo que permitió superar el ciclo de LogonUI. La ISO candidata y sus comprobaciones terminadas se identifican en `iso-winlogon-timeout-build.json` y `work/winlogon-integration/candidate-verification.json`. Este documento describe el alcance, no certifica una instalación limpia.

### Cambio exacto

Binario original: Winlogon x86 6.1.7601.17514, SHA256 `be40e84a824cb201f9c54db4f860f3937630fda3423940d44fcf4ac5dff44271`. En `WluiiWaitForServer`, instrucción RVA `0x4e8c`, inmediato RVA `0x4e8d`, offset de archivo `0x428d`: `30 75 00 00` → `c0 27 09 00`, es decir, 30.000 → 600.000 ms para `WaitForSingleObject(ServerReadyEvent, timeout)`. Es un máximo: la respuesta del servidor finaliza antes la espera. No impone diez minutos en Welcome ni cambia la decisión de autenticación.

El parche sin firmar solo modifica ese inmediato y el checksum PE. Se exige el SHA256 original completo, versión y arquitectura, fragmento íntegro de la función, importación de WaitForSingleObject y ausencia de relocaciones sobre el inmediato. Se rechazan fuentes truncadas, desconocidas o ya parcheadas.

Binario sin firmar: SHA256 `b6b6610a672c40f663906c4eae5a0c4bf487a6ca0d2a9b7a78a4fa0e554027f5`. Binario final firmado: SHA256 `a75fd3213f5e8d2eddd3109bf9bf48bbd3f7a96862ae9e457c47b44cbd682692`, 288.296 bytes. La firma experimental SHA1 utiliza el mismo certificado local que la HAL y fecha de firma declarada de 2010, sin sello de tiempo externo. No es una firma de Microsoft. La verificación usa explícitamente el certificado de pruebas; no se añadió confianza ni se cambiaron políticas del anfitrión. Todas las secciones PE y sus atributos permanecen idénticos entre el archivo parcheado sin firmar y el firmado; solo se añaden metadatos de firma, certificado y checksum.

### Fuentes incluidas

Se enumeraron todos los archivos llamados winlogon.exe en las imágenes actuales. Cada imagen contiene System32 y WinSxS, con los mismos bytes originales. Se actualizan diez rutas en cinco índices: `work/patched/install.wim` índice 1, `work/patched/boot.wim` índices 1/2 y `work/paging-standard/boot.wim` índices 1/2. La ISO candidata usa install.wim y boot.wim de paging-standard; el boot.wim base queda coherente para reconstrucciones. La variante antigua `work/paging/boot.wim` no es una fuente de la candidata y no se actualiza. Los medios obsoletos quedan identificados como históricos y sus ISO se eliminan solo después de verificar la candidata.

### Validación y límites

- 18 ejecuciones aisladas del original y parcheado, con tres bases de carga y resultados de espera correcto, timeout y error; nueve ejecuciones adicionales del archivo firmado. La ruta posterior correcta y las rutas de cierre se conservan.
- Dos pruebas negativas de rechazo de fuente; verificación de firma y checksum; comparación de todas las secciones antes/después de firmar.
- Extracción posterior y SHA256 de las diez copias; verificación completa de cada WIM modificado.
- Lectura posterior de ISO y comparación con la ISO anterior: deben cambiar únicamente boot.wim e install.wim. Comprobación de los WIM por ISO9660 y UDF, conservación de BOOTMGR y presencia de catálogo El Torito. Los resultados efectivos están en los JSON, no se presuponen a partir de este texto.

La aceptación del nuevo archivo por el cargador de Windows y una instalación completa de la candidata NO se han validado aún. La firma criptográfica y la verificación WIM no sustituyen esa prueba. Los manifiestos y catálogos originales de mantenimiento de Microsoft no se regeneraron para los payloads modificados: SFC, reparación, actualizaciones o mantenimiento pueden detectar discrepancias o sustituirlos. No se modifican ntdll, heap, credenciales ni políticas de autenticación en esta integración.

El disco de la VM actualmente abierta NO se modifica al actualizar los WIM y la ISO. Su sesión sigue usando el cambio en RAM; un reinicio vuelve a depender del archivo antiguo de ese disco. La ISO nueva afecta a instalaciones posteriores. Quedan pendientes resolver el primer reinicio a GRUB, validar el arranque del Winlogon integrado y repetir desde disco vacío hasta escritorio sin reparaciones. No iniciar otra VM sobre los discos abiertos actuales.

### Reconstrucción y conservación

En una reconstrucción con WIM base recién generados, el orden es: flujo de compilación anterior → bootstrap paging-standard → `patch_winlogon_timeout.py SOURCE OUTPUT` → firma del resultado → `validate_signed_winlogon.py` → `audit_winlogon_sources.py` en WSL → `integrate_winlogon_wims.py` en WSL → `build_iso.py --winlogon-timeout` → `verify_winlogon_candidate.py`. Los scripts conservan las rutas históricas del espacio de trabajo. El firmado exige la clave local, que NO se incluye en los paquetes; se conserva el binario ya firmado exacto para reutilizarlo. La auditoría y la integración son registros de esta ejecución: conservar sus JSON antes de volver a ejecutarlas. El constructor rechaza el nombre antiguo si existen registros de integración, evitando confundir la candidata con la ISO anterior.

Conservar la ISO candidata y `WINDOWS7-RECONSTRUCTION-KIT-20261021-DESKTOP.zip`, una vez que `DESKTOP-KIT-VERIFIED.json` confirme sus hashes/CRC. Ese kit completo combina el anterior con código, binarios, evidencia y documentación nuevos; actualiza `seed/media.json` para aceptar el SHA256 de la candidata. Los ZIP anteriores permanecen como fotografías históricas. El kit permite crear otra VM vacía con el emulador/ROM y la semilla ACPI; no guarda el disco instalado ni sus cuentas. No está validado en hardware real.

## English

On October 21, 2026 the user confirmed the first Windows 7 Ultimate SP1 x86 desktop on the 83 MHz Pentium OverDrive, 256 MiB, Shuttle HOT-433A configuration in the private 86Box 6.0 build. The LogonUI startup-wait workaround is now being integrated into the installation files. The completed candidate build and verification are identified by `iso-winlogon-timeout-build.json` and `work/winlogon-integration/candidate-verification.json`; this document itself is not a clean-installation certificate.

### Exact change

Stock Winlogon 6.1.7601.17514 x86 SHA256: `be40e84a824cb201f9c54db4f860f3937630fda3423940d44fcf4ac5dff44271`. In WluiiWaitForServer, instruction RVA `0x4e8c`, immediate RVA `0x4e8d`, file offset `0x428d`: `30 75 00 00` → `c0 27 09 00`, changing WaitForSingleObject(ServerReadyEvent)'s maximum from 30,000 to 600,000 ms. A ready event ends the wait immediately; this does not impose ten minutes at Welcome or alter authentication decisions.

Only the immediate and PE checksum change before signing. The patcher requires the exact original whole-file hash, architecture/version, full function fragment, expected wait import and no intersecting relocation. Unknown, truncated and already-patched files are rejected. Unsigned SHA256: `b6b6610a672c40f663906c4eae5a0c4bf487a6ca0d2a9b7a78a4fa0e554027f5`. Signed SHA256: `a75fd3213f5e8d2eddd3109bf9bf48bbd3f7a96862ae9e457c47b44cbd682692`, 288,296 bytes. The experimental SHA1 signature uses the existing HAL test certificate, a declared signing time in 2010 and no external timestamp. This is not a Microsoft signature. Verification explicitly supplies the local test CA; host trust and security policies are unchanged. All PE sections and their attributes remain identical before/after signing; signature metadata, certificate overlay and checksum differ.

### Coverage, verification and limits

Every Winlogon payload was enumerated in the current source images. System32 and WinSxS copies are updated in five indices, ten paths total: patched install.wim index 1, patched base boot.wim indices 1/2 and paging-standard boot.wim indices 1/2. The candidate uses the install image and paging-standard boot image. The obsolete direct-launch paging WIM is not a candidate source and is not updated.

Checks include 18 isolated executions of original/patched code plus nine of signed code, three relocation bases, wait success/timeout/error, two rejected input cases, cryptographic signature verification, checksum and unchanged executable sections. All ten image copies are extracted and hashed; each modified WIM is fully verified. Candidate verification compares every ISO payload against the previous ISO and requires that only boot.wim/install.wim differ; ISO9660/UDF WIM hashes, BOOTMGR and El Torito presence are checked. Consult the completed JSON reports for actual results.

Windows loader acceptance and a complete installation using the new candidate remain UNVALIDATED. Offline integrity checks cannot establish them. Original Microsoft servicing manifests/catalogs were not regenerated for modified payloads; SFC, recovery, servicing or updates may detect discrepancies or replace files. This integration does not modify ntdll, heap, credentials or authentication policy.

The currently running VM's installed disk is NOT changed by rebuilding the media. Its active session still relies on the RAM patch; rebooting that disk loads its old Winlogon file. The candidate covers subsequent installations. The initial GRUB reboot issue, integrated-file runtime validation and a full empty-disk-to-desktop run without repairs remain pending. Do not open the current live disks with a second VM.

### Rebuild and preservation

After the existing base build and paging-standard bootstrap: run the exact-source patcher, sign its output, validate signing, audit current WIM sources, integrate WIMs, run `build_iso.py --winlogon-timeout`, then `verify_winlogon_candidate.py`. Audit/integration scripts run under WSL and retain historical absolute workspace paths. Preserve this run's audit reports before rerunning. Private signing keys are excluded from preservation; the exact signed binary is retained for reuse. The builder refuses the old ISO mode when integration records are present.

Keep the candidate ISO and the updated complete `WINDOWS7-RECONSTRUCTION-KIT-20261021-DESKTOP.zip` after its verification report confirms hashes/CRC. This kit reuses the original emulator/ROMs and clean helper seed while replacing current scripts, documents and seed/media.json with the new ISO identity. Earlier archives remain historical snapshots. A new empty VM can be recreated, but the installed OS disk/accounts are not archived and bare-metal compatibility is not validated.
