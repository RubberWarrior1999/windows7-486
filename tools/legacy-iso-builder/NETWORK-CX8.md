# CX8 directo en los drivers de red

La compilación 0.1.1 conserva en cada DVD los perfiles 486 y nativo. En el perfil 486 añade tres desvíos sobre binarios x86 concretos.

| Sistema | Driver | Función | RVA del nuevo sitio | SHA-256 del driver resultante |
|---|---|---|---:|---|
| Vista SP2 | netio.sys | ConstructNewCacheEntry | `0x8522` | `84f766872ae64b8fd0accf874a88095b92880af17fe1eb9e670b1781ec96e7ed` |
| Vista SP2 | rmcast.sys | InterlockedFlushSList | `0x134D` | `4afbf2a24c395fac7ef355d5dac82896928d7ae8075d719ff16ad123c200cbb5` |
| Windows 7 SP1 | netio.sys | ConstructNewCacheEntry | `0x894F` | `f9d4a318a4a96ec3f9fad39a64336daf784ef244cfcecc5d32ba584c22c674a4` |

En ambos NETIO se siguió la rama que lleva desde la función pública hasta su fragmento separado. El desvío ejecuta la operación CAS y reproduce la instrucción de comparación desplazada antes de volver al código original. En RMCAST se conserva el operando basado en EBP. Los tres binarios comprueban además que la entrada del directorio de páginas permita escritura y derivan las entradas con PAT al respaldo. Sigue vigente el contrato de uniprocesador, kernel sin PAE y RAM ordinaria. Los demás drivers mantienen sus implementaciones previas.

El constructor aplica deltas al original identificado por SHA-256. Verifica la identidad de cada destino antes de modificarlo y vuelve a leer las copias 486 y nativas en los WIM de salida. NETIO se incluye en WinPE y en cada edición instalada, además de WinRE en Windows 7. Vista contiene RMCAST en las imágenes de instalación.

Se probaron los siete desvíos presentes en estos tres binarios, incluidos los cuatro anteriores. Los 441 casos diferenciales entraron por el RVA del sitio y contrastaron la salida con la instrucción nativa. Cubren éxito y fallo del CAS, registros, flags, retorno de las instrucciones desplazadas, dos bases de carga y rechazo de memoria fuera del contrato. Se verificaron las escrituras de ambos dwords con IF desactivado en la ruta software. En el host Windows se comprobó la admisión PE mediante `SEC_IMAGE_NO_EXECUTE` y la conservación de todas las entradas IAT existentes.

En seis arranques de un programa de prueba independiente bajo QEMU TCG, con paginación y CR0.WP activos, los contadores de los drivers registraron dos operaciones software por sitio en el 486 y dos nativas por sitio en el Pentium. Cada par incluyó comparación igual y distinta. Este ensayo ejecutó los sitios en anillo 0 fuera de Windows.

## Repetir las pruebas de los sitios

Extraiga los originales que corresponden a las huellas indicadas en [el inventario de sitios](verification/network-cx8-sites.json). Coloque `netio.sys` y `rmcast.sys` en `originales/vista`, y el NETIO de Windows 7 en `originales/windows7`. Con Python 3.12 o superior, pefile y Unicorn instalados, ejecute desde la carpeta de la aplicación:

```powershell
python verification/verify_network_cx8.py originales
```

El verificador reconstruye los tres archivos desde los deltas de la aplicación en una carpeta temporal y comprueba la identidad y el comportamiento de sus bytes. Para generar las ISO basta con el EXE portátil.

## Verificación dentro de Windows

Con ambas ISO finales, WinPE arrancó en el HOT-433A con un Intel 486DX4 a 100 MHz emulado por 86Box. La lista de módulos del kernel contenía el NETIO modificado de cada sistema. Se compararon los bytes de los desvíos y del despachador, el tamaño cargado y la importación de KeNumberProcessors. Los contadores del despachador estaban en cero en esa muestra. El DVD final en un PC genérico de QEMU con CPU 486 mostró TRAP 6 en el cargador antes de activar paginación.

En otro ensayo, Windows PE de Vista 6.0.6002 y Windows 7 6.1.7601 arrancaron bajo QEMU con Core 2 Duo y sus kernels originales. La enumeración de módulos confirmó NETIO en ambos y RMCAST en Vista. Para este ensayo se entregó a WinPE el RMCAST de la imagen de instalación. Quedan pendientes la ejecución observada durante tráfico multicast y una instalación limpia de esta revisión. Las huellas de las dos ISO y los resultados están en [el registro de verificación](NETWORK-CX8-VALIDATION.json).
