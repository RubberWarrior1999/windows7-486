# Windows 7 SP1 x86 para 486: informe técnico consolidado

Estado documental: **30 de noviembre de 2026, Caracas (UTC−04:00)**.
Contenido base: **r4 RC4**, con edición de ISO consolidada reproducible; desarrollo
posterior del selector **r5** en [R5-CPU-AUTO.md](R5-CPU-AUTO.md).
Este informe sustituye los relatos parciales r1, r2, r3, r4 y RC4. Las tablas
históricas se conservan como evidencia identificada por revisión, sin repetir
el texto de cada cierre anterior.

## 1. Qué se consiguió

La r3 instaló la primera etapa de Windows 7 sobre un disco inicialmente vacío.
Su primer arranque instalado falló con 0x6B. La r4 corrigió esa validación,
avanzó a la segunda etapa y RC4 corrigió el bloqueo de instalación asociado a
NSI/NDIS. Después hubo corrupción NTFS, pérdida de SYSTEM y problemas de
creación de usuario. Se conservaron los estados anteriores y se recuperó la
instalación, se completaron OOBE e inicio de sesión y se llegó al escritorio.

La recuperación final de la cuenta y el primer escritorio se completaron con
AMD Am5x86 a 160 MHz, por elección del usuario. Después se cambió a Intel
i486DX2 a 66,67 MHz, sin CPUID nativo. Ese arranque también llegó al escritorio.
Son tramos distintos: no se atribuye toda la instalación a un único modelo de CPU.

La ISO final se construyó dos veces y ambas copias resultaron idénticas.
La instalación realizada sí se completó, con los ajustes y reparaciones
anteriores. Queda por repetir una instalación desde disco vacío usando
exclusivamente la ISO final, sin reproducir las intervenciones manuales del
proceso de desarrollo. La copia independiente del checkpoint de segunda fase
no llegó a probarse y fue eliminada en las limpiezas posteriores. Véase
[estado vigente](CURRENT-STATE.md).

## 2. Plataforma, originales y convenciones

Windows 7 Ultimate SP1, inglés, x86, componentes **6.1.7601.17514**. Cada entrada
se exige por tamaño y SHA-256; nombre y versión no bastan. Los símbolos PDB se
contrastaron por identidad GUID/edad. Los nueve componentes y sus originales
están en [COMPONENTS.json](tables/COMPONENTS.json).

Perfil de referencia: Shuttle HOT-433A, un procesador con FPU, 256 MiB,
intérprete de 86Box, S3 Trio64, IDE, PS/2 y BIOS. Primer perfil: Intel DX4
100 MHz. Hubo cambios explícitos a Am5x86 160 MHz y, finalmente, DX2 66,67 MHz.
En el primer reinicio histórico de r3 ya se había observado Am5x86; la posterior
prueba r4 volvió al DX4 y volvió a cambiar a Am5x86 durante la recuperación.

La gráfica de los perfiles guardados r3 y anterior al trazado NSI era **S3 Trio64
PCI**, `s3_trio64_pci`. Posteriormente el usuario cambió tarjetas: la configuración
principal pasó a Cirrus GD5480 PCI; el ensayo r5 usó S3 Vision968 PCI y luego
volvió a S3 Trio64 PCI. La configuración del ensayo también pasó a indicar
recompilador dinámico, frente al intérprete del DX2 documentado antes.
Los valores y hashes están en [HARDWARE-PROFILES.json](tables/HARDWARE-PROFILES.json);
una configuración actual no demuestra la tarjeta activa en una captura anterior.

86Box 6.0 usado: ejecutable de la variante local IDE corregida, SHA-256:
`c0c07afc0a175bf6b192113b46d22e978c65362ececd9d3563ee83fe1d173af8`.
Se comprobó identidad y hora de creación del proceso antes de leer memoria.
El título de la ventana puede seguir diciendo DX4 después de cambiar la CPU;
la configuración y el código del emulador son la evidencia utilizada.

**RVA** es relativo a la base del módulo; **VA = base cargada + RVA**.
Un **offset de archivo** es la posición en el PE almacenado. Una dirección de
RAM de una sesión no es un offset reutilizable. Los offsets del ejecutable
anfitrión de 86Box se separan de los del Windows invitado. Véase la
[especificación PE de Microsoft](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format).

## 3. Revisiones y secuencia de resultados

