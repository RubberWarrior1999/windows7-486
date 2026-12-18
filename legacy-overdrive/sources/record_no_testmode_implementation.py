"""Current bilingual implementation record; no inferred desktop/clean-install pass."""
from pathlib import Path
import datetime,json,shutil
ROOT=Path(__file__).resolve().parent;PE=ROOT/'work/no-testmode-trial';OS=ROOT/'work/no-testmode-installed'
def read(path):return json.loads(path.read_text(encoding='utf-8-sig'))
runtime=read(PE/'runtime.json');audit=read(PE/'integrity-runtime-audit.json');installed=read(OS/'runtime.json')
installed_ci=read(OS/'integrity-runtime-audit.json') if (OS/'integrity-runtime-audit.json').exists() else {}
ci_off=installed_ci.get('runtime_testsigning_off_confirmed_from_live_state',False)
# The initial audit read four bytes at this BOOLEAN symbol. Preserve that range
# as evidence but decode only its first byte; adjacent variables are not its value.
item=audit['values']['InitIsWinPEMode']
if len(item['hex'])==8:
    item['original_observed_four_byte_range_hex']=item['hex'];item['hex']=item['hex'][:2];item['value']=int(item['hex'],16);item['symbol_width_bytes']=1
    audit['boolean_width_interpretation_corrected_without_new_memory_read']=True
    (PE/'integrity-runtime-audit.json').write_text(json.dumps(audit,indent=2))
log=runtime['probe_log']
assert 'PagefileExit=0x00000000' in log and 'CLOCK_ADVANCED' in log
assert audit['values']['g_CiCallbacks']['value']==[0,0,0] and audit['query_function_exact_relocated_fragment_matches']
assert 'CodeIntegrityQueryStatus=0xC0000001' in log and not runtime['native_probe_passed']
winpe={'loader_hal_boot_passed':True,'native_probe_passed':False,
       'native_ci_query_unavailable':True,'native_ci_status':'0xc0000001',
       'ci_callbacks_all_null_verified_read_only':True,'pagefile_created':True,'clock_advanced':True,
       'testsigning_off_in_bcd':True,'native_testsign_bit_not_claimed':True,
       'first_log_observed_utc':runtime['observed_utc'],'isolated_vm_closed':True}
