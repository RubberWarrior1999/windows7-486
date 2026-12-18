# r6: CAS64 directo en drivers y selector de CPU

La RC2 añade redirecciones directas en **342 sitios de 28 drivers**.
Incluye 82 sitios de tcpip.sys, 40 de ntfs.sys, 76 de http.sys y 3 de netio.sys.
NDIS no recibió un parche individual: no tenía instrucciones CAS64 en la
auditoría retenida. El arreglo anterior de NSI/NTDLL sigue siendo central.

ISO: `Windows7-SP1-x86-486-Pentium-ACPI-r6-rc2-direct-drivers.iso` — 4,704,704,512 bytes.

```text
SHA-256: 7ca23e0327296a484fd4bec009078b91b838ad44c36fcd5fe49819aaae1eb7a2
```

## Dos niveles de selección

El selector de DVD de r5 se conserva byte por byte: sin CPUID o familia <=4
elige los WIM 486, ahora con los drivers optimizados. Familia >=5 elige los
WIM nativos de r5, sin modificaciones nuevas en sus drivers. GenuineIntel
familia 5/modelo 3 conserva el tratamiento P24T para todos sus steppings.
Cambiar la CPU después no reemplaza los archivos del sistema ya instalado.

Cada driver optimizado incluye además su propio selector, cacheado por imagen
cargada. Comprueba EFLAGS.ID antes de CPUID, hoja básica >=1, familia efectiva
>=5 y el bit CX8. Si cumple, ejecuta LOCK CMPXCHG8B nativo; en los demás casos
intenta la primitiva software admitida. No se deduce la capacidad por stepping.

La ruta software exige CPL0, un solo procesador, perfil no PAE, dirección de
kernel alineada a cuatro bytes, ocho bytes en la misma página y PTE presente,
escribible y de supervisor, sin caché deshabilitada ni write-through. Rechaza
también PDE de página grande o con esos atributos. Conserva IF, registros y
todas las banderas salvo ZF; la escritura de ambos dwords ocurre con IF=0.
Conserva también el write-back del destino en comparación fallida.

Se añade una importación de ntoskrnl.exe!KeNumberProcessors conservando los
IAT existentes. Código y estado son secciones separadas, no paginables; el
estado es escribible y no ejecutable. Fuera del contrato se conserva la
instrucción original y el manejador #UD previo decide la admisión. El control
de PTE no demuestra que todo mapeo concebible sea RAM ordinaria: permanecen
los límites de RAM ordinaria/no MMIO del proyecto.

La importación pública KeNumberProcessors usa RVA **0x16080B** del kernel
original. El símbolo interno del PDB con ese nombre sin decorar está en
**0x1608DC**. El lector de diagnóstico se corrigió para comprobar el export PE;
la corrección no modifica los binarios ni la memoria del invitado.

## Selección de sitios y límites

El inventario original contiene 384 candidatos en 35 drivers. Los hooks se
construyen sobre los bytes exactos y símbolos públicos de Microsoft con
GUID/edad PDB verificados. Cuando el PDB público carece de tamaños de función,
se limita el rango por etiquetas públicas y se verifica alcanzabilidad desde
la entrada con un recorrido del flujo de control. No se usan cuevas cortas.
Se preservan las relocaciones y se rechazan entradas o ramas al interior del
bloque desplazado y hooks que crucen el límite de función comprobado.

**42 candidatos mantienen la ruta anterior**: 25 en PE con alineación pequeña,
8 en un driver sin PDB disponible durante la construcción, uno sin trayectoria
verificada desde la entrada pública, uno sin PDB coincidente disponible y
siete de MSRPC/storvsc que permiten paginar la imagen completa del driver.
Los motivos por sitio constan en el manifiesto. No se afirma haber parcheado
todo dato que una desensamblación lineal interprete como instrucción.

Los WIM de arranque, instalación y WinRE son copias nuevas de RC4; se verifica
cada alias auditado en System32, WinSxS y DriverStore, y se sustituye WinRE
embebido por la copia actualizada. Los WIM nativos y el bootstrap r5 conservan
su hash. Ningún disco de la instalación recuperada se modifica en esta fase.

