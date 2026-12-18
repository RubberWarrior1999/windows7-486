# Legacy ISO Builder — Windows 7 / Vista

Una aplicación Windows con motor común y dos perfiles independientes para
HOT-433A. Conserva GRUB, PIT, CX8 y la selección de instrucciones nativas/P24T.

**Ejecutable sin instalar Python:** la release 0.1.0 preview incluye Python,
Tkinter, pycdlib, wimlib y los recursos necesarios en un único `.exe` para
Windows x64. Consulte [uso y recompilación](EXECUTABLE.md). El anfitrión
comprobado es Windows 11 x64; los destinos son las cinco ediciones de Windows 7
SP1 x86 y las siete de Vista SP2 x86 indicadas aquí. Los requisitos y comandos Python de este documento
corresponden a ejecutar los fuentes. En el `.exe` actualizado sólo se elige
la ISO original: el sistema se detecta por hash y las salidas se crean en
Descargas / Legacy ISO Builder, en una carpeta nueva por ejecución.

| Perfil | Componentes de referencia | WIM generados |
| --- | --- | --- |
| `windows7` | Starter, Home Basic, Home Premium, Professional y Ultimate SP1 x86; RC4, r6 RC2 y nativos/P24T r5 | Seis, incluido WinRE; cinco imágenes en cada install.wim |
| `vista` | Business, Home Basic, Home Premium, Ultimate, Home Basic N, Business N y Starter SP2 x86; 486 RC5 y nativos/P24T r14 RC2 | Cuatro, sin WinRE anidado; siete imágenes en cada install.wim |

Vista usa sus hashes, deltas, copias BCD y defaults de servicios propios.
Véase [el perfil Vista](VISTA-PROFILE.md). El alcance probado está en STATUS.json;
las pruebas de construcción son independientes del arranque/instalación.

## Qué hace

1. Identifica una ISO por su hash de referencia o por los dos WIM originales completos, sin montarla ni modificarla.
2. Verifica los WIM originales y extrae los componentes exactos y WinRE cuando
   lo incluye la receta del sistema elegido.
3. Aplica sus deltas verificados y comprueba cada hash de salida.
4. Crea desde los originales los WIM 486 y nativos. Aplica las operaciones
   registradas, prepara BCD/hives en memoria con Offreg e integra WinRE cuando
   la receta lo incluye.
5. Verifica cada operación en WIM, los componentes CPU originales del perfil
   nativo, el índice de arranque, los valores SAM/RPC y DLL de servicios en cada edición.
6. Genera una ISO con una entrada El Torito GRUB y comprueba el contenido por
   ISO9660/Joliet; Windows 7 añade UDF. También verifica el catálogo de arranque.

No usa WIM previamente parcheados, discos instalados, cuentas de usuario ni
el registro/BCD del anfitrión. Conserva las salidas incompletas y logs ante
un fallo; no borra automáticamente las carpetas de trabajo.

## Requisitos para ejecutar los fuentes

- Windows anfitrión compatible con Python 3.12 o superior; Tkinter para la
  ventana. Vista y 7 son los sistemas destino que se parchean fuera de línea.
- pycdlib 1.22.0, versión conservada usada en esta validación.
- wimlib-imagex 1.14.5 y sus DLL, con ejecutable de referencia SHA-256
  `34c0c4165591ad1f592837ed99d08273c58d6ed3fe0ed6360cf34e7b0739b353`.
- `C:\Windows\System32\wimgapi.dll` y `offreg.dll`. Este programa no instala
  DLL ni cambia permisos. Si falta una dependencia, informa el error.
- Carpeta de recursos GRUB/auxiliares que coincida con `profiles/windows7.json`.
- Para Windows 7: ISO original inglesa Ultimate SP1 x86:
  2,564,476,928 bytes, SHA-256
  `e2c009a66d63a742941f5087acae1aa438dcbe87010bddd53884b1af6b22c940`.
  También se aceptan DVD de otra edición con la misma pareja completa de WIM;
  véase [soporte de ediciones](EDITION-SUPPORT.md). La salida incluye las cinco
  imágenes originales y permite elegir la edición en Setup.
- Para Vista multiedición SP2 x86: `en_windows_vista_sp2_x86_dvd_342266.iso`,
  3,243,413,504 bytes; SHA-256
  `9c36fed4255bd05a8506b2da88f9aad73643395e155e609398aacd2b5276289c`.
- También se conserva Vista Ultimate SP2 x86 legada, 2,786,983,936 bytes; SHA-256
  `a3bea31cd67c33aef6720dfdb6ccb3a9bceebecb4af6fe2dbbbb87d18e5a91ac`.
- Espacio para originales extraídos, seis WIM nuevos y la ISO de salida,
  conservando una reserva adicional. La aplicación comprueba espacio antes.

Los deltas públicos están incluidos. Los archivos Windows no lo están. En el
árbol de fuentes, los recursos GRUB/auxiliares y las herramientas se suministran
por separado. La release `.exe` sí los incluye, con licencias y enlaces de
fuentes. Se pueden exportar del ejecutable para recompilar sin depender de
carpetas del autor; véase EXECUTABLE.md.

## Uso

