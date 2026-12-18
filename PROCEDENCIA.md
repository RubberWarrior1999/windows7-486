# Procedencia y distribución

Este paquete documenta una investigación y sus resultados reproducibles.
No se asigna una licencia nueva a Windows, a código de terceros ni al conjunto
del repositorio. Las licencias de los materiales heredados deben revisarse antes
de elegir una licencia pública para las aportaciones propias.

## Antecedentes

- Parche de Vista 486, etapas PIT/BOOTMGR r8–r12: se trasladaron ideas y helpers
  con revisión de ABI, bytes y direcciones propios de Windows 7.
- Experimento Windows 7 OverDrive/ACPI: árbol de medio original, bibliotecas,
  tablas de plataforma, inyección ACPI, paginación WinPE y ajustes IFEO/heap.
- 86Box 6.0, variante local con corrección IDE: plataforma de ensayo; identidad
  del ejecutable fijada en el informe. No se redistribuyen el emulador ni ROM.
- Microsoft PE/PDB y binarios SP1 exactos: se identifican mediante hashes;
  no se redistribuyen sus archivos completos, símbolos, hives o medios.

Las rutas locales de los antecedentes están conservadas como `<WORKSPACE>`
en los manifiestos públicos. Son dependencias reales del código de investigación;
el ZIP no se presenta como un proyecto ya independiente de ellas.

## Referencias primarias consultadas

- [Formato PE de Microsoft](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format):
  distinción entre RVA, offset de archivo, secciones y directorios.
- [BCDEdit /set](https://learn.microsoft.com/en-us/windows-hardware/drivers/devtest/bcdedit--set):
  opciones de kernel/HAL y comportamiento documentado de nointegritychecks.
- [Bugcheck 0x6B](https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0x6b--process1-initialization-failed):
  nombre y parámetro NTSTATUS; las causas de esta prueba proceden de su contexto local.
- [MS-ERREF](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-erref/596a1078-e883-4972-9bbc-49e60bebca55):
  referencias de NTSTATUS, contrastadas con las constantes del código y las capturas.
- [Implementación CPUID de 86Box 6.0](https://github.com/86Box/86Box/blob/v6.0/src/cpu/x86_ops_misc.h#L1048-L1065)
  y [selección de CPU](https://github.com/86Box/86Box/blob/v6.0/src/cpu/cpu.c):
  política del intérprete. Los offsets del ejecutable concreto se verificaron localmente.
- [Código de PDB de Microsoft](https://github.com/microsoft/microsoft-pdb/blob/master/PDB/dbi/pdb.cpp):
  comprobación de correspondencia de símbolos.

Consultadas/verificadas para el cierre documental el 30-11-2026. No se copiaron
artículos extensos en este paquete. Los informes distinguen lo documentado por
esas fuentes de las observaciones e inferencias propias del experimento.

## Selección pública y archivo local

Los JSON seleccionados conservan la estructura técnica, estados, offsets y
hashes. Se sustituyen rutas personales de Downloads, nombre de usuario local y
SID concreto por marcadores. `EVIDENCE-INDEX.json` registra el SHA-256 del original
local y el del derivado público; no se afirma que ambos archivos sean idénticos.
Los originales se conservan privadamente. Las copias públicas tapan con rectángulos opacos los campos de identidad del equipo, sin cambiar los demás píxeles; screenshots/REDACTION-REPORT.json documenta hashes, zonas y comprobación.

Los ayudantes temporales con datos de la cuenta local se conservan en el
workspace privado para auditoría y se describen en el informe; no se incluyen
en este paquete público ni en la ISO. El inventario de fuentes registra las
exclusiones. No se extraen ni distribuyen secretos de SAM.

Antes de sustituir la documentación parcial se guardó un único archivo local
con sus textos originales y hashes. No se incluye en el paquete público.
Los antiguos README/LEEME ahora remiten a la referencia consolidada. Las tablas
históricas originales y los medios probados se conservan sin modificarlos.