| Revisión | Cambio o resultado principal |
| --- | --- |
| r1 | Port inicial de CPU/CAS/#UD; pruebas aisladas; faltaban reloj, arranque e integración |
| r2 | PIT pareado, cargadores, admisión e ISO integrada; fallo 0x78 por WRMSR en HAL |
| r3 | Reset/restore TSC de HAL corregidos; primera etapa completa; 0x6B al cargar NTDLL |
| r4 inicial | Primer intento CI; el loader eliminaba la opción estándar transmitida |
| r4 RC2 | Marca propia y política CI corregida; supera validación de NTDLL |
| r4 RC3 | Mismo kernel de RC2; catálogo El Torito con una sola entrada ACPI |
| r4 RC4 | CAS de usuario admite 4 bytes con AC=0; supera bloqueo NSI/NDIS; recuperación posterior |
| RC4 reproducible | Mismos payloads RC4, metadatos fijos, receta y comprobaciones de registro |
| Prueba DX2 | Mismo parche instalado; escritorio sin CPUID nativo, sin nuevo cambio de binarios |

Los directorios **r90–r94, r96–r98** son espacios de construcción o comprobación,
no nuevas revisiones del parche. **r95** fue una comparación con Pentium OverDrive
83 MHz y CX8 nativo; inició OOBE, pero no validó el escritorio ni la instalación
completa. Esa comparación no demuestra por sí sola la causa de un bloqueo CAS.

La tabla [REVISIONS.json](tables/REVISIONS.json) conserva nombres, tamaños y hashes
de las ISO, incluidas las reconstrucciones históricas. r90 volvió a masterizar
r3 desde WIM congelados; r91 reintegró sus WIM. Ambas verificaron contenido,
pero no se arrancaron de nuevo. Sus contenedores tienen hashes distintos de r3.

## 4. Compatibilidad de instrucciones y memoria

Se trasladaron las ideas de Vista, verificando las direcciones y contratos
propios de Windows 7. No se copiaron offsets de Vista. El kernel privado se
instala como `Windows/System32/nt486krn.exe` y la HAL como `hal486.dll`;
las copias canónicas y los respaldos `.486-original` se conservan en los WIM.

`cpu.py` comprueba EFLAGS.ID antes de ejecutar CPUID. En las sustituciones
directas devuelve ceros si falta CPUID y limita las consultas nativas a las
hojas admitidas. No anuncia TSC, MSR, PAE/PGE ni SIMD ausentes. Las lecturas
especializadas de CR4 devuelven cero y las escrituras admitidas no habilitan
funciones inexistentes. Se conserva el vaciado TLB por CR3 sin PGE; las dos
escrituras CR4 de la rama PGE original quedan inalcanzables en este perfil.

Solo se anulan las condiciones mínimas CX8 y TSC, para las cuales existe
sustitución por software. Se conservan el rechazo del 386 y la condición de FPU.
El kernel contiene 66 rutas directas CAS64 con selección nativa/software.
El modo software observado fue 2. El manejador global conectado a KiTrap06
atiende las formas admitidas de CPUID, RDTSC y CMPXCHG8B en código tardío,
copiado, drivers y modo usuario. Conserva la salida nativa de excepción y no
introduce saltos relativos inseguros en la plantilla de interrupciones copiada.

La emulación CAS requiere UP y RAM ordinaria admitida. La ruta de usuario exige
PASSIVE_LEVEL, IF habilitado, límites válidos, operando contenido en una página,
SEH, sondeo/bloqueo MDL, mapeo y limpieza. El acceso usa IoModifyAccess=2;
el puntero mapeado ya incluye ByteOffset, por lo que no se vuelve a sumar.
Deshabilitar interrupciones en UP no aporta atomicidad de bus frente a DMA,
NMI o SMI. No se declara soporte SMP, MMIO u operandos arbitrarios.

Las 54 formas originales de NTDLL se incluyeron en la verificación inicial.
La ruta residente kernel ya admitía alineación de 4 bytes; la política inicial
de usuario exigía 8 y fue la diferencia corregida en RC4.

### Parches directos y excepciones

El diseño es mixto: los sitios identificados de CPU/reloj y los 66 sitios CAS64
del kernel tienen redirecciones directas a código compatible; esas rutas no
necesitan provocar #UD cada vez. El manejador global atiende las instrucciones
restantes admitidas, incluidas rutas tardías de drivers y modo usuario. La
corrección de alineación de RC4 está en ese trabajador central.

Los drivers de modo kernel también pueden recibir redirecciones directas.
Para ello deben confirmarse instrucciones alcanzables, ABI, flags, IRQL y
operandos de RAM ordinaria; estar en kernel no convierte MMIO o memoria paginable
en un operando seguro. Tampoco se deben introducir saltos relativos inseguros
en plantillas que el sistema copie. La auditoría de patrones no es una lista
automática de parches.