Abrir `Abrir-aplicacion.cmd`, o ejecutar `python build_iso.py --gui`.
Elegir sistema destino, ISO, recursos, wimlib, carpeta de trabajo nueva e ISO
de salida nueva. La misma carpeta de recursos puede alojar Windows 7 en su
raíz y los recursos de Vista en la subcarpeta `vista`.
La GUI utiliza exactamente el mismo motor que la línea de comandos.

```powershell
python build_iso.py --profile windows7 --source C:\Medios\original.iso --assets C:\Recursos\win7 --wimlib C:\Herramientas\wimlib\wimlib-imagex.exe --work C:\Trabajo\win7-nuevo --output C:\Medios\win7-486-nuevo.iso
```

Para Vista usar `--profile vista` y sus originales; el comando completo está
en [VISTA-PROFILE.md](VISTA-PROFILE.md). No cambiar de perfil reutilizando un
workspace anterior: cada construcción usa su carpeta nueva.

Si pycdlib ya está en una carpeta de módulos independiente, añadir
`--python-modules C:\Herramientas\python-modules`. No se descargan herramientas
ni se ejecuta pip automáticamente.

Se admite un directorio original extraído como `--source` para investigación.
En ese modo se fijan los WIM y los componentes requeridos, pero no se certifica
que todo el árbol corresponda byte por byte a la ISO de referencia. Los archivos
adicionales del directorio se incluyen; usar solamente un árbol original limpio.

La carpeta de trabajo y la salida deben ser nuevas e independientes de la
entrada. No hay reanudación automática de WIM incompletos: conservar los logs
y usar otro workspace al corregir un error. Un solo constructor por workspace.

Cuando los WIM ya pasaron todas sus comprobaciones, se guarda un checkpoint
`MASTER-INPUTS.json` con tamaño/SHA-256 de cada archivo destinado a la ISO.
Si falla solamente el masterizado, se puede repetir esa etapa verificando
primero todas esas identidades, sin modificar o volver a integrar los WIM:

```powershell
python build_iso.py --resume-master C:\Trabajo\win7-nuevo --output C:\Medios\win7-486-otro.iso
```

## CPU y límites preservados

- Sin CPUID/hoja 1 o familia <=4: perfil 486, con rechazo del 386 y requisito FPU.
- Familia >=5: perfil de instrucciones nativas. Intel familia 5/modelo 3 conserva
  tratamiento P24T para todos sus steppings y calibración TSC/PIT del PM timer.
- Windows 7: 66 sitios CAS64 directos del kernel, 342 en 28 drivers.
  Vista: 55 sitios del kernel, 180 en 15 drivers. Se mantiene el respaldo #UD.
  Los deltas se reproducen sin cambiar su atomicidad, permisos o contratos.
- MSRPC/storvsc mantienen la ruta anterior: no se reinstala el dispatcher que
  provocó 0xD1 con estado paginable.
- El PIT 486 sigue siendo un reloj de tiempo transcurrido; no un incremento
  por lectura. Se mantiene la separación respecto al perfil nativo/P24T.
- GRUB/ACPI siguen siendo específicos de HOT-433A y necesarios en cada arranque.
  Cambiar de CPU después de instalar no sustituye los componentes instalados.
- El auxiliar de intercambio es independiente y opcional para el lanzador;
  esta versión no crea ni conecta un disco de VM. El perfil histórico de 256 MiB
  utilizó ese auxiliar. No elegirlo como destino de instalación.

## Verificación y alcance

```powershell
python -m unittest -v test_builder test_automatic test_editions test_vista_editions
```

La construcción deja `BUILD.log`, `BUILD-STATE.json` y logs wimlib en el
workspace, y un SHA-256/recibo junto a la ISO terminada. La extracción y los
errores conservados no deben confundirse con una prueba de arranque.

Se fijan las fechas del masterizado y la semilla UDF. La reproducción exacta
de los binarios se comprueba por hashes. La igualdad byte por byte de dos ISO
completas reconstruidas desde originales **no está acreditada**: Offreg y WIM
pueden introducir metadatos distintos. Tampoco se promete el hash de la ISO
histórica r6 RC2, cuyo procedimiento de construcción fue diferente.

Hace falta probar por separado el arranque y una instalación limpia hasta
OOBE/escritorio. El éxito de esas pruebas no se deduce de haber generado una ISO.

## Procedencia

El flujo ISO original -> modificaciones WIM -> ISO nueva se inspiró en la
organización del proyecto [Win7on486 de Bob Pony](https://github.com/TheBobPony/Win7on486).
Este motor no incorpora su inyección ACPI ni su emulador de instrucciones.

Los deltas, los helpers adaptados y la receta proceden de
[windows7-486](https://github.com/RubberWarrior1999/windows7-486), revisión
`80ab81e1286f2497e3b7576f17afc0faced1034b`, y sus manifiestos finales r6/r5.
El exportador de laboratorio queda fuera de esta carpeta pública. Windows,
GRUB y bibliotecas conservan sus autores y licencias correspondientes; no se
asigna una licencia nueva a materiales de terceros.

El perfil Vista deriva de las fuentes, recetas e imágenes de referencia
[vista-486-research](https://github.com/RubberWarrior1999/vista-486-research),
contrastadas con la ISO original. Sus auxiliares están en helper-sources/vista.