En la primera VM de prueba, Am5x86 con NVR heredado del ensayo P24T, se observó
un ciclo de reinicio tras el handoff ACPI y antes de cargar Windows. Esa prueba
se conserva en `driver-probe-history.json`. Se repitió con DX4 a 100 MHz y el
NVR HOT433A conocido del ensayo Vista, llegando al cargador de Windows. Cambiar
CPU y NVR a la vez no permite atribuir el reinicio a uno solo de ellos.

## Comprobaciones y reproducción

La RC1 llegó al kernel y a procesos de usuario, pero falló con **0xD1** en
msrpc.sys, dirección 0x82239010 (RVA 0x2B010), al leer 0x82240000. La PTE del
estado privado era 0x0AB4F8C2: página en transición, no presente. El dispatcher
había ejecutado CLI antes de leerla. MmPageEntireDriver permite paginar todo
el módulo incluso si sus secciones tienen atributos de no paginación. La RC2
conserva MSRPC y storvsc sin estos hooks; sus instrucciones usan el backend
residente del kernel. La regresión comprueba que ninguno reciba el dispatcher.
Se conserva la candidata fallida y el informe `rc1-D1-diagnosis.json`.
La semántica de esa API está en la
[documentación de Microsoft](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nf-wdm-mmpageentiredriver).

Pasaron **1.036 casos ejecutando el código máquina de los 28 drivers** con
modelos explícitos de CPUID y PTE: dos bases de carga, comparación igual y
distinta, CPU sin CPUID, familia 4 con CX8 anunciado, P24T, Pentium, familia
extendida, falta de CX8, preservación de registros/flags/IF, alineación de cuatro
bytes, rechazo de páginas no admitidas y caché del selector. Son pruebas del
dispatcher y la primitiva; no constituyen una prueba completa de cada driver.

El resultado de arranque real y los límites actuales están en
[R6-STATUS.json](tables/R6-STATUS.json) y [EVIDENCIAS.md](EVIDENCIAS.md).
La RC2 superó el punto del 0xD1 y alcanzó la selección de idioma de Setup en
el DX4; se comprobaron ocho drivers modificados cargados y ejecución software
directa en sus contadores. El disco del usuario no estaba conectado.

![Setup de la ISO completa r6 RC2](screenshots/r6-rc2-setup-language.jpg)

Dos masterizados completos de r6 con los payloads congelados produjeron el
mismo tamaño y SHA-256; `r6-reproducibility-proof.json` registra la comparación.
Esto no equivale a recompilar dos veces los drivers o reconstruir los WIM.
La [comparación medida de CAS64](BENCHMARK-CAS64.md) registra tiempos y coste
de memoria en otra VM DX4. Su alcance es ese microbenchmark. La instalación
limpia completa y la prueba del checkpoint siguen pendientes salvo evidencia
posterior explícita.

Los offsets por sitio están en [R6-DRIVER-OFFSETS.csv](tables/R6-DRIVER-OFFSETS.csv).
El delta verificable está en `Windows7-486-R6-driver-components.w7p`; se restaura
con restore_components.py y una carpeta de drivers originales cuyos hashes
coincidan con [R6-DRIVER-COMPONENTS.json](tables/R6-DRIVER-COMPONENTS.json).

Sobre una copia del workspace con las entradas y dependencias documentadas:

```powershell
$env:WINDOWS7_486_REVISION='r6'
python .\windows7-486\direct_driver_cas.py
python .\windows7-486\test_direct_driver_cas.py
python .\windows7-486\build_direct_driver_media.py --output C:\W7-486\r6-mi-copia.iso
```

La descarga de PDB solo consulta el servidor público de símbolos de Microsoft.
El constructor rechaza sobrescribir una ISO o reutilizar un WIM incompleto.
La estructura de secciones, importaciones y relocaciones se contrasta con la
[especificación PE de Microsoft](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format).
