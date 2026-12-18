# r5: selección de CPU y tratamiento del OverDrive

r5 se añadió después del escritorio RC4 y del arranque DX2 sin CPUID. Selecciona
el perfil **antes de iniciar Setup para una instalación nueva**. Cambiar la CPU
después no sustituye automáticamente los archivos de un Windows ya instalado.
La ISO RC4 anterior permanece intacta.

ISO r5 RC4 verificada: `Windows7-SP1-x86-486-Pentium-ACPI-r5-rc4-cpu-auto.iso`, 4,698,847,232 bytes.

```text
SHA-256 b44c10234fcd14a47756d40610d12a00755680cb7aaf331fd024efa8d3002953
```

## Clasificación

| Detección real | ID | Perfil |
| --- | --- | --- |
| Sin CPUID, sin hoja 1 o familia efectiva <=4 | 1 | RC4 486 |
| Otro fabricante/modelo, familia efectiva >=5 | 2 | Instrucciones nativas |
| GenuineIntel, familia 5, modelo 3 | 3 | P24T OverDrive, tratamiento separado |
| GenuineIntel, familia 5, modelo 1 | 4 | Pentium P5, clase 60/66 |
| GenuineIntel, familia 5, modelo 2 | 5 | Pentium P54C, clase 75/90/100 y otras frecuencias |
| GenuineIntel, familia 5, modelo 4 | 6 | Pentium MMX |

La familia extendida se añade solo si el campo base es 15. El modelo extendido
se interpreta en los informes para familias base 6/15. El stepping y el tipo de
procesador se registran aparte. **La regla P24T depende de fabricante/familia/modelo,
no de un stepping ni de MHz concretos**. Otro fabricante con modelo 3 no recibe
la identidad Intel. Las restricciones de FPU y rechazo del 386 siguen vigentes.

