# Windows 7 without native CPUID / Windows 7 sin CPUID nativo

Technical clarification checked against the preserved code and evidence on
2026-12-17. This describes the existing patch; no new CPU patch or VM experiment
was performed to write this document.

## Short answer for Bob Pony

> I patched the CPU-detection paths to test EFLAGS.ID before executing CPUID.
> On CPUs without it, those paths use a conservative fallback. My patched kernel
> also handles remaining CPUID instructions through its #UD handler, returning
> a minimal family-4 identity with only the FPU feature advertised. I did not
> insert a custom processor-name string or enable CPUID in 86Box: the DX2's
> native CPUID gate was still zero. The screenshot shows Windows' fallback
> identification; its 100 MHz reading comes from my synthetic timer, while
> the emulated DX2 was configured at 66.67 MHz.

## Explicación en español

Se completó la instalación de Windows 7 con ajustes y reparaciones, incluidos
OOBE, inicio de sesión y escritorio. Tras ello, el mismo sistema instalado
arrancó con Intel i486DX2 sin CPUID nativo. El soporte necesario ya formaba parte
del parche; no se añadió otro cambio de binarios al seleccionar DX2.

Hay dos rutas complementarias para CPUID:

1. **Cambios directos en los sitios identificados.** El emisor `cpuid()` de
   [cpu.py](sources/windows7-486/cpu.py) intenta cambiar EFLAGS.ID, bit 21
   (`0x00200000`), antes de ejecutar `0F A2`. Restaura los flags del llamador.
   Si el bit no cambia, no ejecuta CPUID y devuelve ceros en EAX/EBX/ECX/EDX.
   Cuando existe CPUID, conserva identificación nativa en las hojas admitidas,
   limita la hoja básica máxima a 1 y anuncia solo FPU de las capacidades
   consultadas. Las hojas no admitidas devuelven ceros.

2. **Compatibilidad de las instrucciones restantes mediante #UD.** El kernel
   privado `nt486krn.exe` contiene el decodificador de
   [global_ud.py](sources/windows7-486/global_ud.py). Reconoce `0F A2` dentro
   de su ruta de instrucción inválida, modifica los registros guardados del
   contexto y avanza EIP dos bytes. No altera el soporte nativo del procesador.
   Su respuesta sintética es deliberadamente mínima:

| EAX de entrada | EAX de salida | EBX | ECX | EDX | Significado |
| --- | --- | --- | --- | --- | --- |
| `0` | `1` | `0` | `0` | `0` | Hoja máxima 1, fabricante desconocido |
| `1` | `0x00000400` | `0` | `0` | `1` | Familia 4, modelo 0, stepping 0; solo FPU |
| Otra | `0` | `0` | `0` | `0` | Sin capacidades adicionales anunciadas |

Estas respuestas de #UD **no son la misma política de retorno** que la ruta
directa sin CPUID, que devuelve ceros. El repositorio conserva ambas porque
sirven a puntos de ejecución distintos. El emisor incorpora comprobaciones de
acceso a código y rutas de rechazo; no convierte todas las instrucciones
inválidas en éxitos. El diseño también tiene cambios separados para CR4,
CMPXCHG8B y reloj: resolver CPUID por sí solo no basta para ejecutar Windows 7.

El hook se integra por el constructor
[finish_components.py](sources/windows7-486/finish_components.py), y la
adaptación desde el trabajo de Vista queda en
[port_ud.py](sources/windows7-486/port_ud.py). A partir de r5,
[cpu_route.py](sources/windows7-486/cpu_route.py) comprueba CPUID antes de
cargar Windows y selecciona el perfil 486 cuando no existe. Ese selector es
posterior a la primera prueba DX2 y no explica por sí solo aquel escritorio.

## Qué significa la identificación de la captura

La captura conservada muestra **`80486-C0 100 MHz`**, Windows 7 Ultimate SP1 x86
y 256 MB de RAM. No se introdujo una cadena literal `80486-C0` como nombre
personalizado de procesador en los fuentes publicados revisados. El software
usa una identidad de compatibilidad genérica: sin CPUID nativo no se atribuye
una detección exacta del modelo/stepping físico, ni un significado específico
no demostrado a «C0».

