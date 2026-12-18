# Reconstrucción y comprobación

> Publicación del 17-12-2026: parte de los medios privados se archivó mediante CAS; revisar [CURRENT-STATE.md](CURRENT-STATE.md) antes de asumir rutas existentes. La instalación original se completó con reparaciones; queda pendiente repetirla desde cero usando solamente la última ISO.

Esta receta reúne las de r1–r4. El paquete público permite recuperar los nueve
componentes exactos a partir de sus originales, y conserva los constructores
de WIM/ISO. **No es un instalador autónomo después de extraer el ZIP**: la
reconstrucción de la ISO exige además los originales, hives, bootstrap, WIM
congelados y herramientas enumerados en los manifiestos.

## 1. Comprobar lo descargado

Desde la raíz del paquete extraído:

```powershell
python .\verify_package.py
```

Comprueba tamaños, SHA-256, lista de archivos y enlaces Markdown locales.
La verificación del ZIP completo está también en su archivo `.zip.sha256`.
El paquete omite deliberadamente Windows, ROM, discos de VM, RAM y hives.

## 2. Recuperar los nueve componentes RC4

Se necesita Python con biblioteca estándar. Crear una carpeta de originales
exactos con estos nombres:

```text
ntoskrnl.exe   halacpi.dll   winload.exe   ntdll.dll   ci.dll
bootmgr-app.exe   BOOTMGR   winlogon.exe   winsetup.dll
```

`bootmgr-app.exe` es la aplicación interna descomprimida del BOOTMGR fijado;
no es BOOTMGR renombrado. [COMPONENTS.json](tables/COMPONENTS.json) fija cada
entrada por tamaño y SHA-256. Los originales se obtienen del medio propio;
no se incluyen en el paquete.

```powershell
python .\restore_components.py --input-dir C:\W7-486\originales --output-dir C:\W7-486\componentes-rc4
```

El directorio de salida debe ser nuevo. El aplicador valida todas las fuentes
y reconstrucciones antes de crearlo. No modifica las entradas, BCD, registro
ni discos. El resultado es un conjunto de componentes, no Windows instalado.
El kernel de salida es `nt486krn.exe`; la HAL, `hal486.dll`. El plan WIM indica
dónde van las demás copias y respaldos. El delta XOR comprimido incluye las
cabeceras, rellenos y BOOTMGR empaquetado, con hash final obligatorio.

Se verificaron las nueve reconstrucciones exactas, el rechazo de un original
incorrecto y el rechazo de un directorio existente. Véase
[DELTA-VERIFICATION.json](tables/DELTA-VERIFICATION.json).

El delta r3 se conserva aparte para reproducir el hito histórico de primera
etapa; no contiene la corrección CI ni CAS4. Su aplicador original está en las
fuentes. No mezclar sus offsets o binarios con RC4.

Para restaurar los cuatro componentes del perfil nativo r5 —HAL, Winload,
BOOTMGR instalado y BOOTNAT del DVD— usar los originales exactos correspondientes
y el mismo aplicador con su delta:

```powershell
python .\restore_components.py --patch .\Windows7-486-R5-native-components.w7p --input-dir C:\W7-486\originales --output-dir C:\W7-486\componentes-nativos-r5
```

Sus identidades están en [R5-NATIVE-COMPONENTS.json](tables/R5-NATIVE-COMPONENTS.json).
Se comprobó la reconstrucción exacta de los cuatro resultados. Esto no
reconstruye por sí solo los BCD, hives o el medio completo.

## 3. Entorno conservado para generar la ISO

Los ejemplos siguientes se ejecutan desde el **directorio padre del proyecto
de trabajo `windows7-486`**, con los payloads originales todavía presentes.
El subdirectorio `sources/windows7-486` de este paquete contiene código y
manifiestos públicos; no contiene ese workspace de payloads completo.

Requisitos registrados:

- Python de 64 bits; entorno registrado Python 3.14.7 en Windows.
- pefile, Capstone, Unicorn, pycdlib y dependencias del proyecto OverDrive,
  conservadas en `windows7-overdrive-acpi/tools/python`.
- wimlib-imagex 1.14.5; SHA-256
  `34c0c4165591ad1f592837ed99d08273c58d6ed3fe0ed6360cf34e7b0739b353`.
- WIMGAPI para lectura y Offreg para los hives privados. No se usa el registro
  vivo del anfitrión para almacenar los cambios del invitado.
- boot.wim e install.wim originales, WinRE, árbol de DVD y source-inventory
  del proyecto OverDrive; SHA-256 y tamaños en RECONSTRUCTION-INPUTS.json.