La revisión [r6 RC2](R6-DIRECT-DRIVERS.md) añade 342 sitios directos en 28 drivers,
manteniendo #UD como respaldo y los drivers originales en el perfil nativo.
Sus pruebas y límites se documentan por separado. La comparación medida de
[CAS64 directo y #UD](BENCHMARK-CAS64.md) es un microbenchmark en 86Box;
no se afirma haber parcheado todos los drivers. La discusión
de [Dietmar y colaboradores sobre XP en 486](https://msfn.org/board/topic/186080-xp-running-on-a-486-cpu/page/4/)
es un antecedente de comparación, no una prueba de equivalencia entre sus
binarios y este port de Windows 7 ni un benchmark de este proyecto.

## 5. Reloj sin TSC y corrección del 0x78

HAL, Winload y la aplicación interna de BOOTMGR usan el reloj PIT pareado.
Se portaron juntos fase, comprobación de recarga en ocho bordes, selección por
congruencias y reintentos fronterizos. PIT2 usa recarga 65521; PIT0 distingue
BIOS 65536 y HAL 11949. QPC declara **1.193.182 Hz**. Las sustituciones RDTSC
producen unidades sintéticas de **100 MHz**, no ciclos físicos del procesador.
La sustitución de HalpScaleTimers también fija el campo MHz de PRCB a 100;
de ahí el valor mostrado en System Properties, incluso al configurar DX2 a 66,67 MHz.
El contador PM deriva del PIT a 3.579.545 Hz y usa máscara de 24 bits.

IRQ0 emplea 100.144 unidades de 100 ns, aproximadamente 10,0144 ms. PIT2 está
reservado y el pitido HAL queda deshabilitado. Hay contratos de muestreo de
80 s bajo HAL y 200 s en BIOS; no se reconstruyen sin ambigüedad pausas
arbitrariamente largas. Se conservó evidencia de acarreo del DWORD bajo al alto.
Suspensión e hibernación no se validaron.

En r2 se capturó **PHASE0_EXCEPTION, 0x78 / 0xC000001D**. Su parámetro de
contexto apuntaba a EXCEPTION_POINTERS, no directamente a EIP. El contexto mostró
`WRMSR` (`0F 30`) en HAL RVA `0x110F4`, ECX=`0x10`, EDX:EAX=0, retorno a
HAL RVA `0xA40A`: `HalpResetProcessorCounter` intentaba poner a cero un TSC ausente.

r3 redirige `HalpResetProcessorCounter` (RVA `0xA3F6`) y
`HalpRestoreProcessorCounter` (RVA `0xA44E`) a un retorno válido del backend PIT.
El helper genérico WRMSR permanece intacto. La HAL fue el único componente
de `components.json` que cambió entre r2 y r3 y se conserva en RC4.

## 6. BOOTMGR, Winload y corrección del 0x6B

Los cargadores filtran `STATUS_INVALID_IMAGE_HASH` en
`ImgpFilterValidationFailure`: `F6 45 0C 20 → 33 DB EB 21`.
Se conservan las otras comprobaciones de formato/checksum. Se recalculan
checksums PE y el del BOOTMGR comprimido, con verificación de su aplicación
interna y retirada de huecos Authenticode obsoletos en los PE ampliados.
Un checksum válido no crea una firma Microsoft.

r3 terminó Copying, Expanding, Installing features e Installing updates, pero
el primer arranque instalado falló con **PROCESS1_INITIALIZATION_FAILED**:
`0x6B (0xC0000428, 3, 0, 0)`. `PspLocateSystemDll` llamó ZwCreateSection
para `\SystemRoot\System32\ntdll.dll`; devolvió `0xC0000428` y g_CiEnabled=1.
La DLL instalada coincidía con la del medio. El valor 3 del segundo parámetro
se localizó en este sitio concreto del binario; no es una definición general
del parámetro reservado del bugcheck. La
[referencia Microsoft de 0x6B](https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0x6b--process1-initialization-failed)
describe el código, no identifica por sí sola nuestra causa.

El BCD en disco tenía nointegritychecks, pero la cadena efectiva no contenía
DISABLE_INTEGRITY_CHECKS. El primer intento r4 probó esa cadena y se observó
que el loader la sustituía por espacios. La
[documentación de BCDEdit](https://learn.microsoft.com/en-us/windows-hardware/drivers/devtest/bcdedit--set)
también indica que Windows 7 ignora nointegritychecks.

RC2/RC3 añaden **WIN7_486_CI_OFF** al REG_SZ `12000030` de los loaders del
BCD del DVD y cuatro BCD-Template. El hook de SepInitializeCodeIntegrity usa el
parser nativo y límites de palabra. Solo con la opción explícita quita los bits
1/2 de enforcement y, cuando quedan desactivados, establece g_CiEnabled=0.
CiInitialize y la asignación nativa del contexto desactivado siguen ejecutándose;
se preservan sus fallos de memoria. No se devuelve éxito para cualquier error.

La marca desactiva la comprobación de firmas de imágenes en el kernel del
**invitado**, incluida NTDLL. Las opciones normales conservan la política nativa.
Testsigning permanece apagado. No se modifica la política del anfitrión.

## 7. ACPI, discos, Setup y catálogo RC3

La cadena BIOS → GRUB con inyección ACPI → GRUB4DOS → BOOTMGR procede del
experimento anterior. Comprueba EBDA, memoria convencional, huecos reservados
y puerto diagnóstico antes de publicar las tablas específicas de HOT-433A.
No son tablas universales para placas 486. Se necesita esta ruta ACPI también
para iniciar el sistema instalado en los siguientes reinicios.

pycdlib conservó los avisos de geometría heredada de ACPIBOOT.IMG
(`partition does not start at 0/1/1`, `image size does not match geometry`).
La imagen original y el catálogo se verifican por hash/estructura; no se cambió
esa geometría durante el cierre documental ni se presenta como un defecto reparado.

Hubo un reinicio antes del kernel al entregar control a GRUB4DOS con una
configuración Am5x86 clonada. El payload ACPI tenía el mismo hash; no se atribuyó
al hook CI sin haber cargado Windows. Como alternativa se añadió temporalmente
ACPIBOOT.IMG como disco IDE: permitió arrancar, pero la especialización BCD falló
con `0xC000000F`, error 2. El fallo se conservó; no se parcheó spbcd.dll.

Un CD pequeño con una sola entrada El Torito arrancó sin Enter ni ese disco
extra. RC3 trasladó ese catálogo a la ISO completa y quitó la entrada alternativa
directa etfsboot.com; mantuvo ACPIBOOT.IMG y el kernel RC2. Con el orden original
de discos, `Sysprep_Specialize_Bcd` terminó con estado 0. Los nombres ARC leídos
del loader fueron rdisk(0)partition(2) para Windows y partition(1) para sistema.

Orden del perfil: destino grande IDE 0:0, auxiliar de intercambio inactivo
de 256 MiB en IDE 0:1 y CD IDE 1:0. El auxiliar tiene SHA-256
`05b9424684081f6ea791a93bb63d04dbbee493f3fc976c22f0a562187a131ca4`.
`486boot.exe` busca su marcador, crea 96 MiB de ODSWAP.SYS y ejecuta X:\setup.exe;
no particiona ni formatea el destino. Sin auxiliar continúa sin esa paginación,
variante cuyo margen de memoria no está validado. Durante Setup también se
observó WinPEpge.sys y un límite de compromiso aproximado de 607 MiB.

En la prueba r3, el destino medía 21.474.754.560 bytes. Setup creó una partición
NTFS activa de 100 MiB (LBA 2048, 204800 sectores) y Windows en LBA 206848,
41732096 sectores. No seleccionar el auxiliar pequeño como destino.

Winsetup anula la condición de RAM en RVA `0x8F1F5`. El timeout de Winlogon
aumenta de 30.000 a 600.000 ms; un evento de disponibilidad lo termina antes.
Se conservan IFEO/heap heredados de OverDrive, GlobalFlag `0x00000010` para la
lista de ejecutables del plan. Su necesidad por A/B sigue pendiente; no se fuerza
la rama LFH de Vista. SYSTEM AutoReboot=0 ayuda a conservar los fallos.

El BCD elige kernel/HAL privados, NUMPROC=1, NX AlwaysOff y PAE ForceDisable;
detecthal y recuperación automática se desactivan en este perfil. Los enteros
de política se codifican en REG_BINARY de 64 bits. Se contrastó el BCD producido
por Setup y las opciones efectivas en RAM, además de las plantillas.

## 8. De la espera NDIS a la corrección CAS4

La instalación se detenía durante retirada de NDISWANIPV6. El hilo esperaba
en `ndisPnPRemoveDeviceEx`, RVA `0x3848E`, después del CALL cuya continuación
es `0x38571`. El miniport conservaba Ref=1 y sus contadores de aperturas eran 0.
No se forzó el evento ni se redujo el contador manualmente.

La inspección posterior localizó una sección crítica de NSI cuyo propietario
había desaparecido. El trazado temporal y el contexto de excepción permitieron
reconstruir la cadena: NTDLL ejecutó `LOCK CMPXCHG8B [EBP+0]`, bytes
`F0 0F C7 4D 00`, en `RtlpInterlockedPushEntrySList`, RVA `0x35AC2`.
El operando era `0x0D1F0EC`: alineado a 4 pero no a 8; EFLAGS=`0x202`, AC=0.
El emulador rechazó ese acceso y produjo `STATUS_INVALID_LOCK_SEQUENCE`,
`0xC000001E`. RPC capturaba la excepción, NSI no alcanzaba su salida normal de
la sección crítica y la notificación retenía una referencia que bloqueaba NDIS.

**RC4 cambia la política central de usuario a 4 bytes con AC=0**, para las seis
formas ya admitidas: `[ESI]`, `[EDI]`, `[EBP+0]`, con y sin LOCK. Para operandos
alineados a 4 pero no a 8 y AC=1 se conserva el rechazo. No se amplían sin
pruebas otras codificaciones ni rangos de memoria. Se preserva la ruta MDL y
su limpieza; la ruta residente kernel ya aceptaba 4 bytes.

El parche añade `.w7u4` y redirige KiTrap06. El handler global anterior queda
conservado, sin ser el destino de ese hook. El generador conserva alineación 8
por defecto para reproducir RC3 y RC4 selecciona 4 explícitamente. NSI, NDIS,
NdisWan y NETIO no necesitan un parche individual. Se retiró el NSI temporal
de trazado y se restauró el original SHA-256
`3477bd9686c5777a93251c154512671aaa7533b18c536df51f7b1d6d28e7f8a5`.

### Auditoría de otros componentes

Se examinaron **18.067 rutas y 5.074 PE x86 únicos** de WinPE 1/2, Ultimate 1
y WinRE 1: System32, drivers, WinSxS y ensamblados administrados. Se encontraron
2.437 candidatos CMPXCHG8B en 126 binarios. La alineación real depende del
operando en ejecución, por lo que no se deduce de una búsqueda estática.

Los 65 candidatos con otras codificaciones se clasificaron como: 6 metadatos
CLR, 7 payload IL, 1 puntero de vtable, 42 candidatos de datos lingüísticos y
9 coincidencias sin confirmar. Metadatos/IL/vtable identificados no son
instrucciones x86; los datos lingüísticos son una interpretación estática.
No se confirmó otra codificación ejecutable, pero quedan candidatos sin resolver.
Esto no demuestra cobertura total de ISA. No se alteraron datos ni lógica de
licencias por simples coincidencias. La corrección central beneficia a los
llamadores admitidos, sin prometer ejecutar cualquier aplicación.

## 9. Corrupción NTFS y restauración de SYSTEM

Después de avanzar la instalación apareció un error en Windows\Temp.
Una copia offline verificada mostró el **LCN 1428164** compartido entre `$I30`
de Temp (inode 2872) y `$DATA` de WdiContextLog.etl.001 (inode 28155).
El bloque contenía ETL en lugar de INDX. El recorrido de MFT encontró seis
intervalos solapados, también relacionados con SYSTEM y $Secure.
Se preservaron RAM y disco antes de intervenir.

La causa inicial de esa asignación duplicada sigue desconocida. La secuencia
temporal posterior a CAS4 no prueba causalidad del parche. El trabajo largo de
SPP sí terminó y Setup había avanzado. La instalación VGA genérica vgapnp.sys
constaba como SUCCESS; un parpadeo no probaba un fallo gráfico.

Autocheck/CHKDSK reparó el volumen y SYSTEM quedó con 0 bytes. Boot Manager
mostró `0xC000000D`. Se conservó ese disco y se validó el SYSTEM capturado antes
del chequeo: 19.703 claves, 55.659 valores. Se restauró una copia de 8.310.784
bytes, SHA-256 `0a489eadb3b335bd06d0ac3656ff2858acf8db201eee5d1dc1e4d9e32e81c0b2`,
cambiando solo el contador privado de reintento de Setup de 1 a 0.
Los logs del hive se preservaron por renombre, con VM detenida y lectura/hash
independiente tras desmontar. El escáner posterior encontró cero solapamientos
y cero referencias libres en ese momento; eso no certifica todo NTFS.

Los reintentos de `Setup\Status\ChildCompletion\setup.exe` nunca escribieron 3
para fingir completado. El análisis de Windeploy distinguió después correctamente
setup.exe de oobeldr.exe: 0/1/2 permiten lanzar Setup y 3 lo omite. Esa rama no
demuestra por sí sola la condición interna que detecta una ejecución interrumpida.
Más tarde fue Setup nativo el que terminó la fase y escribió su estado completo.

Antes de una revisión posterior ya no había solapamientos, pero se detectaron
128 clusters de SoftwareDistribution/DataStore/Logs/tmp.edb referenciados y
marcados libres y eventos NTFS 55. El autochk posterior reparó el índice
CiFiles de búsqueda (inode 14786), recuperó 13 nombres y corrigió el bitmap.
No hubo sectores malos informados. La causa original sigue pendiente.

Los hashes de cada disco preservado se enumeran en
[PRESERVED-STATES.json](tables/PRESERVED-STATES.json). No se incluyen sus imágenes.

## 10. OOBE, RPC/SAM y creación de la cuenta

OOBE terminó con IMAGE_STATE_COMPLETE y windeploy devolvió 0, pero la cuenta
elegida no existía en los nombres de SAM. El inicio de sesión rechazaba un
usuario que aún no se había creado. No se editaron los registros internos de
SAM ni se leyeron campos de contraseña.

Dos ayudantes temporales en modo Setup devolvieron **1722** desde las API
normales de cuentas y pidieron reiniciar explícitamente: esa fue la causa de
aquellos mensajes «Shutting down». Un servicio temporal durante arranque normal
confirmó SystemSetupInProgress=0 y SAM/RPC escuchando, pero las mismas llamadas
seguían devolviendo 1722. El servicio no pedía reiniciar.

En SYSTEM recuperado faltaban alias de NPFS en
`ControlSet001\services\Npfs\Aliases`:

| Valor REG_MULTI_SZ | Elementos |
| --- | --- |
| lsass | protected_storage, netlogon, lsarpc, samr |
| ntsvcs | svcctl |

samlib enlaza el transporte `ncacn_np` con `\PIPE\samr`; SAM registra
`\pipe\lsass`. Faltaba el alias que conecta esos nombres. Las referencias
precorruptas y el checkpoint de segunda fase coincidían con estos valores.
Se restauraron solo ambos alias y las API nativas pudieron crear y consultar
la cuenta RID 1000; la adición a Users y Administrators devolvió 0.
El servicio se deshabilitó y eliminó al finalizar. La cuenta local usa los datos
elegidos por su dueño; no se distribuye como usuario o contraseña universales.

También se repusieron seis valores originales ServiceDll/ServiceMain de nsi,
NlaSvc, netprofm, Netman y p2pimsvc ausentes en el hive recuperado. Un diff más
amplio contenía 401 valores ausentes y 145 claves, con cambios legítimos de Setup;
no se aplicó como lista ciega de restauración. Los ocho valores y cinco DLL
requeridos se describen en
[installer-registry-defaults.json](sources/windows7-486/installer-registry-defaults.json).

El cambio de DX4 a Am5x86 ocurrió antes del arranque de recuperación definitivo;
no es un A/B con CPU constante. La reparación y la creación se verificaron
por separado, sin deducir una dependencia de CPUID del nombre de usuario.

### Primer escritorio y espera de búsqueda

La secuencia siguió Welcome → Preparing desktop → Themes Setup → WMP →
Desktop Update → Browser Customizations → escritorio. El usuario eligió
Restart Later en el aviso de reinicio. Explorer esperaba a
`regsvr32 /s /n /i:U shell32.dll`, DllInstall/ReindexProfile; este esperaba por COM
a SearchIndexer. Los stacks de SearchIndexer mostraron InitializeNew,
InitSchema, AddParser, PropertyToPropid y fases Flush/Commit, con cambios de
contexto crecientes. El trabajo avanzaba y terminó tras una espera larga,
aproximadamente 26 minutos en esa observación. No se borró el catálogo ni se
deshabilitó el servicio. Explorer y DWM se verificaron con el SID de la cuenta
RID 1000 y el escritorio fue observado y confirmado por el usuario.

## 11. Arranque con Intel i486DX2 sin CPUID

La explicación específica de las dos rutas CPUID, los registros de retorno y
los offsets está en [NO-CPUID.md](NO-CPUID.md).

Tras alcanzar el escritorio con Am5x86, el usuario cambió la CPU a **i486DX2**:
66.666.666 Hz, multiplicador 2, FPU interna, dynarec=0, HOT-433A, 256 MiB.
Este arranque llegó a Welcome y al escritorio con el **mismo kernel CAS4**.
No se añadió otro parche binario para conseguirlo.

La ausencia nativa de CPUID no se infirió solo del nombre del procesador.
`locate_86box_cpuid_gate.py` identificó las dos rutas del intérprete en el
ejecutable fijado. `read_native_cpuid_gate.py` comprobó sus bytes e identidad y
leyó **0** en el indicador CPUID, **RVA de host `0x4506D94`**.
Los puntos de entrada de las dos funciones verificadas fueron RVA de host
`0x74710` y `0x15A5E0`. El observador no modificó memoria de 86Box ni de Windows.

La [implementación de CPUID de 86Box 6.0](https://github.com/86Box/86Box/blob/v6.0/src/cpu/x86_ops_misc.h#L1048-L1065)
usa ese indicador: ejecuta CPU_CPUID si existe o restaura PC y genera instrucción
ilegal. El nombre i486dx2 del perfil y la lectura de la variable en el binario
concreto proporcionan la comprobación local, además de esa referencia de código.

Las rutas directas de `cpu.py` ya evitan ejecutar CPUID si EFLAGS.ID no puede
cambiar. El fallback global de #UD en `global_ud.py` sintetiza hoja máxima 1,
familia 4, modelo/stepping 0 y solo FPU, con fabricante desconocido. Esto es
compatibilidad por software; el procesador emulado no adquiere CPUID nativo.

System Properties mostró **`80486-C0 100 MHz`**, 256 MB y Windows 7 Ultimate SP1
de 32 bits. Se conserva ese texto tal como se observó, sin atribuir un significado
no comprobado a «C0». Los 100 MHz proceden de `CYCLES=100000000` del reloj
sintético; la CPU de 86Box sigue configurada a 66,67 MHz. Tampoco el porcentaje
100% de 86Box ni el modo de energía del portátil son una medida de ese reloj.

![System Properties con DX2 sin CPUID](screenshots/dx2-sin-cpuid.png)

La identidad de Explorer/DWM se verificó con RID 1000 y el estado de bugcheck
capturado estaba a cero. Esto prueba **arranque y escritorio del sistema
recuperado sin CPUID nativo**. No prueba instalación limpia íntegra con DX2,
todas las aplicaciones ni estabilidad prolongada. El usuario cambió la CPU
antes de la clonación prevista del escritorio anterior; no se afirma que exista
un clon completo nuevo de ese estado previo. Se conservan capturas, RAM y
respaldos anteriores descritos en los manifiestos locales.

## 12. Offsets y bytes por revisión

Kernel RC4 CAS4: SHA-256
`a04bb5fe796ff043f3b73216f5afe69585621b115a632d529fc9f0df0ac75d97`,
4.120.576 bytes. La sección `.w7u4` hizo crecer las cabeceras en `0x200` bytes.
Los RVA anteriores se conservan, pero sus offsets de archivo aumentan.

| Sitio en kernel | RVA | Archivo RC3/CI | Archivo RC4/CAS4 |
| --- | --- | --- | --- |
| KiTrap06 hook | 0x3757A | 0x36D7A | 0x36F7A |
| SepInitializeCodeIntegrity hook | 0x16A857 | 0x129657 | 0x129857 |
| Trampolín CI | 0x443000 | 0x3ED400 | 0x3ED600 |
| Marca WIN7_486_CI_OFF | 0x44305C | 0x3ED45C | 0x3ED65C |
| Worker nuevo de usuario | 0x44401E | No existe | 0x3ED81E |
| Admisión nueva de usuario | 0x4441B0 | No existe | 0x3ED9B0 |
| g_CiEnabled | 0x138DDC | BSS | BSS |

KiTrap06 original: `8B 5D 60 8B 7D 68`; RC3: `E9 81 1A 40 00 90`;
RC4: `E9 81 CA 40 00 90`. Hook CI: `8B C8 83 C0 20 → E9 A4 87 2D 00`.
g_CiEnabled no tiene un byte de archivo que se pueda parchear.

Otros puntos: condiciones CX8/TSC kernel RVA `0x3106C1` / `0x3106C9`, FPU
conservada en `0x3106CF`; filtros Winload `0x29677` y BOOTMGR interno `0x21EBA`;
HAL reset/restore `0xA3F6` / `0xA44E`; timeout Winlogon inmediato `0x4E8D`;
Winsetup RAM `0x8F1F5`. Los offsets finales y bytes correspondientes se calculan
del componente exacto en [OFFSETS.csv](tables/OFFSETS.csv), junto con los puntos
de diagnóstico que **no** fueron parcheados.

El byte `0xD4AAC` del SYSTEM del checkpoint es otra clase de offset: posición
en **ese hive** de 8.388.608 bytes y SHA-256
`2ff8bce3ad9d707f1eb957311514a260b50730b409ef8821b298576bd244e5c5`.
El preparador lo localiza y valida antes de cambiar ChildCompletion 1→0.
No es un offset PE ni una receta aplicable a otros SYSTEM.

[PATCH-BYTES.csv](tables/PATCH-BYTES.csv) compara por RVA los rangos de bytes
distintos de cabeceras/secciones originales. [SECTIONS.csv](tables/SECTIONS.csv)
incluye las secciones añadidas y sus hashes; [LABELS.csv](tables/LABELS.csv)
localiza las etiquetas del generador. BOOTMGR comprimido no se trata como PE
plano: sus cambios internos se documentan sobre bootmgr-app.exe y la reconstrucción
del contenedor se comprueba por su hash completo. El delta cubre los nueve
archivos completos, incluidas cabeceras, huecos y BOOTMGR empaquetado.

## 13. Integración, ISO consolidada y reproducibilidad

Se integran WinPE boot.wim índices 1/2, Ultimate índice original 5 exportado
al índice 1 y WinRE índice 1, también anidado en install.wim. BootIndex sigue
siendo 2. El plan enumera copias System32, WinSxS, Boot/PCAT, respaldos,
originales canónicos y cargadores MCU apartados. Se verifica el contenido de
cada ruta y la integridad completa de los WIM.

La ISO RC4 original cambia frente a RC3 solo boot.wim e install.wim, que
incluye WinRE nuevo. La edición reproducible conserva los hashes de sus 879
archivos y añade cuatro: 486-CONFIG.JSON, 486-INSTALL.TXT,
486-BUILD-SOURCES.ZIP y 486-REBUILD.TXT. Comprueba los ocho valores de registro
y cinco DLL mencionados, y que SAM solo tenga las cuentas base y no perfiles
de un usuario precreado. Los alias correctos **ya estaban en RC4**; no se
presenta esta verificación como un nuevo parche de OOBE ni como reparación
automática de una corrupción de registro que aparezca más tarde.

El constructor fija epoch **1298505600**, 24-02-2011 00:00:00 UTC, metadatos
de pycdlib, aleatoriedad UDF y orden/fechas/permisos del ZIP de fuentes.
No cambia la fecha del anfitrión. Los espacios r97 y r98 produjeron:

```text
Windows7-SP1-x86-486-ACPI-r4-rc4-reproducible.iso
2,472,192,000 bytes
SHA-256 3f0ac8bdef18eff0dc6760a1a1d217f11909a0011027b11c31b5624c43fce46d
```

Se releyeron 883 archivos por ISO9660, Joliet y UDF en cada ISO y se verificó
el catálogo El Torito de una entrada ACPI. El ZIP interno contiene 29 entradas
de fuentes/manifiesto de construcción genéricos, sin el ayudante de cuenta.
La prueba solo garantiza igualdad con las entradas, herramientas y fuentes
fijadas. Modificar cualquier fuente embebida puede cambiar el hash de la ISO.

## 14. Verificación y alcance de la evidencia

| Etapa | Comprobaciones registradas |
| --- | --- |
| r1 | 872 casos aislados de CPU, CAS, excepciones y TLB |
| r2 | 2.736 casos/configuraciones aislados nuevos del cierre r2 |
| r3 | 24 regresiones TSC y 36 configuraciones PIT ejecutadas; 2.700 casos heredados por hashes sin cambios |
| r4 CI | 178 casos: 32 de política/ABI, 128 del validador real, 18 del parser/contexto completo |
| RC4 CAS | 96 casos de seis codificaciones, alineación, AC, páginas, flags/registros y limpieza; 178 CI comprobados para esa candidata |
| Contenido | Integridad WIM, rutas efectivas/preservadas, ISO por tres espacios de nombres y catálogo |
| DX2 | Configuración, bytes del gate del emulador, CPUID=0, escritorio e identidad de procesos |

No se suman como ejecuciones nuevas las pruebas heredadas o repetidas.
Unicorn modela dispositivos, transición de excepciones y API de memoria;
no sustituye un arranque completo. Las lecturas de memoria y NTFS en vivo
no son snapshots atómicos. Se seleccionó el kernel activo con PCR/FS y datos
de la HAL para no confundir la RAM residual de WinPE con el Windows instalado.
Las observaciones históricas de espera o «pendiente» mantienen su fecha en
los JSON: el estado vigente es el de este informe y STATUS.json.

## 15. Qué queda por probar

La copia del checkpoint de segunda fase fue verificada contra el original
`ab375078eb1b03e02e0090c0661850556f078905c9a7687c8649cbb35ada68cd`,
recibió CAS4 y el único cambio ChildCompletion 1→0. Su SYSTEM resultante es
`ff8add2776cd320c700cbfe5e1ef1f0c20690a73e46b9554dc2835eaa58acec2`.
La lectura independiente encontró cero solapamientos y cero referencias libres.
No recibió cuentas ni contraseñas. Todavía no se ha arrancado.

Faltan esa reanudación independiente con creación nativa de usuario, una
instalación RC4 completa en disco vacío manteniendo DX2 desde el CD, reinicios
posteriores sin reparaciones, aplicaciones y análisis de la corrupción original.
La aceptación final requiere Setup → OOBE → escritorio → reinicio sin intervención,
con archivos íntegros. Hardware físico, otras placas ACPI, 486SX, SMP, MMIO,
DMA/NMI/SMI, VM86, suspensión, hibernación, SFC/servicing y actualizaciones
futuras no están validados.

## 16. Procedencia de las conclusiones

Las causas concretas de 0x78, 0x6B y NSI/CAS se deducen de los PE/PDB,
contextos capturados y comprobaciones locales, no de páginas genéricas sobre
esos errores. [EVIDENCIAS.md](EVIDENCIAS.md) enlaza cada informe y conserva
su hash original; [PROCEDENCIA.md](PROCEDENCIA.md) identifica los antecedentes.
Las referencias externas explican formatos y contratos. Las hipótesis pendientes
se mantienen como hipótesis, en particular el origen de la corrupción NTFS.
