# Windows 7 SP1 x86 en un 486 — historial, selector y drivers r6

Investigación experimental de compatibilidad de Windows 7 Ultimate SP1 x86
6.1.7601.17514 con procesadores 486 con FPU, basada en el trabajo previo de Vista.
Documentación consolidada al **30 de noviembre de 2026, Caracas (UTC−04:00)**.

Se alcanzó el escritorio en una instalación recuperada y, después, arrancó
también con **Intel i486DX2 a 66,67 MHz sin CPUID nativo** en 86Box.
La instalación completa desde disco vacío con la ISO final todavía no está validada.

## Lectura

- [Informe técnico e historial completo](DOCUMENTACION-ES.md).
- [r5: selección de CPU y tratamiento separado del OverDrive](R5-CPU-AUTO.md).
- [r6: parches directos de drivers con selector](R6-DIRECT-DRIVERS.md).
- [Comparación medida: CAS64 directo frente a #UD](BENCHMARK-CAS64.md).
- [Reconstrucción, dependencias y comprobaciones](REPRODUCCION.md).
- [Texto breve para publicar en foros](PARA-FOROS.md).
- [Offsets principales, bytes y revisión](tables/OFFSETS.csv).
- [RC4: rangos cambiados frente a los originales](tables/PATCH-BYTES.csv).
- [Secciones PE y código añadido](tables/SECTIONS.csv).
- [Etiquetas del código generado](tables/LABELS.csv).
- [Identidades de originales y resultados](tables/COMPONENTS.json).
- [ISO por revisión](tables/REVISIONS.json).
- [Índice de evidencias e interpretación histórica](EVIDENCIAS.md).
- [Inventario de archivos integrados en WIM](tables/INTEGRATION.json).
- [Atribuciones, procedencia y alcance de la distribución](PROCEDENCIA.md).

## Resultado y límites

| Comprobación | Resultado documentado |
| --- | --- |
| r3: primera etapa desde disco vacío | Completada; 0x6B en el primer arranque instalado |
| r4: 0x6B de NTDLL/Code Integrity | Superado con política explícita del kernel invitado |
| RC4: bloqueo NSI/NDIS | Corregido en la emulación central de CMPXCHG8B de usuario |
| OOBE y primer escritorio | Alcanzados tras recuperación de NTFS/SYSTEM y de la cuenta |
| Arranque del sistema recuperado con DX2 sin CPUID | Escritorio observado; ausencia nativa de CPUID verificada |
| r5 RC4: OverDrive por perfil de instrucciones nativas | Kernel original, modo usuario WinPE y Setup is starting observados |
| r6 RC2: drivers con CAS64 directo y selección de CPU | 342 sitios en 28 drivers; 1.036 casos; resultado de arranque en R6-STATUS.json |
| CAS64 con desvío completo frente a #UD, DX4/86Box | @BENCH_RATIOS@ en el microbenchmark; no mide el rendimiento global de Windows |
| Dos construcciones de la ISO consolidada | Idénticas byte por byte |
| Instalación limpia completa con la ISO final | Pendiente |
| Copia independiente del checkpoint de segunda fase | Preparada; todavía no arrancada |
| Causa inicial de corrupción NTFS / estabilidad prolongada / hardware físico | Pendientes |

ISO consolidada de referencia: `@ISO_NAME@` — @ISO_BYTES@ bytes.

```text
SHA-256: @ISO_SHA@
```

La ISO se identifica aquí por nombre y hash; no está incluida en este paquete.
El escritorio actual procede de un disco r3 reanudado con kernel RC4, reparaciones
documentadas y CD RC3. No constituye una prueba desde cero de la ISO consolidada.

r5 añade un perfil de instrucciones nativas para familia >=5 y una regla
separada para Intel familia 5/modelo 3, independiente del stepping. Su candidata
y la fase funcional alcanzada se registran en [R5-STATUS.json](tables/R5-STATUS.json).

r6 integra parches directos de drivers en el perfil 486, conservando el selector
y los WIM nativos de r5. La candidata vigente, su hash y el alcance de la
validación constan en [R6-STATUS.json](tables/R6-STATUS.json).

## Contenido del paquete

Una sola documentación vigente, tablas generadas de los PE exactos, fuentes,
evidencias JSON seleccionadas, capturas y deltas de componentes. No se incluyen
Windows original, ISO, WIM, ROM, PDB, hives, discos de VM ni volcados RAM.
Las herramientas temporales que crean la cuenta privada no forman parte del
instalador ni del código público de reconstrucción.

La cuenta y el nombre de equipo del autor se ven en las capturas originales.
Los identificadores personales de los JSON públicos se sustituyen por marcadores;
los hashes de los informes locales originales quedan en el índice de evidencias.

Para comprobar el paquete extraído:

```powershell
python .\verify_package.py
```

## English summary

Windows 7 SP1 x86 reached a recovered desktop on an emulated 486. The same
installation subsequently booted to the desktop on an Intel i486DX2 at 66.67 MHz
with native CPUID disabled by the selected CPU model. The observer verified the
emulator's CPUID gate and instruction-handler bytes without modifying memory.
Existing software compatibility handled this boot; no new Windows patch was needed.

The final RC4 ISO was built twice with identical SHA-256 hashes. This proves
build reproducibility, not a completed clean installation. The working installation
required filesystem, registry and account recovery; the original NTFS corruption
trigger remains unknown. A fresh installation and the separate second-stage
checkpoint trial remain pending. The detailed report is in Spanish, with
machine-readable offset, component, revision and evidence tables.

This repository/package contains documentation, research sources and hash-checked
component deltas. It does not contain Windows installation media or VM images.
