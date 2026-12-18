"""Record WinRE identification separately from a normal TESTSIGNING-off boot."""
from pathlib import Path
import datetime,json,shutil
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'work/testsigning-off-20261021'
source=json.loads((OUT/'recovery-source-confirmed.json').read_text())
assert source['header_guid_present_in_live_guest_ram'] and source['image_count']==1
retry=json.loads((OUT/'normal-retry.json').read_text(encoding='utf-8-sig'))
status=json.loads((ROOT/'implementation-status.json').read_text())
status['updated_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
status['implemented']['installed_testsigning_trial'].update(first_attempt_loaded_winre=True,
    normal_retry_pid=retry['pid'],winre_wim_guid=source['guid'])
status['runtime']['pid']=retry['pid']
status['runtime']['stage']='TESTSIGNING remains off in installed BCD. First attempt loaded installed WinRE, identified by an exact WIM GUID match in RAM, and was paused/closed before a recovery OS was observed running. A fresh retry is awaiting selection of Start Windows Normally. No signature error, successful normal boot or missing watermark is established yet.'
(ROOT/'implementation-status.json').write_text(json.dumps(status,indent=2)+'\n')
es='''## Diagnóstico del mensaje «Windows is loading files» en la prueba sin Test Mode

El primer intento (PID 17012) cargó WinRE del disco instalado, no se cuenta como arranque normal exitoso. Se leyó solo la cabecera de /Recovery/13dfe082-c264-11f1-8231-a6b04a391022/Winre.wim mediante loop NTFS de solo lectura: GUID b33d0860-544e-4553-bc30-83517e7bac73, una imagen. Ese GUID coincidió con las cabeceras WIM en RAM. La HAL modificada y un kernel ejecutándose no se observaron en las muestras. Se pausó 86Box y se cerró esa carga antes de observar un sistema de recuperación ejecutándose; no se lanzó una reparación automática mediante la interfaz.

Se reabrió la misma VM a las 15:16:09 EDT, PID 12908, conservando TESTSIGNING apagado y todas las demás opciones BCD. Se pidió al usuario elegir «Start Windows Normally» si aparece Windows Error Recovery. Todavía no se ha establecido la causa de entrar en recuperación: no debe atribuirse sin evidencia a un rechazo de firma ni contarse como validación de Test Mode apagado. Ver recovery-source-confirmed.json, boot-source.json y normal-retry.json en work/testsigning-off-20261021.

'''
en='''## Diagnosing “Windows is loading files” during the TESTSIGNING-off trial

The first attempt (PID 17012) loaded installed WinRE; it is not a successful normal boot. Only the header of /Recovery/13dfe082-c264-11f1-8231-a6b04a391022/Winre.wim was read using a read-only NTFS loop: GUID b33d0860-544e-4553-bc30-83517e7bac73, one image. That GUID matched WIM headers in guest RAM. Neither the modified HAL nor a running kernel was observed in these samples. 86Box was paused and that load was closed before a recovery OS was observed running; no automatic repair was launched through the interface.

The same VM was reopened at 15:16:09 EDT, PID 12908, keeping TESTSIGNING off and all other BCD options unchanged. The user was asked to select Start Windows Normally if Windows Error Recovery appears. The reason recovery was selected is not established: do not infer a signature rejection or count this as successful validation with Test Mode off. See recovery-source-confirmed.json, boot-source.json and normal-retry.json in work/testsigning-off-20261021.

'''
for name,note in [('DOCUMENTATION-ES-20261021.md',es),('DOCUMENTATION-EN-20261021.md',en)]:
    path=ROOT/name;old=path.read_text(encoding='utf-8-sig')
    if note.splitlines()[0] not in old:
        first,rest=old.split('\n',1);path.write_text(first+'\n\n'+note+rest.lstrip('\n'),encoding='utf-8')
    shutil.copy2(path,ROOT/'documentation-windows7-20261021'/name)
print('WinRE attempt identified; normal TESTSIGNING-off boot remains pending.')
