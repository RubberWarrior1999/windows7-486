## Conservación de medios — 1 de diciembre de 2026

> Registro histórico: hubo más retiradas de discos/RAM el 03-12 y archivo CAS de bases/dependencias el 15-12. Las rutas antiguas no implican archivos sueltos presentes. Véase [CURRENT-STATE.md](CURRENT-STATE.md).

Por petición del autor se eliminaron 10 discos raw de ensayo del
parche 486 y 26 ISO anteriores o diagnósticas, además de la ISO
temporal creada para comprobar esta limpieza. Los checkpoints y las copias
anteriores a las reparaciones ya no están disponibles como discos reanudables;
sus referencias en los informes describen el historial. Se conservan sus
fuentes, registros, capturas, muestras de memoria y tablas.

Se conservan el sistema que llegó al escritorio con DX2 sin CPUID,
`windows7-486/r4/vm/disk.img`, su auxiliar de paginación y la ISO vigente
`Windows7-SP1-x86-486-Pentium-ACPI-r6-rc2-direct-drivers.iso`.
También permanece el escritorio independiente del proyecto anterior
`windows7-overdrive-acpi/vm/overdrive-256/disk.img`.
Los auxiliares y plantillas de arranque, originales y WIM de reconstrucción
permanecen intactos. La VM r4 apunta ahora al DVD r6 RC2 conservado.

Antes del borrado se generó otra ISO completa desde el árbol de DVD y los
WIM congelados, sin usar ISO antiguas ni discos instalados. Los 886 archivos
se comprobaron en ISO9660, Joliet y UDF, y el resultado coincidió con r6 RC2:

```text
4,704,704,512 bytes
SHA-256 7ca23e0327296a484fd4bec009078b91b838ad44c36fcd5fe49819aaae1eb7a2
```

Los SHA-256 completos del disco final, su auxiliar y la ISO fueron iguales
antes y después del borrado. El registro local está en
`windows7-486/cleanup-executed.json`; la prueba del remaster está en
`windows7-486/cleanup-reproduction-ready.json`. La recuperación de espacio
medida durante el borrado fue de 147.36 GiB. El tamaño lógico de las
imágenes sparse no equivale al espacio físico recuperado.

Esta limpieza no añade una prueba de instalación limpia ni de estabilidad.

Para repetir solamente el masterizado con las entradas congeladas conservadas,
desde el directorio padre del proyecto y con una salida nueva:

```powershell
$env:WINDOWS7_486_REVISION='r6'
python .\windows7-486\master_iso.py --output C:\W7-486\r6-copia.iso --content-revision r6 --single-boot-entry --source-date-epoch 1298505600 --extra-files-manifest .\windows7-486\r6\cpu-extra-files.json
```

Esta ruta requiere el workspace de payloads descrito en REPRODUCCION.md;
el ZIP público sigue sin incluir Windows, WIM o imágenes de disco.
