"""Compare observation bounds, not fabricated exact desktop-arrival timings."""
from pathlib import Path
import datetime,json,shutil
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'work/no-testmode-installed'
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def date(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
def elapsed(start,end):return round((date(end)-date(start)).total_seconds(),3)
def label(seconds):
    n=round(seconds);return f'{n//60} min {n%60:02d} s'
maint=ROOT/'work/winlogon-integration/maintenance'
oldrun=read(maint/'overdrive-reboot.json');oldwl=read(maint/'loaded-winlogon-verification.json')
oldconfirmation=read(maint/'post-repair-desktop-confirmation.json')
run=read(OUT/'run.json');wl=read(OUT/'loaded-winlogon.json');visual=read(OUT/'desktop-visual.json')
desktop_bound=visual.get('first_observed_no_later_than_utc',visual['observed_utc'])
rows=[{'trial':'Earlier persistent Winlogon boot, TESTSIGNING on','host_pid':oldrun['pid'],
    'start_utc':oldrun['started_utc'],'winlogon_observed_utc':oldwl['observed_utc'],
    'seconds_to_winlogon_observation':elapsed(oldrun['started_utc'],oldwl['observed_utc']),
    'desktop_evidence':'User confirmation recorded later; includes unknown reporting delay',
    'desktop_confirmation_recorded_utc':oldconfirmation['recorded_utc'],
    'seconds_to_desktop_confirmation_record':elapsed(oldrun['started_utc'],oldconfirmation['recorded_utc']),
    'exact_desktop_arrival_measured':False},
    {'trial':'Alternate-loader boot, TESTSIGNING off','host_pid':run['pid'],
    'start_utc':run['started_utc'],'winlogon_observed_utc':wl['observed_utc'],
    'seconds_to_winlogon_observation':elapsed(run['started_utc'],wl['observed_utc']),
    'desktop_evidence':'Direct visual observation; full native screenshot preserved separately',
    'desktop_observed_no_later_than_utc':desktop_bound,
    'seconds_to_desktop_observation_bound':elapsed(run['started_utc'],desktop_bound),
    'exact_desktop_arrival_measured':False}]
report={'recorded_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'trials':rows,
    'times_are_wall_clock_observation_upper_bounds':True,'continuous_video_stopwatch_used':False,
    'controlled_performance_comparison':False,'loader_caused_slowdown_proven':False,'world_record_claimed':False,
    'host_load_emulator_speed_polling_and_cache_not_controlled':True,
    'external_context':'NTDEV interview/demo of heavily reduced Windows 7 at 5 MHz; reported over 28 minutes; not directly comparable',
    'external_source':'https://www.tomshardware.com/news/windows-7-runs-at-5-mhz'}
(OUT/'boot-time-comparison.json').write_text(json.dumps(report,indent=2)+'\n')
doc=f'''# Comparación de arranques / Boot-time comparison

| Prueba / Trial | Winlogon observado / observed | Escritorio / desktop evidence bound |
| --- | --- | --- |
| Test Mode activado / enabled, PID {oldrun['pid']} | {label(rows[0]['seconds_to_winlogon_observation'])} | {label(rows[0]['seconds_to_desktop_confirmation_record'])}, registro de confirmación del usuario / recorded user confirmation |
| Cargador alternativo, Test Mode apagado / alternate loader, disabled, PID {run['pid']} | {label(rows[1]['seconds_to_winlogon_observation'])} | {label(rows[1]['seconds_to_desktop_observation_bound'])}, observación visual directa / direct visual observation |

## Español

Los valores son tiempo real del anfitrión hasta una observación, no el instante exacto en que apareció cada componente. El arranque anterior empezó a las 14:37:12 EDT; Winlogon se verificó a las 14:50:36 y se registró la confirmación del usuario a las 14:54:07. Esa última diferencia incluye una demora de comunicación desconocida. No se obtuvo una captura independiente nueva de aquel escritorio.

La prueba nueva empezó a las 20:52:57 EDT. Winlogon se verificó a las 21:10:51 y el escritorio ya era visible antes de las 21:21:00.345. La captura nativa completa se guardó a las 21:24:25: no se debe usar esa hora posterior como el instante de llegada al escritorio. La lectura host de CI.dll confirmó Test Mode apagado, y no hubo parche en RAM. La VM estuvo ejecutándose mientras se hacían observaciones y se preparaba documentación; no es una prueba de rendimiento controlada ni demuestra que el cargador nuevo cause la diferencia.

La primera instalación/OOBE con reparaciones y pausas queda fuera de esta comparación de arranques normales. Tampoco se confunde la prueba WinPE de unos 14 minutos con un arranque del Windows instalado. Los intentos detenidos en recuperación o rechazo de firma no cuentan como arranques completos.

No se afirma récord mundial. Como contexto, la [entrevista y demostración de NTDEV](https://www.tomshardware.com/news/windows-7-runs-at-5-mhz), publicada el 26 de diciembre de 2022, describe más de 28 minutos con Windows 7 a 5 MHz, en una configuración muy recortada. Su metodología y su interfaz no son equivalentes a este escritorio con Explorer/Inicio. El tiempo de este experimento tampoco puede extrapolarse directamente a una placa física: el modo intérprete y la velocidad efectiva de 86Box dependen del anfitrión.

## English

These are host wall-clock observation bounds, not exact component/desktop arrival times. The earlier desktop endpoint is a later user-confirmation record with unknown reporting delay. The new desktop was directly observed by 21:21:00 EDT; the later 21:24:25 native screenshot is supporting evidence, not the boot endpoint. Both runs loaded the persistent Winlogon patch; the new run also confirmed live Test Mode off without a RAM repair.

Sampling intervals, host load, cache state and effective interpreted emulation speed were not controlled. The numbers do not establish a loader-induced performance regression. Installation/OOBE, WinPE and failed recovery/signature-rejection trials are separate. No worldwide record or bare-metal timing is claimed; the NTDEV interview/demo is contextual, not an equivalent benchmark.
'''
(ROOT/'BOOT-TIME-COMPARISON-20261021.md').write_text(doc,encoding='utf-8')
shutil.copy2(ROOT/'BOOT-TIME-COMPARISON-20261021.md',ROOT/'documentation-windows7-20261021/BOOT-TIME-COMPARISON-20261021.md')
print(json.dumps({'comparison_recorded':True,'current_desktop_bound':label(rows[1]['seconds_to_desktop_observation_bound']),
    'earlier_desktop_confirmation_bound':label(rows[0]['seconds_to_desktop_confirmation_record']),'world_record_claimed':False}))
