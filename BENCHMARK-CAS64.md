# Comparación medida: CAS64 directo frente al manejador #UD

En 86Box 6.0, con Intel DX4 a 100 MHz, intérprete, un procesador, 256 MiB y
el kernel RC4/CAS4 de r6, la ruta directa obtuvo **3.61–3.65×** frente a
ejecutar LOCK CMPXCHG8B y atender su excepción #UD. Se comprobó el resultado
de cada operación. La tabla principal incluye un desvío representativo completo:
JMP de entrada, guardado de EDI, ajuste del registro del operando, llamada al
dispatcher, restauración de EDI y RET. Los sitios con otras instrucciones
desplazadas pueden tener un coste distinto.

| Alineación | Comparación | Directo, µs/op | #UD, µs/op | Factor | Menos tiempo |
| --- | --- | ---: | ---: | ---: | ---: |
| 8 bytes | igual | 1.960 | 7.116 | 3.631× | 72.46% |
| 8 bytes | distinta | 1.950 | 7.107 | 3.645× | 72.57% |
| 4 bytes | igual | 1.960 | 7.079 | 3.612× | 72.32% |
| 4 bytes | distinta | 1.950 | 7.069 | 3.625× | 72.41% |


Cada valor es la mediana de cinco series de 2.000 operaciones. En total se
ejecutaron **80.000 operaciones en 40 series** en esta prueba y otras 80.000
en la medición separada del núcleo del dispatcher. La dirección alineada a cuatro
bytes tiene resto 4 módulo 8; ambos operandos caben en una página de RAM.

## Método

Un driver de diagnóstico generado desde fuentes ejecuta ambas rutas durante
DriverEntry, en la misma VM y el mismo arranque. Conserva los mismos registros
de entrada, operando, preparación del bucle y comprobaciones de resultado/ZF.
Las comparaciones iguales y distintas mantienen constante el valor de memoria;
la comparación fallida comprueba la recuperación de EDX:EAX. Alterna el orden
directo/#UD entre repeticiones para limitar el efecto del orden de ejecución.

La ruta directa usa el mismo emisor de dispatcher y primitiva que los drivers
r6. El otro camino contiene los bytes originales `F0 0F C7 0F` y vuelve por
el manejador KiTrap06 instalado. El contador registró 40.000 llamadas software
directas y cero llamadas nativas o de fallback en ese dispatcher. El modelo
DX4 carece de CMPXCHG8B nativo; las otras 40.000 operaciones recorren #UD.

La primera medición, sin el desvío representativo externo, dio estos resultados
para dispatcher y primitiva. Se conserva separada para distinguir ambos costes:

| Alineación | Comparación | Directo, µs/op | #UD, µs/op | Factor | Menos tiempo |
| --- | --- | ---: | ---: | ---: | ---: |
| 8 bytes | igual | 1.858 | 7.116 | 3.831× | 73.90% |
| 8 bytes | distinta | 1.810 | 7.069 | 3.906× | 74.40% |
| 4 bytes | igual | 1.820 | 7.079 | 3.890× | 74.29% |
| 4 bytes | distinta | 1.810 | 7.069 | 3.906× | 74.40% |


El reloj utilizado es KeQueryPerformanceCounter de la HAL invitada, basado
en PIT, con frecuencia observada de **1.193.182 Hz**. Los tiempos son del
reloj del invitado emulado. Se incluye el coste común de preparar registros,
llamar y comprobar resultados; no se resta una estimación de ese coste.
La primera serie directa incluye la inicialización única de la caché de CPU.

El banco primero se validó ejecutando el DriverEntry completo en Unicorn con
QPC modelado: esos tiempos ficticios no se usaron como resultado. Después se
construyó un CD pequeño, se arrancó otra VM DX4 y se guardó un snapshot de RAM
solo de lectura cuando el driver había completado las 40 series. Se comprobaron
firma del bloque de resultados, bytes de ambas rutas, contadores, frecuencia,
metadatos de las muestras y ausencia de bugcheck. El instalador y el disco del
usuario no recibieron el driver de diagnóstico.

## Coste de memoria y almacenamiento

Para los 28 drivers optimizados, frente a sus originales exactos:

| Magnitud | Diferencia |
| --- | ---: |
| Tamaño neto de archivos PE | -35.42 KiB |
| Reserva virtual por SizeOfImage | +1352 KiB |
| Nuevas secciones no paginables, redondeadas a páginas | +228 KiB |

La reducción neta de archivos se debe a retirar certificados viejos y normalizar
el layout PE; no indica que el código añadido ocupe cero. La reserva virtual
incluye huecos entre secciones y no equivale a RAM física ocupada. Los 228 KiB
son una estimación por layout suponiendo que se cargaran todos los drivers;
no constituyen una medida del working set. Equivalen aproximadamente al 0,087%
de los 256 MiB de la VM. El manejador compartido permanece instalado como
respaldo, por lo que su memoria no se elimina con la optimización.

## Alcance y reproducción

La mejora medida de estas operaciones no determina por sí sola el rendimiento
de Windows, Setup o una aplicación completa. El efecto global depende de qué
fracción de trabajo use esos CAS y de los demás cuellos de botella. Las cifras
son del modelo de tiempos de 86Box; queda pendiente medir hardware físico.

Resultados y muestras:

- [JSON con desvío completo y límites](evidence/r6/benchmark-full/results.json).
- [JSON del núcleo del dispatcher](evidence/r6/benchmark/results.json).
- [Las 40 muestras en CSV](tables/R6-BENCHMARK-SAMPLES.csv).
- [Muestras separadas del núcleo](tables/R6-BENCHMARK-CORE-SAMPLES.csv).
- [Identidad del driver con desvío completo](evidence/r6/benchmark-full/driver.json).
- [Validación del banco completo con reloj modelado](evidence/r6/benchmark-full/harness-tests.json).
- [Identidad y contenido del CD de prueba completo](evidence/r6/benchmark-full/media.json).
- [Coste por driver](evidence/r6/benchmark/memory-cost.json).

En el workspace retenido, sin sobrescribir pruebas anteriores:

```powershell
$env:WINDOWS7_486_REVISION='r6'
python .\windows7-486\build_cas_benchmark_driver.py --full-detour
python .\windows7-486\test_cas_benchmark_driver.py --full-detour
python .\windows7-486\build_cas_benchmark_media.py --full-detour
$env:WINDOWS7_486_RUN_SUBDIR='benchmark-full'
python .\windows7-486\launch_trial.py --visible --wait
```

Desde otra consola, con esas dos variables, los lectores de CPU/RAM/progreso
permiten guardar `bench-measurement` y ejecutar `read_cas_benchmark_result.py`.
Para repetir la prueba del núcleo se omite `--full-detour` y se usa
`WINDOWS7_486_RUN_SUBDIR=benchmark`. Los subdirectorios de ejecución están
restringidos a `r6/benchmark` y `r6/benchmark-full`; los registros
y el auxiliar de paginación pertenecen a esa VM separada. El CD diagnóstico
no contiene install.wim ni constituye una ISO de instalación.
