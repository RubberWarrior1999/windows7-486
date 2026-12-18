"""Promote current restored state and research report into bilingual docs."""
from pathlib import Path
import json,shutil
ROOT=Path(__file__).resolve().parent
status=json.loads((ROOT/'implementation-status.json').read_text(encoding='utf-8-sig'))
assert status['implemented']['installed_testsigning_trial']['settings_restored']
audit=json.loads((ROOT/'work/no-testmode-research/loader-signature-audit.json').read_text())
assert audit['symbol_match'] and not audit['modified_pe_written']
notes={
'DOCUMENTATION-ES-20261021.md':'''## Estado posterior — firma de la HAL rechazada; configuración original recuperada

La prueba normal con TESTSIGNING apagado mostró 0xc0000428 en halacpi-tsc.dll. La recuperación automática había cargado WinRE, no el escritorio; no se trazó su instrucción de bloqueo. El BCD original quedó restaurado byte por byte (TESTSIGNING y recoveryenabled activados) el 21 de octubre a las 20:00:59 EDT. La VM está apagada durante la investigación; no hay un nuevo arranque al escritorio que registrar después de esta restauración. El primer escritorio y el reinicio exitoso anteriores siguen siendo resultados válidos con Test Mode.

Se investigaron dos vías y se contrastó el cargador x86 exacto con código fuente primario y símbolos de Microsoft. No se ha instalado un cargador alternativo ni cambiado la ISO. Ver NO-TESTMODE-RESEARCH-20261021.md para el plan concreto, direcciones verificadas, alcance de la validación de firmas, prueba WinPE aislada y alternativa de temporizador en el emulador. Las entradas inferiores sobre TESTSIGNING apagado describen pruebas históricas; el estado actual es el restaurado.

''',
'DOCUMENTATION-EN-20261021.md':'''## Subsequent status — HAL signature rejected; original configuration restored

Normal boot with TESTSIGNING off showed 0xc0000428 for halacpi-tsc.dll. Automatic recovery had loaded WinRE rather than the desktop; its stalled instruction was not traced. The original BCD was restored byte-for-byte with TESTSIGNING and recoveryenabled on at 20:00:59 EDT, October 21. The VM is stopped during research; no new post-restoration desktop boot is claimed. Earlier first-desktop and successful-reboot milestones remain valid with Test Mode enabled.

Two alternatives were researched and the exact x86 loader was audited against primary source and matching Microsoft symbols. No alternate loader was installed and the candidate ISO was not changed. See NO-TESTMODE-RESEARCH-20261021.md for verified addresses, integrity-validation scope, an isolated WinPE experiment and the emulator-timer alternative. Earlier TESTSIGNING-off entries are historical trials; the current settings are restored.

'''}
for name,note in notes.items():
    path=ROOT/name;old=path.read_text(encoding='utf-8-sig')
    if note.splitlines()[0] not in old:
        first,rest=old.split('\n',1);path.write_text(first+'\n\n'+note+rest.lstrip('\n'),encoding='utf-8')
    shutil.copy2(path,ROOT/'documentation-windows7-20261021'/name)
shutil.copy2(ROOT/'NO-TESTMODE-RESEARCH-20261021.md',ROOT/'documentation-windows7-20261021/NO-TESTMODE-RESEARCH-20261021.md')
print('Restored state and BIOS x86 research recorded in both languages.')