Los **100 MHz** son consecuencia de la frecuencia de referencia de
`CYCLES=100000000` del reloj sintético. La configuración real del emulador era
**66 666 666 Hz**, multiplicador 2 y CPU `i486dx2`. La identificación visual no
es una medición de la frecuencia real. El porcentaje de velocidad de 86Box
tampoco equivale a ese valor.

![DX2 sin CPUID, captura original](screenshots/dx2-sin-cpuid.png)

## Evidencia independiente del nombre mostrado

La comprobación del 30-11-2026 fue de solo lectura:

- [Gate CPUID del emulador](evidence/r4/dx2-native-cpuid-gate.json): valor **0**,
  identidad SHA-256 del ejecutable comprobada y bytes de las dos rutas del
  intérprete contrastados. No se parcheó memoria de 86Box para permitir CPUID.
- [Prueba de escritorio sin CPUID](evidence/r4/dx2-no-cpuid-desktop-proof.json):
  kernel, inicio de sesión y Explorer observados; no se necesitó otro parche
  para ese arranque y no se observó bugcheck.
- [Identidad de la sesión](evidence/r4/desktop-session-identity-dx2-no-cpuid-explorer.json):
  contexto de procesos del escritorio. Las evidencias públicas sustituyen
  identificadores personales por marcadores.

En el [código oficial de 86Box 6.0](https://github.com/86Box/86Box/blob/v6.0/src/cpu/x86_ops_misc.h#L1048-L1065),
`opCPUID` consulta el indicador `CPUID`; si falta, restaura el PC y genera la
excepción de instrucción inválida. Esta fuente explica la política del
emulador; el valor cero de nuestro ejecutable concreto lo acredita el informe
local. El método EFLAGS.ID está documentado en el
[manual de instrucciones de Intel](https://www.intel.com/content/dam/www/public/us/en/documents/manuals/64-ia-32-architectures-software-developer-vol-2a-manual.pdf).

## Offsets e identidades de esta revisión

Los siguientes RVAs pertenecen al **kernel invitado r4 RC4 CAS4** de
[COMPONENTS.json](tables/COMPONENTS.json), con SHA-256
`a04bb5fe796ff043f3b73216f5afe69585621b115a632d529fc9f0df0ac75d97`.
Proceden de [LABELS.csv](tables/LABELS.csv):

| Etiqueta | RVA invitado | Offset en archivo final |
| --- | --- | --- |
| `cpu_cpuid` | `0x4444C5` | `0x3EDCC5` |
| `cpu_leaf0` | `0x4444E7` | `0x3EDCE7` |
| `cpu_leaf1` | `0x4444F1` | `0x3EDCF1` |
| `cpu_done` | `0x44451A` | `0x3EDD1A` |

Los siguientes son **RVAs del ejecutable anfitrión 86Box**, no direcciones del
kernel invitado. Ejecutable SHA-256
`c0c07afc0a175bf6b192113b46d22e978c65362ececd9d3563ee83fe1d173af8`:

| Elemento anfitrión verificado | RVA |
| --- | --- |
| Indicador CPUID leído como cero | `0x4506D94` |
| Primera ruta de intérprete verificada | `0x74710` |
| Segunda ruta de intérprete verificada | `0x15A5E0` |

No aplicar estos offsets a otros builds. Un RVA necesita la base real del
módulo para convertirse en dirección de memoria. Las tablas principales
documentan los sitios directos y las distintas revisiones.

## Alcance comprobado

La instalación completada requirió intervenciones durante su desarrollo.
Después se acreditó el arranque y escritorio de ese sistema con DX2 sin CPUID.
No se repitió todavía toda la instalación con DX2 desde un disco vacío usando
únicamente la última ISO r6 RC2. Tampoco se acredita hardware físico, todas las
aplicaciones o estabilidad prolongada a partir de esta captura.

Las pruebas de emisor en [test_cpu.py](sources/windows7-486/test_cpu.py) modelan
explícitamente la disponibilidad de CPUID y el bit ID, y ejecutan las ramas y
preservación de flags/registros. Una prueba aislada de emisor y un arranque
observado son evidencias distintas; no se ha repetido ninguna de ellas durante
esta preparación del repositorio.