(PE/'boot-validation.json').write_text(json.dumps(winpe,indent=2))
status=read(ROOT/'implementation-status.json');status['updated_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
status['implemented']['no_testmode_isolated_winpe']['native_probe_passed']=False
status['implemented']['no_testmode_isolated_winpe']['loader_hal_boot_passed']=True
status['implemented']['no_testmode_isolated_winpe']['native_ci_query_unavailable']=True
status['implemented']['no_testmode_installed_trial']={
    'implemented':True,'helper':str(ROOT/'vm/no-testmode-installed/grub2-win7-paging.img'),
    'separate_entry':True,'testsigning':False,'nointegritychecks':True,'original_winload_preserved':True,
    'original_config_and_helper_preserved':True,'candidate_iso_modified':False,
    'installed_desktop_validated':False,'loader_seen_in_ram':installed['loader_seen_at_any_observation'],
    'custom_hal_seen_in_ram':bool(installed['loaded_custom_hal_matches']),
    'testsigning_off_confirmed_from_live_ci_state':ci_off}
status['runtime']['pid']=installed['host_pid']
status['runtime']['stage']='Installed-OS trial running from a separate FAT helper and alternate loader with TESTSIGNING off. Alternate branch and patched HAL observed in RAM. Original helper/config and candidate ISO preserved. Installed login/desktop, reboot and clean install are not yet validated.'
status['validation']['no_testmode_isolated_winpe_probe_passed']=False
status['validation']['no_testmode_isolated_winpe_loader_hal_boot_passed']=True
status['validation']['installed_testmode_off_confirmed_from_live_ci_state']=ci_off
(ROOT/'implementation-status.json').write_text(json.dumps(status,indent=2)+'\n')
doc='''# Cargador alternativo sin Test Mode / Alternate loader without Test Mode

## Español — implementación del 21 de octubre de 2026

Se implementó la ruta BIOS x86 basada en la rama de validación de PatchPae2. El cargador original 6.1.7601.17514, SHA256 1a516bc932b16ae132cc8a59791abd28b3b343f94b522e2491409dc689c4c8d4, se conserva. odload.exe modifica 7d2e a eb2e en offset 0x28327/RVA 0x28f27 y recalcula el checksum; SHA256 9a0c564e2618015cc5f84f204d32d105a71ac6640272ede08724e71deee43fa3. Su firma queda invalidada. Esto omite los fallos de esa llamada de validación y no se limita al nombre de nuestra HAL ni conserva la política de confianza normal. No se parchea el kernel ni CI.dll. Pasaron 24 ejecuciones aisladas y dos rechazos de fuentes alteradas.

La primera prueba utilizó WinPE en una VM separada, sin disco instalado. Arrancó a las 20:30:08 EDT, con TESTSIGNING=0, nointegritychecks=1 y recoveryenabled=0. Se observó odload en RAM a las 20:33:03; la HAL TSC con sus cinco llamadas y el kernel ejecutándose a las 20:37:51. A las 20:44:23 ya estaba ejecutándose la sonda: creó el pagefile de 96 MiB (salida 0), registró cuatro muestras del reloj crecientes y mostró su diálogo sobre el fondo de WinPE. Son aproximadamente 14 minutos hasta esa observación, no una medición exacta del instante en que apareció la ventana.

La sonda NO pasó su condición completa: NtQuerySystemInformation(SystemCodeIntegrityInformation) devolvió 0xc0000001, por lo que no se atribuye un bit TESTSIGN=0 a esa consulta. Se diagnosticó leyendo símbolos públicos y memoria con permisos de solo lectura: g_CiEnabled=0 y los tres punteros g_CiCallbacks=0. El código original SeCodeIntegrityQueryInformation, comparado con su fragmento reubicado, devuelve precisamente ese estado si su callback es nulo. La causa es la ausencia de esa función en esta sesión; no se reparó ni se falsificó el resultado. Se distingue explícitamente la prueba positiva de carga/temporización de la consulta nativa no disponible. Winlogon cargó el arreglo persistente de 600000 ms sin parches en RAM. El BCD, auxiliar y configuración originales permanecieron idénticos; tamaño, mtime y cabecera/cola del NTFS también se compararon. La ISO candidata se volvió a verificar por SHA256. Se cerró esta VM aislada después de registrar el resultado.

La segunda prueba usa vm/no-testmode-installed, con copia nueva del auxiliar y el mismo NTFS instalado; no existe un segundo disco de 20 GiB. Se extrajo el winload instalado mediante loop NTFS de solo lectura y coincidió con el hash esperado. Se añadió una entrada BCD aparte, conservando todos los elementos de la entrada original con Test Mode. La nueva aplicación se carga desde la partición FAT auxiliar, como \\odload.exe; osdevice y systemroot siguen apuntando al Windows instalado. Así no se sobrescribe su winload ni se edita NTFS fuera de Windows. La preparación extendió la cadena FAT de BCD en dos clústeres y asignó clústeres libres al nuevo cargador. Se verificaron ambas FAT, MBR/GRUB, todos los otros archivos y la lectura completa de los 256 MiB. El primer intento del verificador rechazó su historial de valores BCD sobrescritos durante la construcción de la copia; se corrigió para escribir cada valor final una vez. Ninguna copia rechazada se arrancó ni se publicó.

El arranque de la segunda prueba comenzó a las 20:52:57 EDT, PID 26176, con el mismo OverDrive, placa, 256 MiB e intérprete. A las 20:55:32 se confirmó la rama eb2e del cargador, el kernel mapeado y la HAL TSC con sus cinco llamadas. La configuración y el auxiliar de la VM original siguen sin cambios. La segunda VM comparte el NTFS real para su arranque normal: no ejecutar ambas simultáneamente. El progreso posterior está en work/no-testmode-installed/runtime.json. Todavía no se da por validado su inicio de sesión/escritorio ni un reinicio. La ISO candidata conserva Test Mode y no incluye este cargador; no se ha construido otra ISO grande con el escaso espacio disponible.

La aceptación disco vacío → Setup → OOBE → primer login → escritorio sin reparaciones sigue pendiente. Tampoco esta prueba resuelve la necesidad causal del arreglo heap/IFEO, el primer reinicio de GRUB ni la compatibilidad bare metal. No se ha eliminado ningún disco o ISO adicional durante esta implementación.

## English — implementation and evidence

The BIOS x86 alternate-loader route is implemented. The exact original Winload is preserved; odload changes the audited validation branch and PE checksum. Its Authenticode signature is invalidated. The exception covers failures of that validation call, not just the custom HAL; it does not preserve normal Microsoft trust validation. No kernel/CI.dll patch is used. Twenty-four isolated x86 execution cases and two altered-source rejection checks passed.

The isolated WinPE trial had only a new marked helper attached. With TESTSIGNING off in BCD, the alternate loader, executing kernel and all five TSC HAL calls were observed. Its i486 probe created the 96 MiB pagefile and recorded advancing ticks. The native CI query returned STATUS_UNSUCCESSFUL, so the full probe did not pass and no native TESTSIGN bit is claimed. Read-only Microsoft-symbol-based inspection found g_CiEnabled=0 and all three CI callbacks null; the exact relocated stock query wrapper returns that status for a null callback. This is an unavailable query, not evidence of a HAL boot failure. Winlogon also loaded the persistent deadline correction. The original helper/config and installed-disk size, modification time and head/tail identity were preserved; the candidate ISO was independently rehashed. The isolated VM was then closed.

The installed-system trial uses a separate helper with a new BCD entry and the same installed NTFS disk. Application device points to the helper's odload.exe, while osdevice/systemroot still select installed Windows. The original loader, original BCD entry, original helper and original VM configuration remain intact. All unrelated FAT files, both FAT copies, MBR/GRUB and the entire new helper readback were verified. A private build-verifier bookkeeping failure was fixed before booting; no rejected copy was used. No NTFS writes were performed by preparation. The new VM was started at 20:52:57 EDT; its alternate branch, mapped kernel and TSC HAL were observed at 20:55:32. Login/desktop and reboot validation are still pending, tracked separately in the runtime report.

This trial does not establish a repair-free clean installation or bare-metal compatibility. The main candidate ISO still has TESTSIGNING enabled and is unchanged. No further disk/ISO deletion occurred. Never run the original and installed-trial VMs simultaneously because they reference the same installed OS disk.

## Fuentes / Sources

Original implementation reference: [wj32/PatchPae2](https://github.com/wj32/PatchPae2). Public symbol identity and exact relocated disassembly are recorded in integrity-runtime-audit.json. Native query and bit definitions: [Microsoft NtQuerySystemInformation](https://learn.microsoft.com/en-us/windows/win32/api/winternl/nf-winternl-ntquerysysteminformation). The Windows 7 caveat for nointegritychecks was tested with this exact chain, not assumed from documentation.
'''
(ROOT/'NO-TESTMODE-IMPLEMENTATION-20261021.md').write_text(doc,encoding='utf-8')
if ci_off:
    addition='''## Comprobación posterior del estado real / Live-state verification

A las 21:00:39 EDT se confirmó TESTSIGNING apagado en el estado real del Windows instalado. El kernel tiene g_CiEnabled=1 y callbacks CI inicializados; no se debe extrapolar a él el resultado de WinPE. La CI.dll cargada coincide con su binario original SHA256 26be0a2fff2db2b124d5a8449cc03b97bfbe1d6cab7dd4c95f8fedb875431c2c y símbolos públicos exactos. Se verificaron cabecera, dirección del callback CiQueryInformation y su fragmento completo reubicado. g_CiOptions contiene 0x4. En este build el bit INTERNO TESTSIGN es 0x08, distinto de 0x02 en la salida pública de la consulta. Se contrastó la conversión mediante el código exacto y dos ejecuciones Unicorn fuera de la VM: 0x4 → salida 0, control 0xc → salida 2. No se invocó la consulta desde el invitado ni se escribió en su memoria. Es una comprobación del estado real mediante lectura host, no un cambio cosmético de la marca.

At 21:00:39 EDT, live installed-system state confirmed TESTSIGNING off. Its initialized CI callback and exact relocated stock code were verified against Microsoft symbols. The internal g_CiOptions value is 0x4; this build tests internal mask 0x08 before setting public output mask 0x02. Two isolated replays of the exact stock conversion produced 0 for the live 0x4 value and 2 for the 0xc positive control. No guest API invocation or guest-memory write is claimed. The kernel's CI-enabled byte remains 1; the earlier WinPE unavailable-query result must not be extrapolated to installed Windows. Runtime checks still do not establish desktop/login or clean-install success.

La espera posterior se muestreó en CI.dll!Reduce, RVA 0x52350, una rutina de aritmética multiprecisión con mul/adc y contador negativo de palabras que progresa hacia cero. Se conservan muestras de CPU y pila. No se ha demostrado un bucle infinito ni se ha parcheado la criptografía para evitar la espera.

'''
    path=ROOT/'NO-TESTMODE-IMPLEMENTATION-20261021.md';text=path.read_text(encoding='utf-8');title,rest=text.split('\n',1)
    path.write_text(title+'\n\n'+addition+rest.lstrip('\n'),encoding='utf-8')
shutil.copy2(ROOT/'NO-TESTMODE-IMPLEMENTATION-20261021.md',ROOT/'documentation-windows7-20261021/NO-TESTMODE-IMPLEMENTATION-20261021.md')
headers={
'DOCUMENTATION-ES-20261021.md':'''## Estado actual — cargador alternativo implementado y en validación

La prueba WinPE ya cargó nuestra HAL TSC con TESTSIGNING apagado en BCD, creó el pagefile y avanzó el reloj. Su consulta nativa de indicadores no está disponible: se verificaron callbacks CI nulos, y no se afirma que la sonda completa haya pasado. Ya arrancó una segunda prueba del Windows instalado desde un auxiliar separado: odload y HAL se observaron en RAM. La entrada, configuración y auxiliar originales están conservados; la candidata de instalación permanece intacta. Inicio de sesión, escritorio sin Test Mode y reinicios de esta segunda prueba aún no están validados. Ver NO-TESTMODE-IMPLEMENTATION-20261021.md; los estados inferiores describen hitos anteriores.

''',
'DOCUMENTATION-EN-20261021.md':'''## Current state — alternate loader implemented, runtime validation in progress

Isolated WinPE loaded the TSC HAL with TESTSIGNING off in BCD, created its pagefile and advanced the clock. Its native CI query is unavailable because its verified CI callbacks are null; the full probe is not claimed to pass. A separate helper now boots the installed-OS trial; odload and the patched HAL were observed in RAM. Original entry/config/helper and the main candidate ISO remain preserved. Login/desktop without Test Mode and reboot validation are still pending. See NO-TESTMODE-IMPLEMENTATION-20261021.md; lower entries are historical milestones.

''',
'NO-TESTMODE-RESEARCH-20261021.md':'''## Actualización de implementación / Implementation update

La ruta A ya está implementada en copias separadas. WinPE arrancó con la HAL modificada y TESTSIGNING apagado en BCD; se explicó la consulta CI no disponible sin fingir un resultado positivo. También está en marcha la prueba del Windows instalado desde un auxiliar alternativo, con odload/HAL observados en RAM. Ver NO-TESTMODE-IMPLEMENTATION-20261021.md. Las afirmaciones inferiores «no se ha generado» y «ninguna ruta validada» corresponden a la investigación anterior; no describen el estado actual. Installed login/reboot and a clean installation remain unvalidated.

''',
'NO-TESTMODE-TRIAL-20261021.md':'''## Resultado posterior / Subsequent result

WinPE cargó la HAL, creó el pagefile y avanzó el reloj. La sonda completa no pasó: el callback de consulta CI es nulo y la consulta devuelve 0xc0000001. Se verificó la causa mediante símbolos y memoria de solo lectura. Se cerró esa VM; ya se ejecuta una segunda prueba con el Windows instalado. WinPE loader/HAL boot succeeded; the native CI flag query is unavailable, not reported as a pass. See NO-TESTMODE-IMPLEMENTATION-20261021.md for the complete bilingual record.

'''}
for name,header in headers.items():
    if ci_off:header=header.replace('Inicio de sesión, escritorio sin Test Mode y reinicios de esta segunda prueba aún no están validados.', 'El estado real de CI.dll ya confirma Test Mode apagado; inicio de sesión/escritorio y reinicios de esta segunda prueba aún no están validados.').replace('Login/desktop without Test Mode and reboot validation are still pending.', 'Live CI.dll state confirms Test Mode off; login/desktop and reboot validation are still pending.')
    path=ROOT/name;text=path.read_text(encoding='utf-8-sig');title,rest=text.split('\n',1)
    if header.split('\n',1)[0] not in text:path.write_text(title+'\n\n'+header+rest.lstrip('\n'),encoding='utf-8')
    elif ci_off:
        text=text.replace('Inicio de sesión, escritorio sin Test Mode y reinicios de esta segunda prueba aún no están validados.', 'El estado real de CI.dll ya confirma Test Mode apagado; inicio de sesión/escritorio y reinicios de esta segunda prueba aún no están validados.').replace('Login/desktop without Test Mode and reboot validation are still pending.', 'Live CI.dll state confirms Test Mode off; login/desktop and reboot validation are still pending.')
        path.write_text(text,encoding='utf-8')
    shutil.copy2(path,ROOT/'documentation-windows7-20261021'/name)
print(json.dumps({'recorded':True,'winpe_loader_hal_boot_passed':True,'native_ci_query_unavailable':True,
    'installed_trial_started':True,'installed_desktop_validated':False,'clean_install_validated':False}))