- WIM RC3/RC4 verificados, componentes parcheados y hives/BCD privados según
  el plan, además de ACPIBOOT.IMG y 486boot.exe fijados por hash.
- WSL y el compilador correspondiente solo al recompilar los auxiliares;
  las recetas que usan payloads congelados reutilizan el ejecutable fijado.

Los módulos y herramientas no se redistribuyen aquí. Las rutas `<WORKSPACE>`
de los manifiestos públicos son marcadores informativos. El constructor RC4
reproducible puede reubicar las rutas históricas de Downloads al padre actual,
pero eso no recupera archivos ausentes. `common.py`, `media_common.py` y los
helpers heredados conservan dependencias relativas al proyecto anterior.
No se probó un despliegue de este kit aislado en otra máquina.

## 4. ISO consolidada reproducible RC4

En el workspace retenido, con `r96` y sus WIM RC4 íntegros:

```powershell
$env:WINDOWS7_486_REVISION='r4'
python .\windows7-486\build_reproducible_rc4.py --build-revision r200 --output C:\W7-486\Windows7-486-RC4-mi-copia.iso
```

El directorio de salida debe existir y la ISO y `windows7-486/r200` deben ser
nuevos. r200 es un espacio de trabajo, no una revisión nueva. El constructor
comprueba los componentes y WIM, ocho valores del registro y cinco DLL,
ausencia de cuentas precreadas, fuentes embebidas, metadatos ISO y contenido.
No modifica r96, la ISO anterior ni un disco de VM.

Para elegir otro padre ya preparado:

```powershell
python .\windows7-486\build_reproducible_rc4.py --parent-workspace .\windows7-486\r96 --build-revision r201 --output C:\W7-486\Windows7-486-RC4-otra-copia.iso
```

r97/r98 fueron las dos construcciones verificadas de referencia. Resultado:

```text
Windows7-SP1-x86-486-ACPI-r4-rc4-reproducible.iso
2,472,192,000 bytes
SHA-256 3f0ac8bdef18eff0dc6760a1a1d217f11909a0011027b11c31b5624c43fce46d
```

El epoch fijo es 1298505600; no se altera el reloj del anfitrión. La igualdad
bit a bit depende también de las fuentes que se incrustan y de las herramientas.
Los 29 archivos de fuentes/manifiesto exactos embebidos en la ISO se conservan en
`frozen-iso-recipe/486-BUILD-SOURCES.ZIP` con su hash en RECONSTRUCTION-INPUTS.json.
La documentación nueva no se ha reinsertado en la ISO, para conservar el hash
de las dos construcciones ya verificadas. El paquete documental se entrega aparte.

## 5. Reintegrar el kernel CAS4 desde los WIM RC3

La ruta histórica construyó RC4 en r96; usar otro directorio nuevo:

```powershell
$env:WINDOWS7_486_REVISION='r4'
python .\windows7-486\build_r4_rc4.py --build-revision r202 --output C:\W7-486\Windows7-486-RC4-reintegrada.iso
```

Este constructor toma los WIM RC3 congelados, sustituye el kernel privado en
boot 1/2, install 1 y WinRE 1, actualiza el WinRE anidado y verifica todas las
rutas. Frente a RC3 solo cambian boot.wim/install.wim. Esta ruta no fija todos
los metadatos del contenedor y no promete el hash de la edición reproducible.

Para auditar la generación del kernel y sus pruebas aisladas, en una copia
de trabajo separada que conserve las entradas fijadas:

```powershell
$env:WINDOWS7_486_REVISION='r4'
python .\windows7-486\patch_user_cas_alignment.py
python .\windows7-486\test_user_cas_alignment.py --alignment-candidate
python .\windows7-486\test_ci_policy.py --alignment-candidate
```

Estos generadores escriben resultados de desarrollo; no ejecutarlos sobre la
revisión sellada solo para obtener otra ISO. `WINDOWS7_486_REVISION` es necesario:
el valor predeterminado histórico de los helpers es **r2**.

## 6. Reproducir r3, la ISO que completó la primera etapa

Desde los WIM r3 congelados:

```powershell
python .\windows7-486\rebuild_first_stage_iso.py --build-revision r203 --output C:\W7-486\Windows7-486-r3-local.iso
```

Añadir `--verify-only` para comprobar entradas sin generar la ISO. Para volver
a integrar los WIM desde sus fuentes y el plan r3:

```powershell
python .\windows7-486\rebuild_first_stage_iso.py --build-revision r204 --reintegrate-wims --output C:\W7-486\Windows7-486-r3-reintegrada.iso
```

