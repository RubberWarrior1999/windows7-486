"""Record this installed-disk-only TESTSIGNING trial; no clean-install claim."""
from pathlib import Path
import datetime,json,shutil
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'work/testsigning-off-20261021'
applied=json.loads((OUT/'apply.json').read_text())
boot=json.loads((OUT/'boot.json').read_text(encoding='utf-8-sig'))
assert applied['completed'] and applied['bytes_written']==1 and applied['entire_helper_readback_verified']
status=json.loads((ROOT/'implementation-status.json').read_text())
status['updated_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
status['implemented']['installed_testsigning_trial']={
    'enabled':False,'bcd_element':'16000049',
    'bcd_backup':'work/testsigning-off-20261021/BCD-before',
    'all_other_bcd_elements_unchanged':True,'nointegritychecks':False,
    'iso_changed':False,'reboot_validation_pending':True}
status['runtime']['pid']=boot['pid']
status['runtime']['stage']='Installed default loader TESTSIGNING disabled by an offline one-byte BCD change after user-confirmed clean shutdown. Fresh OverDrive boot is in progress; desktop without Test Mode is not yet verified. Candidate ISO and its BCD/templates retain TESTSIGNING enabled.'
status['validation']['testsigning_off_desktop_validated']=False
(ROOT/'implementation-status.json').write_text(json.dumps(status,indent=2)+'\n')
es='''## Prueba posterior: TESTSIGNING desactivado en la instalación existente

El usuario pidió desactivar Test Mode. Tras su apagado limpio y comprobar que 86Box había terminado, se leyó el BCD real de Boot/BCD en la partición FAT16 del disco auxiliar. Se guardó la copia BCD-before. Mediante libhivex de solo lectura se identificó el cargador predeterminado {13dfe081-c264-11f1-8231-a6b04a391022}, y se cambió únicamente el booleano 16000049 de 01 a 00. La edición afectó un byte del hive (offset 10732) y un byte del disco auxiliar (offset 102325228). Se compararon todas las opciones BCD y el disco auxiliar completo de 256 MiB: solo cambió ese byte. nointegritychecks permanece apagado; no se parcheó ningún ejecutable, no se ocultó cosméticamente la marca y no se modificó el anfitrión.

Nuevo arranque a las 15:08:56 EDT del 21 de octubre, PID anfitrión 17012, mismo OverDrive/interprete/placa/256 MiB, sin parche RAM. El resultado del arranque y la desaparición de la marca siguen pendientes. La candidata ISO y sus plantillas BCD aún llevan TESTSIGNING activado: este experimento solo cambia la instalación existente. No demuestra todavía que todos los componentes modificados puedan ejecutarse sin ese modo. Evidencia: work/testsigning-off-20261021/{extraction.json,hive-edit.json,apply.json,boot.json}. Script reversible: set_installed_testsigning.py.

'''
en='''## Subsequent trial: TESTSIGNING disabled on the existing installation

The user requested disabling Test Mode. Following user-confirmed clean shutdown and verification that 86Box had exited, the actual Boot/BCD on the helper disk's FAT16 partition was read and preserved as BCD-before. Read-only libhivex identified default loader {13dfe081-c264-11f1-8231-a6b04a391022}; only Boolean element 16000049 changed from 01 to 00. This edited one hive byte (offset 10732) and one helper-disk byte (offset 102325228). All BCD options and the complete 256 MiB helper disk were compared: only that byte changed. nointegritychecks remains off; no executable, cosmetic watermark patch or host setting was changed.

Fresh boot started October 21 at 15:08:56 EDT, host PID 17012, unchanged OverDrive/interpreter/board/256 MiB, with no RAM patch. Boot outcome and disappearance of the watermark remain pending. The candidate ISO and its BCD templates still enable TESTSIGNING: this trial modifies only the existing installation. It does not yet establish that all modified components run without that mode. Evidence: work/testsigning-off-20261021/{extraction.json,hive-edit.json,apply.json,boot.json}. Reversible script: set_installed_testsigning.py.

'''
for name,note in [('DOCUMENTATION-ES-20261021.md',es),('DOCUMENTATION-EN-20261021.md',en)]:
    path=ROOT/name;old=path.read_text(encoding='utf-8-sig')
    if note.splitlines()[0] not in old:
        first,rest=old.split('\n',1);path.write_text(first+'\n\n'+note+rest.lstrip('\n'),encoding='utf-8')
    shutil.copy2(path,ROOT/'documentation-windows7-20261021'/name)
print('Installed-only TESTSIGNING trial documented; runtime validation pending.')
