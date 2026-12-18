"""Record implementation/observations without claiming an unperformed login."""
from pathlib import Path
import datetime,json,shutil
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'work/no-testmode-trial'
build=json.loads((OUT/'build.json').read_text())
patch=json.loads((OUT/'loader-patch.json').read_text())
run=json.loads((OUT/'run.json').read_text(encoding='utf-8-sig'))
runtime=json.loads((OUT/'runtime.json').read_text()) if (OUT/'runtime.json').exists() else {}
assert not build['installed_os_disk_connected'] and not patch['guest_disk_modified']
status=json.loads((ROOT/'implementation-status.json').read_text(encoding='utf-8-sig'))
status['updated_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
status['implemented']['no_testmode_isolated_winpe']={
    'implemented':True,'vm':build['vm'],'iso':build['iso'],'iso_sha256':build['iso_sha256'],
    'testsigning':False,'nointegritychecks':True,'alternate_loader_sha256':patch['output_sha256'],
    'isolated_execution_tests':len(patch['isolated_execution_tests']),'negative_tests':patch['negative_source_tests'],
    'installed_disk_connected':False,'installed_disk_modified':False,'candidate_iso_modified':False,
    'native_probe_passed':runtime.get('native_probe_passed',False),
    'loader_seen_in_ram':runtime.get('loader_seen_at_any_observation',runtime.get('trial_loader_seen_in_ram',False)),
    'custom_hal_observed':bool(runtime.get('loaded_custom_hal_matches'))}
status['runtime']['pid']=run['pid']
status['runtime']['stage']='Separate WinPE trial implemented and running with TESTSIGNING off and alternate x86 winload. Only a new marked helper disk is connected. Existing installed OS remains stopped with its original TESTSIGNING-on BCD. Native probe result pending; no installed-system or clean-install success claimed.'
if runtime.get('loaded_custom_hal_matches'):
    status['runtime']['stage']='Isolated no-TESTSIGNING WinPE trial passed the loader/HAL barrier: patched TSC HAL and all five calls verified in RAM; kernel and smss observed. Native code-integrity probe is still pending. Installed OS disk and candidate remain unchanged.'
if runtime.get('native_probe_passed'):
    status['runtime']['stage']='Isolated WinPE native probe passed with TESTSIGNING reported off, clock progress and helper pagefile. Custom HAL verified in RAM. This is not installed Windows login/reboot or clean-install validation.'
status['validation']['no_testmode_isolated_winpe_probe_passed']=runtime.get('native_probe_passed',False)
(ROOT/'implementation-status.json').write_text(json.dumps(status,indent=2)+'\n',encoding='utf-8')
doc='''# Prueba aislada sin Test Mode / Isolated no-Test-Mode trial

## Español

Se implementó la primera fase del plan en una VM separada: HOT-433A, Pentium OverDrive 83 MHz, 256 MiB, intérprete y 86Box 6.0 build 9001. Solo se conecta un auxiliar FAT16 nuevo de 256 MiB, con el mismo marcador para crear un pagefile de 96 MiB. El disco de Windows instalado no está en su configuración. El BCD de la instalación anterior conserva Test Mode activado; su HAL y Winlogon permanentes no se han vuelto a editar.

Se exportó únicamente el índice 2 de nuestro WinPE parcheado a un WIM privado de un índice. Su cargador original se conserva. Se añadió odload.exe con el cambio de rama auditado de PatchPae2 y checksum recalculado; su firma original queda invalidada, no es un archivo firmado por Microsoft. La excepción abarca los fallos de esa llamada de validación, no solo la HAL. La nueva ISO usa TESTSIGNING=0, nointegritychecks=1 y recoveryenabled=0. No se ha cambiado la candidata de instalación.

El parche pasó 24 ejecuciones aisladas (tres bases, cuatro NTSTATUS y binarios original/modificado) y dos rechazos de entradas alteradas. Se verificaron el WIM, las copias de odload/probe/winpeshl, la conservación del winload original y los hashes de WIM/BCD/BOOTMGR leídos dentro de la ISO. La verificación de recursos WIM no dispone de una tabla de integridad adicional en esta exportación; el resultado del verificador y las comparaciones de lectura se conservan por separado.

La sonda odprobe.exe se compiló para i486 sin CRT/SSE/MMX. Busca solo el auxiliar marcado, crea allí el pagefile mediante wpeutil, consulta NtQuerySystemInformation(SystemCodeIntegrityInformation), registra CodeIntegrityOptions y cuatro muestras del reloj y muestra su resultado. [Microsoft documenta el bit TESTSIGN 0x02](https://learn.microsoft.com/en-us/windows/win32/api/winternl/nf-winternl-ntquerysysteminformation). El registro ODPROBE.LOG se escribe solo en ese auxiliar nuevo. Si la consulta no está disponible o falla, la prueba no se marca como superada.

El observador host solo tiene permisos de lectura de memoria. Identifica la rama del cargador en RAM, la HAL TSC y sus cinco llamadas, lee ODPROBE.LOG y vuelve a comparar la configuración y el auxiliar originales, además de tamaño/mtime/cabecera/cola del disco instalado. No usa parches en RAM. Su resultado actual está en work/no-testmode-trial/runtime.json; el estado del arranque se registra allí por separado. Hasta una sonda positiva no se da por validado ni siquiera WinPE. Una sonda positiva tampoco demostraría primer login, reinicios del sistema instalado ni instalación desde disco vacío.

## English

The initial plan phase is implemented in a separate HOT-433A / Pentium OverDrive 83 MHz / 256 MiB interpreter VM on 86Box 6.0 build 9001. Only a new 256 MiB marked FAT16 helper is attached. The installed Windows disk is absent from the configuration. Original installed BCD remains TESTSIGNING-on; installed HAL/Winlogon and the candidate ISO are unchanged.

A private single-index WinPE WIM preserves its original winload and adds odload.exe with the audited validation-call branch and updated PE checksum. Its source signature is invalidated; this is not a Microsoft-signed replacement or a HAL-only exception. Private DVD BCD sets TESTSIGNING=0, nointegritychecks=1 and recoveryenabled=0. Twenty-four isolated x86 execution cases and two negative source guards passed. WIM resource verification and exact component/embedded ISO readbacks passed; this exported WIM lacks an additional integrity table.

The i486 probe writes only to the new marked helper, creates its pagefile, queries native code-integrity flags and samples the clock. The read-only host observer checks the loaded loader/HAL, helper log and unchanged original artifacts. Runtime results are separate in runtime.json; no WinPE success is claimed before the native probe passes. Even a positive result would not establish installed Windows login/reboot success or a repair-free clean installation.

## Files / Archivos

Scripts: patch_trial_winload.py, prepare_no_testmode_wim.py, build_no_testmode_probe.sh, finish_no_testmode_wim.py, build_no_testmode_trial.py, observe_no_testmode_trial.py. Sources/reports: work/no-testmode-trial/. VM: vm/no-testmode-winpe/. No new 20 GiB OS disk was created.
'''
(ROOT/'NO-TESTMODE-TRIAL-20261021.md').write_text(doc,encoding='utf-8')
shutil.copy2(ROOT/'NO-TESTMODE-TRIAL-20261021.md',ROOT/'documentation-windows7-20261021/NO-TESTMODE-TRIAL-20261021.md')
print(json.dumps({'implementation_recorded':True,'native_probe_passed':runtime.get('native_probe_passed',False),
    'installed_disk_connected':False,'clean_installation_validated':False}))
