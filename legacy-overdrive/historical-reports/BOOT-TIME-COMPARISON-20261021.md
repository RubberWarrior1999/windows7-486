> Historical cumulative report. Earlier pending statements describe earlier stages; see ../README.md and the repository root for the final scope.

# Comparación de arranques / Boot-time comparison

| Prueba / Trial | Winlogon observado / observed | Escritorio / desktop evidence bound |
| --- | --- | --- |
| Test Mode activado / enabled, PID 9624 | 13 min 24 s | 16 min 55 s, registro de confirmación del usuario / recorded user confirmation |
| Cargador alternativo, Test Mode apagado / alternate loader, disabled, PID 26176 | 17 min 54 s | 28 min 03 s, observación visual directa / direct visual observation |

## Español

Los valores son tiempo real del anfitrión hasta una observación, no el instante exacto en que apareció cada componente. El arranque anterior empezó a las 14:37:12 EDT; Winlogon se verificó a las 14:50:36 y se registró la confirmación del usuario a las 14:54:07. Esa última diferencia incluye una demora de comunicación desconocida. No se obtuvo una captura independiente nueva de aquel escritorio.

La prueba nueva empezó a las 20:52:57 EDT. Winlogon se verificó a las 21:10:51 y el escritorio ya era visible antes de las 21:21:00.345. La captura nativa completa se guardó a las 21:24:25: no se debe usar esa hora posterior como el instante de llegada al escritorio. La lectura host de CI.dll confirmó Test Mode apagado, y no hubo parche en RAM. La VM estuvo ejecutándose mientras se hacían observaciones y se preparaba documentación; no es una prueba de rendimiento controlada ni demuestra que el cargador nuevo cause la diferencia.

La primera instalación/OOBE con reparaciones y pausas queda fuera de esta comparación de arranques normales. Tampoco se confunde la prueba WinPE de unos 14 minutos con un arranque del Windows instalado. Los intentos detenidos en recuperación o rechazo de firma no cuentan como arranques completos.

No se afirma récord mundial. Como contexto, la [entrevista y demostración de NTDEV](https://www.tomshardware.com/news/windows-7-runs-at-5-mhz), publicada el 26 de diciembre de 2022, describe más de 28 minutos con Windows 7 a 5 MHz, en una configuración muy recortada. Su metodología y su interfaz no son equivalentes a este escritorio con Explorer/Inicio. El tiempo de este experimento tampoco puede extrapolarse directamente a una placa física: el modo intérprete y la velocidad efectiva de 86Box dependen del anfitrión.

## English

These are host wall-clock observation bounds, not exact component/desktop arrival times. The earlier desktop endpoint is a later user-confirmation record with unknown reporting delay. The new desktop was directly observed by 21:21:00 EDT; the later 21:24:25 native screenshot is supporting evidence, not the boot endpoint. Both runs loaded the persistent Winlogon patch; the new run also confirmed live Test Mode off without a RAM repair.

Sampling intervals, host load, cache state and effective interpreted emulation speed were not controlled. The numbers do not establish a loader-induced performance regression. Installation/OOBE, WinPE and failed recovery/signature-rejection trials are separate. No worldwide record or bare-metal timing is claimed; the NTDEV interview/demo is contextual, not an equivalent benchmark.
