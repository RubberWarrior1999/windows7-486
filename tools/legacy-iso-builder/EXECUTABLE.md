# Ejecutable portátil — Vista / Windows 7

La compilación **Legacy ISO Builder 0.1.1** genera un solo archivo
`Legacy-ISO-Builder-0.1.1-win64.exe`. Incluye Python, Tkinter, pycdlib,
wimlib y los recursos GRUB/auxiliares fijados por hash. **No hace falta instalar
Python ni descargar esos recursos por separado.**

El anfitrión comprobado es **Windows 11 x64**, con sus API `wimgapi.dll` y
`offreg.dll` disponibles en System32. No necesita una sesión de administrador.
Vista y Windows 7 x86 son los destinos de la ISO; no se ha probado ejecutar
esta app dentro de esos sistemas antiguos.

## Uso

1. Para usar los parches de red de esta revisión, abrir `Legacy-ISO-Builder-0.1.1-win64.exe`. Se puede generar desde este repositorio con las instrucciones de compilación de abajo. La release 0.1.0 contiene el ejecutable anterior.
2. Seleccionar una ISO con los WIM originales indicados en README/perfiles.
3. Pulsar **Generar ISO**.
4. Al terminar, pulsar **Abrir resultados** para ver la ISO, sus registros y el recibo de validación.

La app identifica automáticamente **Windows 7 SP1 x86** o **Vista
SP2 x86** mediante el hash de la ISO de referencia o los hashes completos
de sus dos WIM originales; el nombre del archivo no decide el perfil.
Windows 7 genera Starter, Home Basic, Home Premium, Professional y Ultimate,
cada una con su registro propio, en ambas rutas de CPU. Vista conserva las siete
imágenes del multiedición: Business, Home Basic, Home Premium, Ultimate,
Home Basic N, Business N y Starter. Setup conserva su elección de edición/clave.
Los seis paquetes de parches están dentro del `.exe`, incluidos los dos paquetes de drivers de red.
No se eligen paquetes, herramientas, sistema, carpeta de trabajo ni salida.

Cada ejecución crea su propia carpeta bajo **Descargas / Legacy ISO Builder**.
La ISO terminada queda allí, junto a `AUTOMATIC.json` y la subcarpeta `trabajo`
con los logs y checkpoints. Las ejecuciones posteriores crean carpetas distintas:
no se sobrescribe la original ni una ISO generada anteriormente. Las entradas
no compatibles se rechazan antes de crear la carpeta de resultados.

La ventana utiliza el motor en un hilo del mismo proceso, sin ejecutar otro
Python. Sólo se ejecuta por separado el wimlib incluido. El programa no instala
Windows, no inicia una VM y no cambia el registro ni el BCD del anfitrión.
La entrada se lee sin modificarla y las salidas existentes se rechazan.

Se exige espacio de trabajo más una reserva de 10 GiB; para una ISO original
el chequeo normalmente pide alrededor de 29 GiB libres. Las salidas incompletas
y sus logs no se eliminan automáticamente. El `.exe` es una compilación
experimental sin firma de código; la release incluye su SHA-256.

## Diagnóstico y línea de comandos

En PowerShell, esperar a que termine un ejecutable gráfico antes de leer su
resultado:

```powershell
$app = ".\Legacy-ISO-Builder-0.1.1-win64.exe"
Start-Process -FilePath $app -ArgumentList '--self-test --report "D:\Tests\app-check.json"' -Wait -WindowStyle Hidden
```

El self-test comprueba recursos, paquetes, API nativas, wimlib y la ventana
oculta. No genera una ISO ni arranca Windows. Ejemplo de construcción:

```powershell
Start-Process -FilePath $app -ArgumentList '--source "D:\ISO\vista-original.iso" --report "D:\Tests\vista-result.json"' -Wait -WindowStyle Hidden
```

El mismo comando admite la original de Windows 7 y elige su perfil. Como
opción avanzada, `--results-root "D:\Resultados"` cambia la carpeta padre;
la ventana normal no requiere esa elección. Los argumentos manuales anteriores
`--profile`, `--work` y `--output` siguen disponibles juntos.
El original anterior de Vista Ultimate sigue admitido. Las entradas BCD se
asocian con los identificadores propios de cada edición; los datos de los
parches permanecen iguales. Véase [soporte de ediciones](EDITION-SUPPORT.md).

## Checkpoints y recompilación

Los recursos de la ISO se copian verificados a la carpeta de trabajo. Así,
`MASTER-INPUTS.json` sigue siendo utilizable cuando el `.exe` termina y se
retira su directorio temporal. `--resume-master` sólo repite el masterizado
tras comprobar todos los insumos; no recupera una integración WIM incompleta.

Para exportar recursos, herramientas y licencias a una carpeta nueva:

```powershell
Start-Process -FilePath $app -ArgumentList '--export-resources "D:\BuildInputs\legacy-iso" --report "D:\Tests\export.json"' -Wait -WindowStyle Hidden
```

Para **recompilar** sí se necesita Python y el entorno de construcción:

```powershell
python -m venv D:\BuildEnv\legacy-iso
D:\BuildEnv\legacy-iso\Scripts\python.exe -m pip install -r requirements-build.txt
D:\BuildEnv\legacy-iso\Scripts\python.exe build_exe.py --assets D:\BuildInputs\legacy-iso\assets --wimlib D:\BuildInputs\legacy-iso\tools\wimlib\wimlib-imagex.exe --licenses D:\BuildInputs\legacy-iso\licenses --work D:\BuildOutput\legacy-iso-new
```

Código y recetas se publican en el repo; los binarios van sólo como assets de
release. Las licencias y fuentes de dependencias están en `licenses` al exportar
y en el ZIP de avisos de la release. No se incluyen ISO originales, discos
instalados, hives de cuentas ni volcados de memoria.

Generar una ISO no acredita un nuevo arranque ni una instalación limpia. Las
pruebas de la versión 0.1.1 se registran en [NETWORK-CX8-VALIDATION.json](NETWORK-CX8-VALIDATION.json). El registro de la entrega anterior es [EXECUTABLE-VALIDATION.json](EXECUTABLE-VALIDATION.json).
