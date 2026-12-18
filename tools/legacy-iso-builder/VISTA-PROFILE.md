# Perfil Vista SP2 x86 — r14 RC2

El catálogo `profiles/vista-editions.json` amplía ahora esta misma referencia a
las siete imágenes del original multiedición SP2 x86, con registro e
identificadores BCD propios de cada edición. Véanse [soporte de ediciones](EDITION-SUPPORT.md)
y [evidencias del multiedición](VISTA-EDITION-VALIDATION.json).
Los insumos y resultados siguientes describen la ruta Ultimate legada, que
se conserva. Los deltas, GRUB, PIT, CX8 y selector P24T son los mismos.

El perfil `vista` es independiente de `windows7` y usa la referencia final
Vista r14 RC2: componentes 486 RC5 y ruta nativa/OverDrive RC2. No integra los
candidatos posteriores de rmcast/netio, cuya investigación sigue separada.

## Insumos y operaciones

- ISO auditada: 2,786,983,936 bytes; SHA-256
  `a3bea31cd67c33aef6720dfdb6ccb3a9bceebecb4af6fe2dbbbb87d18e5a91ac`.
  Su nombre era `en_windows_vista_ultimate_sp2_x86_dvd.iso`; la identidad
  admitida la fija el hash, no el nombre ni una certificación de procedencia.
- Boot índices 1/2 e instalación Ultimate índice 1. Cuatro WIM nuevos:
  boot/install 486 y boot/install nativos. No hay WinRE anidado en esta receta.
- 28 componentes se reconstruyen mediante XOR/zlib desde originales exactos.
  Cada original y cada resultado tienen tamaño y SHA-256 obligatorios.
- 88 operaciones en las imágenes 486 (18/20/50) y 32 nativas (7/10/15).
  Las copias de System32, WinSxS, DriverStore y BCD se derivan de la comparación
  completa de inventarios originales y de referencia. No se borran archivos.
- Los BCD se reconstruyen con Offreg mediante claves/valores explícitos.
  El exportador de laboratorio comprobó equivalencia de todas sus claves y
  valores frente a cada referencia. El perfil no contiene hives completos.
- La raíz Autounattend.xml del medio de entrada se excluye de la salida.
  La instalación conserva la elección de cuenta de OOBE y exige SAM sin
  cuentas precreadas adicionales. Los defaults NSI/RPC y DLL se fijan a Vista.

## Componentes preservados

El kernel 486 mantiene 55 desvíos CAS64 directos; los 15 drivers aceptados,
180 sitios directos. Los doce sitios de drivers que conservaban el respaldo
#UD siguen así. No se vuelve a introducir el dispatcher en MSRPC paginable.
La ampliación de VirtualSize de los drivers y la corrección CI RC5 permanecen.

Los bytes resultantes reproducen las primitivas y sus guardas existentes:
UP/no PAE, RAM ordinaria, alineación y páginas admitidas, permisos, flags,
excepciones y limpieza. No se amplía ese contrato a SMP, MMIO o atomicidad
frente a DMA/NMI/SMI. No se cambian los contratos Performance/Strict.

El perfil 486 conserva el reloj de tiempo transcurrido basado en PIT0/PIT2:
QPC de 1,193,182 Hz y ciclos sintéticos de 100 MHz. Los 100 MHz no son una
medición del procesador. No se reemplaza por un contador por lectura/trap.

Sin CPUID o familia efectiva <=4 se elige 486. Familia >=5 elige componentes
nativos; GenuineIntel familia 5/modelo 3 conserva el tratamiento P24T para
todos sus steppings. El núcleo, NTDLL, CI y drivers CAS del perfil nativo son
los originales. Su HAL P24T adapta las cinco lecturas PM con TSC calibrado
contra PIT; otros modelos conservan las lecturas de puerto originales.

Vista también conserva su guard de microcódigo pre-P6 y el guard WinSAT de
MMX real, presentes en la revisión aceptada. No se fabrica una puntuación ni
se instala el reloj sintético 486 en el perfil nativo. La elección instala un
perfil: cambiar de CPU posteriormente no sustituye los archivos instalados.

GRUB conserva el selector y la corrección CR4 anterior a Windows, junto con
las tablas HOT-433A. La imagen es idéntica a la referencia r14 RC2:
`9c1076a6ce7579b1d339a31b6ac81bd31454a0e929856eec3bf9631321c685d7`.
Los recursos se buscan en `private-assets/vista` dentro del paquete local,
con sus hashes fijados en `profiles/vista.json`.

El masterizado Vista usa ISO9660/Joliet y conserva los nombres Joliet largos
del DVD. Su configuración está separada del UDF/ISO9660/Joliet de Windows 7.
El checkpoint de masterizado incluye la identidad del perfil correcto.

## Comando

```powershell
python build_iso.py --profile vista --source C:\Medios\vista-original.iso --assets C:\Recursos --wimlib C:\Herramientas\wimlib\wimlib-imagex.exe --work C:\Trabajo\vista-nuevo --output C:\Medios\vista-486-nuevo.iso
```

También se puede seleccionar Vista en la misma ventana que Windows 7.
La app comprueba recursos y espacio, usa salidas nuevas y conserva logs y
checkpoints. No instala herramientas, inicia VM o toca el registro/BCD vivo.

El hash de una ISO generada no acredita arranque o instalación. La validación
de esta entrega y sus pendientes se registran en STATUS.json. La construcción
desde originales no promete el hash del antiguo contenedor r14 RC2 ni igualdad
byte por byte de dos construcciones completas: WIM/Offreg tienen metadatos.

## Procedencia técnica

Perfil derivado de los WIM r14 RC2 y las recetas Vista conservadas, contrastadas
con la ISO original. Código y documentación histórica:
[vista-486-research](https://github.com/RubberWarrior1999/vista-486-research).
Las imágenes de referencia solo se usaron para exportar y comprobar el perfil;
la app distribuida requiere originales y deltas, no esas imágenes preparadas.

La enumeración de registro usa
[OREnumValue de Microsoft](https://learn.microsoft.com/en-us/windows/win32/devnotes/orenumvalue),
solo sobre hives privados de trabajo. Windows, GRUB y bibliotecas conservan
sus derechos y licencias; los recursos binarios de GRUB no están en el ZIP de
código ni en la carpeta preparada para GitHub.
