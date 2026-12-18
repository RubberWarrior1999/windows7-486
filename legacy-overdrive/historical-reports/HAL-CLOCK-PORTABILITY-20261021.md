> Historical cumulative report. Earlier pending statements describe earlier stages; see ../README.md and the repository root for the final scope.

# Frecuencia de CPU y posible 486 / CPU frequency and a possible 486 port

## Español

Esta es una nota de diseño futuro; no se ha cambiado la CPU ni la HAL de la prueba de 83 MHz. La HAL actual usa cinco llamadas a un shim RDTSC con `((TSC * 184488345) >> 32) & 0xffffff`, calibrado para 83.333.333 Hz y un contador PM de 3.579.545 Hz. Fuente exacta: hal-tsc-patch.json y patch_hal.py.

Para un OverDrive «63» a 62.500.000 Hz, el multiplicador calculado por la misma fórmula sería 245984459. Mantener el factor de 83 MHz produciría aproximadamente el 75 % del ritmo esperado del contador. Cambiar de frecuencia requiere regenerar/verificar las HAL relevantes y comprobar reloj, calibración, timeouts y arranque; no se ha ejecutado esa variante. En un modelo limitado únicamente por CPU, 83,3/62,5 implica 1,333 veces el tiempo: 28 minutos pasarían a unos 37 minutos. Es solo una estimación condicional; también cambian bus/memoria y la velocidad efectiva del emulador.

Para un Intel 486, el shim actual necesita una fuente de tiempo distinta. El TSC/RDTSC se introdujo con el Pentium, según el [manual de Intel](https://www.intel.com/content/dam/support/us/en/documents/processors/pentium4/sb/253669.pdf). RDTSC es una dependencia de esta implementación; un diseño distinto de HAL puede usar otro contador.

La ruta de emulador sería implementar un dispositivo PM ACPI real en 86Box y ensayar las lecturas de la HAL original. Los [temporizadores de 86Box](https://86box.readthedocs.io/en/v5.0/dev/api/timer.html) proporcionan una referencia de arquitectura, pero falta diseñar/verificar el dispositivo en nuestra rama 6.0. La tabla ACPI debe describir un puerto que tenga un contador detrás; hoy PM_TMR_BLK y PM_TMR_LEN son cero. Esto sería asistencia del emulador y no demostraría que la HOT-433A física disponga de ese contador. Una HAL basada en PIT requiere diseñar el arranque temprano, extensiones del contador y calibración sin dependencias circulares; no está implementada.

CX8 exige conservar la semántica atómica de comparación/intercambio de ocho bytes en todas las rutas realmente utilizadas: cargador, kernel, HAL, bibliotecas y controladores. Un sistema uniprocesador también tiene interrupciones, cambios de hilo y excepciones; no basta con considerar solo ejecución de dos núcleos. El arreglo heap/IFEO actual no demuestra una sustitución general de CMPXCHG8B. Además habría que auditar CPUID, accesos MSR y otras instrucciones según el 486 concreto. No se ha demostrado compatibilidad Windows 7/486 ni un tiempo de arranque para esa CPU.

## English

This is future design work; the running 83 MHz CPU/HAL was not changed. The current five-call TSC shim is frequency-specific. Its multiplier is 184488345 for 83,333,333 Hz; the corresponding value for 62,500,000 Hz would be 245984459. Using the original multiplier at the lower clock would yield about 75% of the expected PM-counter rate. The conditional CPU-only timing ratio is 1.333; it is not a measured boot prediction.

Intel documents the TSC as a Pentium introduction. An Intel 486 port therefore needs another time source for this HAL implementation. An emulated ACPI PM-counter device could support the original HAL, but device/port/FADT/early-boot validation is unimplemented and cannot establish physical HOT-433A support. A PIT-based design also needs correct rollover, early initialization and calibration.

General CX8 replacement must preserve eight-byte atomic semantics across all exercised components, including interrupt, thread-switch and exception behavior on a uniprocessor. The existing heap workaround does not prove such a general fallback. CPUID, MSR paths and other instructions must also be audited for the exact 486. No Windows 7/486 compatibility, benchmark or record is claimed.
