# Estado actual de la investigación y publicación

Actualizado el 17-12-2026 para `RubberWarrior1999/windows7-486`.

## Resultado aceptado

La instalación de Windows 7 Ultimate SP1 x86 **se completó con ajustes y
reparaciones durante el proceso**, incluyendo OOBE, creación/recuperación de
cuenta, inicio de sesión y escritorio. El usuario confirmó expresamente este
alcance el 17-12-2026. «Sistema recuperado» describe esas intervenciones;
no significa que la instalación quedara sin terminar.

El mismo sistema llegó después al escritorio con Intel i486DX2 sin CPUID
nativo. La prueba anterior con Pentium OverDrive también tiene escritorio y
captura de System Properties conservados. [NO-CPUID.md](NO-CPUID.md) documenta
el mecanismo, la identidad de familia 4 y el reloj sintético.

Última revisión del medio documentada: **r6 RC2**, SHA-256
`7ca23e0327296a484fd4bec009078b91b838ad44c36fcd5fe49819aaae1eb7a2`.
Cada informe histórico conserva su propia fecha y condiciones.

## Lo pendiente

- Repetir desde disco vacío toda la instalación con la última ISO, sin las
  reparaciones manuales usadas durante el desarrollo.
- Una instalación íntegra iniciada desde cero en DX2 sin CPUID; el DX2
  documentado arrancó el sistema ya instalado.
- Hardware físico, otras placas, estabilidad prolongada y cobertura de todas
  las aplicaciones y drivers. El entorno acreditado es 86Box/HOT-433A.

## Medios y checkpoints

La conservación de medios descrita el 30-11 y 01-12 es histórica. El 03-12 se
retiraron más discos de ensayo y volcados RAM de 256 MiB, incluido el antiguo
disco independiente del OverDrive. La copia del checkpoint de segunda fase no
se llegó a ensayar antes de su eliminación.

El mantenimiento del 15-12 archivó bases y dependencias mediante un almacén
local CAS. Estos archivos Windows no están en el repositorio. Las rutas
históricas pueden no existir como archivos sueltos: se deben recuperar los
insumos exactos del archivo privado o los medios originales propios,
respetando sus hashes. El repositorio no publica ese archivo privado.

No volver a ejecutar inventarios o limpiezas del almacén sellado para crear
otra copia. Este trabajo de conservación no se reanudó para publicar.

## Entrega y continuidad

Se verificó el paquete público anterior de 364 archivos y se preparó una copia
separada. Se añadieron fuentes históricas OverDrive, capturas originales y
la explicación CPUID contrastada con el código y las evidencias conservadas.
No se iniciaron VM ni se repitieron experimentos aceptados durante la publicación.
El manifiesto y `verify_package.py` permiten comprobar los archivos publicados.

Para continuar la investigación: recuperar solamente los medios necesarios por
identidad, crear una VM/disco nuevos y validar el recorrido completo. Esta
publicación no modifica los contratos Performance/Strict ni sus referencias.

## Copia pública y privacidad — 17-12-2026

Se revisaron siete capturas y se censuraron cuatro con rectángulos opacos.
Se verificó identidad de todos los píxeles fuera de esas zonas. Los originales
y el historial local anterior se mantienen fuera del árbol público.
Tres herramientas documentales/de lectura sustituyen identificadores personales
por marcadores o parámetros configurables; los parches de CPU, las primitivas
CAS64 y sus contratos no se modificaron. La entrega se publica con un historial
nuevo para no incluir los originales censurados en commits anteriores.
Véanse screenshots/README.md y PUBLIC-SOURCE-REDACTIONS.json.

## Resumen para colaboración ACPI — 17-12-2026

Se añade [el resumen en inglés para Bob](TECHNICAL-HANDOFF-FOR-BOB.md),
con referencias fijadas por commit y alcance propuesto de un PR opcional
de inyección ACPI desde winload. Documenta el reloj PIT, la ruta P24T,
los parches directos CX8 y sus límites. Es una entrega documental; no se
integró ni probó una ruta nueva, no se iniciaron VM ni se modificaron
los binarios, contratos o referencias protegidas. La validación completa
desde la ISO final sigue pendiente.


## Portable executable release — 2026-12-18

A standalone Vista/Windows 7 ISO builder is now supplied as a release asset, with sources under tools/legacy-iso-builder. It includes Python 3.14.7, Tk/Tcl 9.0.4, pycdlib 1.22.0, wimlib 1.14.5 and the pinned boot resources. Windows 11 x64 is the checked host; target editions remain Windows 7 Ultimate SP1 x86 and Vista Ultimate SP2 x86.

Eleven source guard tests passed. The final executable passed the hidden-GUI/resource checks with Python absent from PATH, exported its resources, and generated a Vista ISO from the exact original: 5425747968 bytes, SHA-256 fb6e852972a5719e60b309f48141ec56ba0e2f8ee4bd0b91f5d3e0042602c27a. All 739 ISO payloads were verified; checkpoints retain their resources after the EXE exits. This is not a new boot or installation test. A Windows 7 original-ISO build was not repeated for this executable release.