Se conserva `GENERAR-ISO-PRIMERA-ETAPA-R3.ps1` como wrapper. No es necesario
cambiar la política de PowerShell del anfitrión: el comando Python sirve como
alternativa directa. Los modos r90 y r91 verificaron estas dos rutas; las ISO
no se arrancaron de nuevo y no corrigen el 0x6B de r3.

Para reconstruir el medio **r4 RC3 congelado**, no CAS4:

```powershell
python .\windows7-486\rebuild_first_stage_iso.py --source-revision r4 --build-revision r205 --output C:\W7-486\Windows7-486-r4-RC3-local.iso
```

La prueba equivalente r92 pasó; reintegrar desde cero los WIM r4 con ese
coordinador no se había validado. Para RC4 usar las rutas de las secciones 4/5.

## 7. Mapa de fuentes del desarrollo completo

| Área | Scripts principales |
| --- | --- |
| Entradas, PDB y auditoría | prepare_inputs.py, symbols.py, audit.py, stage2_prepare.py |
| CPU, CAS, #UD y PE | cpu.py, bridge.py, global_ud.py, cx8_primitive*.py, pe_overlay.py, port_ud.py, finish_components.py |
| PIT y contador sintético | clock_port.py, timer_dual.py, timer_reload.py, timer_boundary.py, timer_models.py, cycle_scale.py |
| r3 / WRMSR | prepare_revision3.py, rebuild_hal.py, test_hal_tsc.py |
| CI y BCD r4 | patch_ci_policy.py, prepare_r4_bcd.py, prepare_r4_installed_bcd.py, test_ci_policy.py |
| CAS4 y auditoría general | patch_user_cas_alignment.py, test_user_cas_alignment.py, audit_all_cas_components.py, classify_cas_audit.py |
| Hives, WIM y medio | guest_hive.py, media_plan.py, prepare_media_helpers.py, prepare_bootstrap.py, build_wims.py, wim_read.py, master_iso.py |
| ISO final | build_r4_rc4.py, build_reproducible_rc4.py, verify_installer_registry.py, iso_reproducible.py |
| Lectura/diagnóstico | observe_trial.py, read_runtime.py, read_progress.py, read_cpu_control.py, read_installation_wsl.py, ram_snapshot.py |
| DX2 sin CPUID | locate_86box_cpuid_gate.py, read_native_cpuid_gate.py, inspect_desktop_identity.py |
| Checkpoint independiente | prepare_clean_checkpoint_test.py, clone_clean_checkpoint.py, apply_clean_checkpoint_wsl.py, activate_clean_checkpoint_trial.py, restore_repaired_working_vm.py |
| Documentación unificada | consolidate_documentation.py, verify_package.py, restore_components.py |

El orden histórico inicial fue port r1 → stage2/clock/#UD → componentes →
auxiliares/plan/bootstrap → admisión → WIM → ISO; después HAL r3 → CI/BCD r4
→ catálogo RC3 → CAS4 → ISO reproducible. Los scripts de cada etapa pueden
negarse a sobrescribir o actualizar manifiestos: no es una lista para ejecutar
ciegamente sobre el workspace sellado.

## 8. Arranque y futura prueba independiente

Perfil: un 486 con FPU, 256 MiB, intérprete, HOT-433A y orden de discos descrito
en el informe. Iniciar por ACPI desde el DVD; en reinicios elegir el Windows
instalado manteniendo esa inyección. Una prueba desde cero debe usar otro disco
vacío y mantener DX2 desde el arranque del CD para validar todo el recorrido.

La copia del checkpoint ya preparada conserva el original y no tiene usuarios
prefijados. Antes de intercambiar discos se requiere un apagado normal del
Windows actual, preservar su disco/configuración/NVR y verificar que 86Box esté
detenido. No se montan volúmenes NTFS para escritura mientras la VM está activa.
Los scripts de activación/restauración son específicos del ensayo local y
exigen los manifiestos de identidad/apagado; no son un instalador público.

Crear la ISO, comprobar hashes o ejecutar pruebas aisladas no satisface la
aceptación funcional. Debe quedar registrada por separado la secuencia completa
Setup → OOBE → usuario elegido → escritorio → reinicio sin reparaciones.

La optimización posterior de drivers y su receta están en
[R6-DIRECT-DRIVERS.md](R6-DIRECT-DRIVERS.md). Usa copias nuevas de los WIM RC4 y
conserva el selector y los WIM nativos de r5; no modifica las revisiones anteriores.