La [tabla de 86Box 6.0](https://github.com/86Box/86Box/blob/v6.0/src/cpu/cpu_table.c)
usa 0x1531 para P24T 63 y 0x1532 para P24T 83. Es información del modelo emulado,
no un medidor general de frecuencia para hardware físico. CPUID tampoco prueba
el socket, la placa, el chipset ni la existencia de un temporizador PM.

## Qué conserva la ruta nativa

El perfil >=5 contiene **kernel, NTDLL y CI originales**, contrastados por
SHA-256 en WinPE 1/2, Ultimate y WinRE. Conserva admisión nativa, CPUID, CR4,
CMPXCHG8B, RDTSC y temporización nativa. No instala el handler #UD/CAS de 486,
su máscara de características ni su reloj sintético de 100 MHz. La política CI
del kernel conserva su código original y el BCD no lleva WIN7_486_CI_OFF.
Esto no implica enforcement activo: la prueba WinPE observó g_CiEnabled=0.
Se distingue ese resultado de no haber instalado un hook CI en el kernel.

El usuario autorizó conservar componentes adaptados si los originales completos
no mantenían funcionando el OverDrive. El antecedente OverDrive/HOT-433A necesitó
una HAL adaptada porque las tablas ACPI inyectadas no crean un temporizador PM
real. Por eso r5 se describe como **perfil de instrucciones nativas**, no como
un Windows íntegramente stock.

`halnat.dll` parte de la HAL original y redirige solo cinco lecturas PM.
En la primera llamada comprueba GenuineIntel/familia 5/modelo 3 y cachea el
resultado. Para P24T usa un contador PM derivado de su TSC nativo, calibrado
mediante PIT2. Para otros modelos delega en READ_PORT_ULONG original.
No se fuerza el adaptador OverDrive en un Pentium convencional.

La calibración mide TSC durante un intervalo PIT y calcula el multiplicador
de 32 bits para PM a 3.579.545 Hz. Las lecturas usan los 64 bits de TSC y una
máscara PM de 24 bits. El bucle está acotado a un millón de sondeos, conserva
el estado del puerto de altavoz y falla explícitamente si PIT no avanza.
No usa el factor fijo de 83 MHz del parche anterior. QPC, reset/restore TSC,
calibración de HAL, escala de MHz e IRQ0 siguen nativos; beep puede reprogramar
PIT2 después. UP, suspensión y cambios dinámicos de frecuencia mantienen los
límites de validación descritos en los informes.

Persisten los filtros mínimos de firma BOOTMGR/Winload para la HAL adaptada,
el ajuste de RAM de Setup, la paginación auxiliar, el timeout extendido de
Winlogon y los ajustes IFEO heredados. El bootstrap ACPI continúa siendo
específico de HOT-433A. Clasificar un P5/P54C no acredita el soporte ACPI de
otra placa ni hace que aparezca un PM timer en la HOT-433A.

## Selector de arranque

El GRUB4DOS 0.4.4 retenido no implementa el formato de programa nativo externo
inicialmente considerado. Se conserva esa versión: el builtin no utilizado
`checktime` se sustituye por `checktype`, con su descriptor y ABI intactos y un
nombre que conserva el orden alfabético. Se exige el hash exacto del GRLDR.

El cuerpo ocupa 251 bytes dentro de un límite conservador de 739 bytes.
Offset en archivo `0x11970`, dirección de carga `0x17B70`; nombre en archivo
`0x2DAA5`. Son posiciones del GRLDR plano, **no RVA de un PE de Windows**.
El código comprueba EFLAGS.ID antes de CPUID y conserva flags/registros de ABI.

Las rutas 2–6 eligen BOOTNAT; la 1 elige BOOTMGR RC4. BOOTNAT usa el BCD
privado `\Natv\BCD` y `\NATIVEX\boot.wim`; los cambios conservan la longitud
de los campos. El lanzador WinPE pasa `/installfrom:` a
`\NATIVEX\install.wim`, evitando aplicar por accidente el WIM 486 de `\sources`.
Al reiniciar se busca BOOTMGR en el disco instalado y se mantiene ese perfil.
La ausencia de ese archivo pasa al instalador, sin solicitar reparar un disco
inexistente. Los ensayos no conectan el disco instalado del usuario.

El BOOTMGR modificado necesita NoIntegrityChecks en su propio objeto BCD:
su código original llama BmFwVerifySelfIntegrity en RVA 0x122C si esa política
está desactivada, y rechaza la ausencia de su certificado en RVA 0x42A2.
La corrección se propaga también a BCD-Template para el sistema instalado;
la política de carga del invitado se documenta por separado de la selección
de instrucciones nativas y del estado observado de CI.

## Revisiones y errores conservados

| Candidata | Resultado y corrección |
| --- | --- |
| RC1 | Error 15 al buscar BOOTMGR instalado cuando solo había un auxiliar de paginación; faltaba continuar automáticamente al DVD |
| RC2 | El menú llegó al cargador elegido, que informó checksum de cabecera incorrecto |
| RC3 | Se retiran colas de certificado antiguas de BOOTMGR/Winload y el hueco de certificado de HAL; se normalizan PE y se regeneran los WIM afectados |
| RC4 | Corrige 0xC0000098: el BCD de BOOTMGR habilita la política de carga de su copia modificada; WinPE de control ejecutó kernel y procesos de usuario nativos |

En RC2 ImageHlp y pefile coincidían en los checksums de archivo. Sin embargo,
se había borrado la referencia Authenticode sin eliminar todos los bytes del
certificado fuera de las secciones cargadas. Se corrigió el layout, en lugar
de omitir la comprobación. Se conserva cada candidata por nombre/hash.

El archivo vigente y el resultado funcional alcanzado constan en
[R5-STATUS.json](tables/R5-STATUS.json). Los offsets y bytes están en
[R5-NATIVE-OFFSETS.csv](tables/R5-NATIVE-OFFSETS.csv), las reglas en
[R5-ROUTES.json](tables/R5-ROUTES.json) y los informes enlazados en
[EVIDENCIAS.md](EVIDENCIAS.md). Un campo pending de una captura antigua describe
su momento; no sustituye al estado vigente. No se declara una instalación
limpia completa por verificar una ISO o llegar solo al cargador/WinPE.

La ISO completa corregida alcanzó kernel y modo usuario nativos y la pantalla
**Setup is starting** en P24T. Se comprobó KiTrap06 original, sin hook #UD 486,
el modo P24T de la HAL y su multiplicador TSC calibrado. No había un disco de
Windows instalado conectado. Esta prueba acredita arranque del instalador,
no aplicación de Windows a un disco ni OOBE/escritorio de una instalación nueva.

Los fragmentos del registro de Setup leídos de RAM confirman que la ruta
especificada por la línea de comandos fue `D:\NATIVEX\install.wim`. El informe
`native-setup-image-source-proof.json` conserva las líneas y la hora de lectura;
la captura de RAM no es atómica y el reloj del invitado estaba en 1980.

Se generaron dos ISO completas con los mismos payloads congelados y ambas
produjeron el mismo tamaño y SHA-256. La prueba está en
`r5-reproducibility-proof.json`. Esto verifica la repetibilidad del masterizado;
no representa dos recompilaciones independientes de los binarios y WIM.

La lectura correcta de `_KPCR.Prcb -> _KPRCB.MHz` informó **83 MHz**.
El valor 0 de un informe temprano de control no era una medida válida: aquel
lector usó el offset sobre PCR en lugar de PRCB. La errata se conserva en
`native-runtime-reader-correction.json`; los otros controles de ese informe
no cambian. En contraste, la HAL 486 fija MHz=100 en PRCB y usa la escala
sintética documentada; no se ha copiado esa rutina a la HAL nativa.

![Setup nativo en OverDrive](screenshots/r5-overdrive-native-setup.jpg)

## Comprobaciones y reproducción

Pasaron 90 casos del selector —incluidos los 16 steppings del modelo 3 y otros
fabricantes— y 26 de HAL: bases diferentes, TSC alto, frecuencias de 62,5 MHz
a 3 GHz, rutas P24T/nativa, aritmética, ABI y fallo acotado de PIT. Además, se
ejecutó el parser checkrange real de GRUB4DOS en 18 casos contra el builtin
modificado. Los dispositivos están modelados explícitamente. Se verifican los
WIM completos, rutas y originales preservados y los 886 archivos de la ISO por
ISO9660/Joliet/UDF, con una entrada El Torito. El arranque real se registra aparte.

En un workspace nuevo que conserve las entradas y herramientas:

```powershell
$env:WINDOWS7_486_REVISION='r5'
python .\windows7-486\cpu_route.py
python .\windows7-486\native_pm_hal.py
python .\windows7-486\test_cpu_route_native_hal.py
python .\windows7-486\test_grub_cpu_selector.py
python .\windows7-486\build_cpu_native_profile.py
python .\windows7-486\build_cpu_auto_iso.py --output C:\W7-486\Windows7-486-r5-mi-copia.iso
```

No ejecutar encima de un r5 ya preparado. La reparación histórica de WIM
existentes se conserva en `repair_native_container_checksums.py`; no forma
parte de una primera construcción corregida. Véanse las dependencias del
workspace y las recetas RC4 en [REPRODUCCION.md](REPRODUCCION.md).