At the owner's request, main is consolidated to one commit while retaining all existing research files. The previous full history was backed up locally before the rewrite. Executable usage, hashes and validation are in tools/legacy-iso-builder/EXECUTABLE.md and EXECUTABLE-VALIDATION.json.


## Automatic portable frontend — 2026-12-18

The bundled GUI now asks only for the original ISO. It identifies the exact supported Vista/Windows 7 original using byte size and SHA-256, and creates a unique persistent result folder under Downloads/Legacy ISO Builder. The four patch packages and the tools remain embedded. Source CLI controls remain available.

Sixteen guard tests passed. With Python absent from PATH, the final EXE passed its GUI/resource checks and built a complete Vista ISO using only the original ISO as build input: 5425747968 bytes, SHA-256 9c79c0d1f40e78f43517d4f317f1a5f849c232be4e084eddbfff7c0889f20af6. All 739 payloads were verified and checkpoint inputs survived EXE exit. The engine, profiles and patch packages were unchanged in this revision; GRUB, PIT, CX8 and OverDrive selection are preserved. Windows 7 original-ISO generation and guest installation were not repeated.

The same mutable preview release is updated; main and its preview tag are consolidated at the same single root commit. Previous sources and release assets were backed up locally. See tools/legacy-iso-builder/EXECUTABLE-VALIDATION.json for current executable evidence and SHA-256.


## Windows 7 multiedition builder — 2026-12-18

The portable builder now integrates Starter, Home Basic, Home Premium, Professional and Ultimate from the pinned English Windows 7 SP1 x86 WIM pair. Both CPU routes have five install images. Each uses its own original registry; audited absent driver targets are omitted, and the Ultimate-only ei.cfg setting is removed. GRUB, PIT, CX8, OverDrive selection, base profile JSON and the four delta packages are unchanged.

Twenty-two tests passed. Six WIM files were generated from retained verified original extracted files, with each replacement and all stock SAM/RPC/native CPU invariants checked. 30 offline hives were independently compared for exact logical preservation except declared edits; absent drivers stayed absent. The compiled EXE passed its ISO-only GUI/resource checks without Python in PATH and mastered the verified checkpoint to the same ISO bytes. A new Windows 7 original ISO file build or guest installation was not performed. See tools/legacy-iso-builder/EDITION-VALIDATION.json and EXECUTABLE-VALIDATION.json.

Vista Ultimate remains supported. Vista Home Basic, Home Premium and Business remain pending: the retained source contains only Ultimate, and the owner will download the multiedition original later into Downloads. Do not mark those editions tested or enabled until their images and components are verified.

The existing preview release is updated and main/tag are consolidated at one root commit. All 541 previous research/source files are retained; prior history and release assets were verified and backed up locally before replacement.


## Vista multiedition builder — 2026-12-18

The supplied Vista SP2 x86 original was verified against SHA-256 9c36fed4255bd05a8506b2da88f9aad73643395e155e609398aacd2b5276289c. Both CPU routes now retain Business, Home Basic, Home Premium, Ultimate, Home Basic N, Business N and Starter. The legacy Ultimate source remains accepted. All binary patch inputs and targets match the existing reference; base profiles, the four delta packages, GRUB, PIT, CX8 and OverDrive selection are unchanged.

The initial build stopped on a Business BCD-Template key with WinError 2. A catalog now binds the equivalent existing per-edition object key identifiers after checking roles, identical patch policies and original preconditions. Only registry key paths are rebound; element data and before checks remain unchanged. Windows 7 full recipe expansion matches the previously accepted SHA-256 02d6fdd4102c1a23252bf1c882ecd6341f9779416ddb6dba3eb186310abe4ee5.

Thirty tests passed. The final standalone EXE, with Python absent from PATH, accepted only the downloaded original ISO as build input and generated four verified WIM files with seven install images per route. The ISO is 6049538048 bytes, SHA-256 2cefcee5d4a42626462eac470d8d196b346c664e7ce07a77f2ac9ea915009082, with 745 payloads verified through ISO9660/Joliet. Independent checks compared 56 edited hives for exact declared changes, 42 SYSTEM/SOFTWARE/SAM hives for byte identity, and all fourteen edition metadata sets. Existing BCD object identifiers are preserved. No new guest boot/installation was performed, and Windows 7 WIM construction was not repeated. See tools/legacy-iso-builder/VISTA-EDITION-VALIDATION.json.

Main and its preview tag are consolidated at one root commit while preserving all 546 previous files. The previous source history, release assets and initial failed experiment were retained locally. The executable release is updated at the same preview URL. Next validation: a new guest installation of the generated multiedition media; no VM was started in this phase.

## Código fuente del constructor 0.1.1, 18-12-2026

Se generaron las ISO multiedición de Vista y 7 y se verificaron 92 copias de los drivers. Los dos WinPE cargaron NETIO en un 486DX4. El historial de instalación anterior corresponde a sus revisiones originales. Véanse los [resultados de los tres nuevos sitios CX8](tools/legacy-iso-builder/NETWORK-CX8.md).
