> Historical cumulative report. Earlier pending statements describe earlier stages; see ../README.md and the repository root for the final scope.

# Windows 7 en Pentium OverDrive: registro de conservación

## Cierre de esta prueba: escritorio confirmado; reinicio pospuesto

Se observó el escritorio con Inicio y barra de tareas antes de las 21:21:00 EDT: aproximadamente 28 min 03 s desde que se abrió esta VM. Se guardó una captura nativa completa y se volvió a verificar el estado real de CI.dll después del escritorio. No hubo reparación en RAM ni sobrescritura del winload instalado. El cargador alternativo y el BCD están en el auxiliar separado, con la entrada original conservada. El usuario pidió dejar el reinicio para después: el registro reboot-1 está marcado como no iniciado, con started_utc nulo. No se afirma persistencia validada mediante ese reinicio.

El acceso nuevo en Descargas es Windows 7 OverDrive - Sin Test Mode.lnk. Su lanzador impide abrir una segunda instancia de 86Box; la configuración original comparte el mismo disco NTFS. Se conservó el acceso original. La ISO candidata de instalación sigue intacta y todavía usa Test Mode. La integración de esta ruta en todos los medios y la instalación limpia siguen pendientes. No se cambiaron los 83 MHz actuales ni se inició una prueba 486.

Ver BOOT-TIME-COMPARISON-20261021.md para los límites de los tiempos, HAL-CLOCK-PORTABILITY-20261021.md para la calibración futura y work/no-testmode-installed/runtime-validation.json para las comprobaciones. La captura es work/no-testmode-installed/desktop-no-testmode.png. No se afirma un récord mundial.

## Resultado actual de la prueba instalada / Current installed-trial result

Se observó el escritorio completo con Test Mode apagado en esta prueba; ver runtime-validation.json. El cargador, HAL y Winlogon son persistentes y no hubo reparación en RAM. El reinicio posterior y la instalación desde cero siguen pendientes.

## Estado actual — cargador alternativo implementado y en validación

La prueba WinPE ya cargó nuestra HAL TSC con TESTSIGNING apagado en BCD, creó el pagefile y avanzó el reloj. Su consulta nativa de indicadores no está disponible: se verificaron callbacks CI nulos, y no se afirma que la sonda completa haya pasado. Ya arrancó una segunda prueba del Windows instalado desde un auxiliar separado: odload y HAL se observaron en RAM. La entrada, configuración y auxiliar originales están conservados; la candidata de instalación permanece intacta. El estado real de CI.dll ya confirma Test Mode apagado; inicio de sesión/escritorio y reinicios de esta segunda prueba aún no están validados. Ver NO-TESTMODE-IMPLEMENTATION-20261021.md; los estados inferiores describen hitos anteriores.

## Estado posterior — firma de la HAL rechazada; configuración original recuperada

La prueba normal con TESTSIGNING apagado mostró 0xc0000428 en halacpi-tsc.dll. La recuperación automática había cargado WinRE, no el escritorio; no se trazó su instrucción de bloqueo. El BCD original quedó restaurado byte por byte (TESTSIGNING y recoveryenabled activados) el 21 de octubre a las 20:00:59 EDT. La VM está apagada durante la investigación; no hay un nuevo arranque al escritorio que registrar después de esta restauración. El primer escritorio y el reinicio exitoso anteriores siguen siendo resultados válidos con Test Mode.

Se investigaron dos vías y se contrastó el cargador x86 exacto con código fuente primario y símbolos de Microsoft. No se ha instalado un cargador alternativo ni cambiado la ISO. Ver NO-TESTMODE-RESEARCH-20261021.md para el plan concreto, direcciones verificadas, alcance de la validación de firmas, prueba WinPE aislada y alternativa de temporizador en el emulador. Las entradas inferiores sobre TESTSIGNING apagado describen pruebas históricas; el estado actual es el restaurado.

## Diagnóstico del mensaje «Windows is loading files» en la prueba sin Test Mode



El primer intento (PID 17012) cargó WinRE del disco instalado, no se cuenta como arranque normal exitoso. Se leyó solo la cabecera de /Recovery/13dfe082-c264-11f1-8231-a6b04a391022/Winre.wim mediante loop NTFS de solo lectura: GUID b33d0860-544e-4553-bc30-83517e7bac73, una imagen. Ese GUID coincidió con las cabeceras WIM en RAM. La HAL modificada y un kernel ejecutándose no se observaron en las muestras. Se pausó 86Box y se cerró esa carga antes de observar un sistema de recuperación ejecutándose; no se lanzó una reparación automática mediante la interfaz.



Se reabrió la misma VM a las 15:16:09 EDT, PID 12908, conservando TESTSIGNING apagado y todas las demás opciones BCD. Se pidió al usuario elegir «Start Windows Normally» si aparece Windows Error Recovery. Todavía no se ha establecido la causa de entrar en recuperación: no debe atribuirse sin evidencia a un rechazo de firma ni contarse como validación de Test Mode apagado. Ver recovery-source-confirmed.json, boot-source.json y normal-retry.json en work/testsigning-off-20261021.



## Prueba posterior: TESTSIGNING desactivado en la instalación existente



El usuario pidió desactivar Test Mode. Tras su apagado limpio y comprobar que 86Box había terminado, se leyó el BCD real de Boot/BCD en la partición FAT16 del disco auxiliar. Se guardó la copia BCD-before. Mediante libhivex de solo lectura se identificó el cargador predeterminado {13dfe081-c264-11f1-8231-a6b04a391022}, y se cambió únicamente el booleano 16000049 de 01 a 00. La edición afectó un byte del hive (offset 10732) y un byte del disco auxiliar (offset 102325228). Se compararon todas las opciones BCD y el disco auxiliar completo de 256 MiB: solo cambió ese byte. nointegritychecks permanece apagado; no se parcheó ningún ejecutable, no se ocultó cosméticamente la marca y no se modificó el anfitrión.



Nuevo arranque a las 15:08:56 EDT del 21 de octubre, PID anfitrión 17012, mismo OverDrive/interprete/placa/256 MiB, sin parche RAM. El resultado del arranque y la desaparición de la marca siguen pendientes. La candidata ISO y sus plantillas BCD aún llevan TESTSIGNING activado: este experimento solo cambia la instalación existente. No demuestra todavía que todos los componentes modificados puedan ejecutarse sin ese modo. Evidencia: work/testsigning-off-20261021/{extraction.json,hive-edit.json,apply.json,boot.json}. Script reversible: set_installed_testsigning.py.



## Estado actual — primer escritorio y primer reinicio posterior exitoso



El primer escritorio se confirmó el 21 de octubre aproximadamente a las 13:38 EDT, después del arreglo temporal en RAM. Posteriormente se integró el plazo de Winlogon de 30.000 a 600.000 ms de forma permanente en System32/WinSxS del disco instalado y en las fuentes de la ISO candidata. El nuevo arranque de 86Box comenzó a las 14:37:12 EDT; a las 14:50:36 EDT se verificó, mediante lectura de memoria, que Winlogon había cargado el código permanente desde disco, sin reaplicar el parche en RAM. Después el usuario confirmó el arranque exitoso en el contexto del regreso al escritorio. Se registra así el primer reinicio posterior a la reparación que llegó al escritorio, con confirmación del usuario; no se tomó una nueva captura independiente ni se midió la hora exacta de llegada.



Esto es distinto del primer reinicio automático de Setup, que anteriormente cayó en GRUB y necesitó intervención: ese problema sigue pendiente. Tampoco demuestra todavía una instalación completa desde disco vacío usando la candidata. Los detalles de RAM, HAL/temporizador, ACPI, IDE, heap/IFEO, firmas, Winlogon, reparación NTFS, offsets, hashes y limitaciones se conservan en este registro y sus informes. No hubo parche de código de ntdll en Windows 7; la necesidad del ajuste heap/IFEO en una instalación limpia sigue sin demostrarse mediante A/B.



Las entradas inferiores son instantáneas históricas: las frases «pendiente», «solo en RAM» o «disco sin modificar» describen su momento y quedan superadas por este estado actual. Evidencia nueva: work/winlogon-integration/maintenance/post-repair-desktop-confirmation.json y loaded-winlogon-verification.json.



## Arranque posterior verificado — 18:50:36 UTC (14:50 EDT)



El nuevo proceso de 86Box iniciado a las 18:37:12 UTC cargó Winlogon (PID invitado 424, base 0x680000) desde el disco reparado. Una lectura de memoria sin permisos de escritura confirmó el fragmento completo reubicado y el inmediato de 600.000 ms. No se reaplicó el parche en RAM. Esta prueba confirma la carga del arreglo permanente, pero todavía no confirma que este nuevo login haya terminado ni valida una instalación limpia de la candidata. Evidencia: work/winlogon-integration/maintenance/loaded-winlogon-verification.json.



Registro provisional del 21 de octubre de 2026. Debe leerse junto con los registros originales conservados en el paquete. No se ha validado todavía el recorrido completo «disco vacío → Setup → OOBE → primer login → escritorio sin reparaciones».



## ISO original eliminada por el usuario



Después de verificar la candidata, el usuario eliminó Win7_Ult_SP1_English_x32.iso. La candidata sigue en Descargas y los WIM originales extraídos de work/source/sources siguen presentes. El kit actualizado y la candidata permiten crear una VM vacía sin esa ISO original; la identidad/hash de la fuente eliminada se conserva como evidencia histórica.



## Corrección permanente confirmada en el disco instalado



El disco ya contiene Winlogon con el máximo de 600.000 ms en System32 y WinSxS. Tras recuperación nativa de NTFS en WinPE, se verificaron bytes, dos enlaces, seguridad conservada y estado limpio del volumen. No depende ya de volver a escribir ese cambio en RAM. El arranque posterior se valida por separado; no equivale a una instalación limpia sin reparaciones. Ver WINLOGON-INSTALLED-DISK-20261021.md. Se eliminaron las cuatro ISO de prueba viejas tras verificar la candidata y el kit; la candidata está en Descargas.



## Integración verificada de los medios — 21 de octubre, después del primer escritorio



La ISO candidata ya está en Descargas: Windows7-SP1-x86-OverDrive-83MHz-256MB-candidate.iso, 2.448.736.256 bytes, SHA256 `6de7e9ab779e647fec48b064f3b558d9986b2e3f7d2df47601bf52337d4de0ef`. Contiene el timeout de Winlogon de 600.000 ms en System32 y WinSxS de WinPE e instalación. Se actualizaron diez rutas en cinco índices de tres WIM, con firma experimental, comprobaciones aisladas y verificación completa. La lectura de la ISO comparó 878 archivos: 876 idénticos; solo boot.wim e install.wim difieren. También se verificaron ambos WIM por ISO9660 y UDF, BOOTMGR y el catálogo de arranque.



Ver WINLOGON-INTEGRATION-20261021.md para offsets, hashes, scripts, firma y límites de mantenimiento/SFC. No se modificó ntdll en esta integración. La ISO es una candidata: su instalación desde cero y la aceptación del archivo por Windows no están validadas todavía.



El usuario reinició la VM después del escritorio, antes de parchear su disco; volvió la barra de arranque. Se cerró el emulador durante ese arranque para preparar mantenimiento offline; no fue un apagado limpio confirmado de Windows. La comprobación NTFS detectó volumen sin cierre limpio (código 15). Se guardaron y verificaron los originales; NO se forzó ninguna escritura ni se ejecutó ntfsfix. El disco instalado todavía no se ha actualizado: se prepara una sesión WinPE nativa para recuperar el diario y aplicar el archivo. Cualquier resultado posterior debe registrarse por separado.



## Hito confirmado por el usuario: aproximadamente 13:38 EDT — escritorio alcanzado



El 21 de octubre de 2026 el usuario informó «ya llego al escritorio». Se registra la hora de confirmación, no el instante exacto en que apareció. Antes se habían observado userinit.exe, dwm.exe y explorer.exe a las 13:04:30, y «Preparing your desktop...» a las 13:05. No se obtuvo una nueva captura independiente ni se comprobó todavía la respuesta de aplicaciones o un reinicio posterior. Las entradas anteriores son observaciones históricas y sus estados pendientes quedan actualizados por este hito.



Windows 7 Ultimate SP1 x86 llegó al escritorio en la configuración Pentium OverDrive 83 MHz / 256 MiB / Shuttle HOT-433A del 86Box 6.0 privado. Este resultado demuestra que esta ejecución alcanzó el escritorio, pero todavía NO valida «disco vacío → instalación → OOBE → primer login → escritorio sin reparaciones»: hubo un reinicio manual tras la consola GRUB y una corrección de la espera de inicio de LogonUI aplicada exclusivamente en RAM de Winlogon. Esa corrección no está integrada en el disco ni en la ISO y no está validada su persistencia tras reiniciar. No se hizo ningún cambio adicional al invitado para registrar este hito.



Entre el parche temporal de las 12:42:17 y esta confirmación transcurrieron aproximadamente 56 minutos de reloj del anfitrión, incluyendo una pausa manual; NO es el tiempo activo de instalación ni una medición exacta del primer login. No se ha medido un tiempo total de instalación comparable: hubo esperas con monitor en ahorro, pausas y otras intervenciones. Conservar además el script test_winlogon_timeout.py, su diario JSON y WINLOGON-STARTUP-TIMEOUT-20261021.md: los ZIP anteriores preceden a esta corrección y a este escritorio. No se eliminó ningún disco, ISO ni evidencia.



## Actualización: 13:05 EDT — primer login y preparación del escritorio



Se confirmó visualmente «Preparing your desktop...». La lectura de las 13:04:30 encontró userinit.exe, dwm.exe y explorer.exe, después de una espera en notificaciones de inicio de sesión. Los registros de seguridad examinados mostraron autenticación interactiva correcta (4624 tipo 2); los de Winlogon registraron la finalización de Profiles tras 89 segundos del invitado. Aún no se observó la barra de tareas/escritorio terminado.



Este avance requirió una prueba posterior a OOBE: a las 12:42:17 se amplió en RAM la espera de arranque de LogonUI de 30.000 a 600.000 ms, con guardas de binario, copia del valor original y lectura posterior. El ciclo de cierres normales de LogonUI se detuvo y a las 12:46 apareció Welcome. El plazo es un máximo y acaba al recibir ServerReadyEvent; no obliga a esperar diez minutos ni controla la demora posterior en Welcome. Ni el disco ni la ISO incorporan aún este cambio volátil. Ver WINLOGON-STARTUP-TIMEOUT-20261021.md. Esta ejecución no demuestra una instalación sin reparaciones: falta integrar la corrección, resolver el primer reinicio a GRUB y repetir desde disco vacío.



## Actualización: 12:10 EDT — OOBE terminó correctamente



Después de que el usuario completó los formularios y vio «Windows is finalizing your settings», volvió una pantalla negra. Esta vez el monitor seguía activo a 61 Hz. La lectura completa de UnattendGC confirmó «OOBE wizard finish has been called», IMAGE_STATE_UNDEPLOYABLE → IMAGE_STATE_COMPLETE y salidas 0x0 de OOBELdr/WinDeploy. Ambos setuperr.log estaban vacíos. Por tanto, OOBE sí terminó; todavía no se ha confirmado el primer escritorio. En RAM ya no estaban msoobe/windeploy; había LogonUI y aún no Explorer. No se reinició ni reparó el invitado. Evidencia: work/cbs-20261021-161018/2-setupact.log y runtime-20261021-firstlogin-current.json. Los ZIP previos son fotografías anteriores a este hito.



## Actualización confirmada: 11:56 EDT — pantalla negra resuelta



La pantalla negra NO era un bloqueo de OOBE: el monitor emulado estaba en ahorro DPMS. La lectura de estructuras de ventanas, usando el PDB exacto de win32k, encontró «Set Up Windows» y los campos para usuario/equipo ya creados, visibles y dentro del escritorio activo. El hilo principal esperaba mensajes normalmente en MSOOBE_DisplayUI → DirectUI → RealMsgWaitForMultipleObjectsEx. El código oficial de 86Box v6.0 confirmó que el indicador «Monitor en modo ahorro» depende de mon_dpms. El usuario cerró con Cancelar la configuración de vídeo que había abierto y luego utilizó ratón/teclado físicos dentro de la VM: apareció el formulario. Una nueva captura mostró la pantalla y el indicador cambió a 61 Hz. No hubo reinicio ni parche de Windows para resolverlo.



Mis informes anteriores de «espera persistente sin avance verificable» describían observaciones parciales; no deben interpretarse como prueba de un deadlock ni de un nuevo fallo de heap/ntdll. Debí comprobar antes el ahorro del monitor. La entrada remota capturó el ratón pero no logró despertar la pantalla; no se ha demostrado todavía por qué esa entrada no llegó igual que la física. El registro completo UnattendGC del disco sí contenía preparación del fondo y hallazgo de EULA, ausentes de la búsqueda parcial en RAM. Un aviso de TabletInputService fue seguido por más pasos y no impidió mostrar el formulario.



La espera con monitor apagado no debe contarse como tiempo de instalación activo. El formulario estaba preparado antes de comprobarlo visualmente, pero no se midió cuándo terminó de prepararse. OOBE todavía no ha terminado: falta crear la cuenta, completar las demás pantallas y llegar al primer escritorio. No cambia el problema anterior del primer reinicio a GRUB ni demuestra la necesidad del workaround LFH.



El ZIP principal conserva su fotografía anterior y su hash. Mantener también OOBE-DIAGNOSIS-SUPPLEMENT-20261021.zip, con esta corrección y las nuevas evidencias. Código de referencia: https://github.com/86Box/86Box/blob/v6.0/src/qt/qt_mainwindow.cpp



## Resultado comprobado y límites



Setup nativo llegó a copiar y aplicar Windows, terminó su fase 2, generó una BCD que conserva nuestro HAL y arrancó el sistema instalado. La preparación de dispositivos terminó. La operación de SppInstaller que parecía detenida terminó por sí sola con S_OK. Un reinicio posterior llegó a Windows. A las 10:27 EDT del 21 de octubre se observaron windeploy.exe, oobeldr.exe y msoobe.exe; el usuario había informado que apareció el ratón. Esto confirma que OOBE está ejecutándose, pero no que haya terminado ni que exista un escritorio utilizable.



El primer reinicio automático dejó una consola de GRUB. El usuario reinició manualmente antes de la observación de las 07:19. La causa de ese primer fallo sigue pendiente. Que un reinicio posterior funcione no convierte esta ejecución en una instalación totalmente desatendida. Tampoco se ha demostrado que el workaround de heap sea necesario en Windows 7.



La instalación de Vista anterior llegó al escritorio después de numerosas iteraciones y reparaciones; su disco fue eliminado por petición del usuario. Sus documentos bilingües se conservan por separado y también se incluyen en este archivo de conservación. Los resultados de Vista no equivalen a una instalación limpia validada de Windows 7.



## Máquina y medios



Configuración: Shuttle HOT-433A, BIOS hot433a_v451pg, Pentium OverDrive P24T a 83.333.333 Hz, multiplicador 2,5, 256 MiB de RAM, intérprete de CPU (dynarec desactivado), S3 Trio64 PCI, teclado y ratón PS/2, sincronización horaria desactivada. El anfitrión identifica un i7-1185G7. El tiempo de una prueba depende también de su carga y de la velocidad efectiva de emulación.



Se utiliza 86Box 6.0 build 9001 privado, con una corrección UMC IDE heredada de Vista. La función PCI 0 declara multifunción (bit 0x80); la función 1 declara ProgIF 0x00. No consta una modificación del núcleo de CPU. El ejecutable, DLL, recursos y ROM se guardan en el ZIP para no depender de que sobreviva la carpeta de Vista.



| Medio | Propósito y resultado |

|---|---|

| Win7_Ult_SP1_English_x32.iso | Fuente original intacta, Ultimate x86 SP1 6.1.7601.17514. install.wim pasó integridad completa. |

| windows7-ultimate-sp1-x32-esp.iso | Fuente anterior rechazada: install.wim ya estaba corrupto antes de parchearlo. Dos extractores produjeron el mismo archivo. Falló el recurso hwruklm.dat. |

| windows7-overdrive-winpe-test.iso | Diagnóstico WinPE; no tiene install.wim y no sirve para una instalación completa. |

| windows7-overdrive-test.iso | Primera variante completa, sin paginación adicional. Falló antes de licencia con 0xE0000100. |

| windows7-overdrive-paging-test.iso | Bootstrap v1 con 96 MiB de paginación; inicia X:\Sources\setup.exe directamente. Llegó a Upgrade/Custom. |

| windows7-overdrive-paging-standard-test.iso | Variante actual; bootstrap v2 inicia X:\setup.exe y conserva el flujo original del DVD. Aplicó Windows y llegó a procesos de OOBE. |



La fuente inglesa era UDF; la ISO reconstruida ofrece ISO9660/Joliet/UDF 2.60 para que GRUB4DOS encuentre BOOTMGR. install.wim final contiene únicamente Ultimate, exportada de índice 5 a índice 1. Se desactivó el autounattend de la fuente. Los hashes exactos de ISO, WIM, componentes y evidencias están en los JSON y en el manifiesto del paquete.



ISO actual: 2.442.668.032 bytes; SHA256 `8d2d1c11afada898c27bf8c0bf428687746c13191b1563b94fb86c35effa8bb7`.



Fuente inglesa: 2.564.476.928 bytes; SHA256 `e2c009a66d63a742941f5087acae1aa438dcbe87010bddd53884b1af6b22c940`.



## Cambios exactos



1. **Bypass de RAM de Ramtech.** En winsetup.dll x86 6.1.7601.17514, offset de archivo 0x8e7f5 / RVA 0x8f1f5: `77 07 3D 78 01` → `E9 04 00 00 00`. Se integra en sources del DVD y sources de boot.wim índice 2. El script comprueba firma única, versión, secciones, relocaciones, destino del salto y checksum. Pasaron 32 casos de ejecución y dos negativos. El log de Setup confirmó que continuó con 256 MiB frente al umbral de 376 MiB. Saltar el chequeo no aporta RAM ni impide agotar el commit.

2. **Temporizador HAL.** Se parte del HAL propio de Windows 7, no del de Vista. Cinco llamadas a READ_PORT_ULONG, RVA 0x961a, 0x96c5, 0x96e0, 0x97ef y 0xb740, se redirigen al shim de RVA 0x120f0. Fórmula: `((TSC * 184488345) >> 32) & 0xffffff`, equivalente al PM timer de 3.579.545 Hz con CPU a 83.333.333 Hz. Shim: `530f3189c189d3b89911ff0af7e189d1b89911ff0af7e301c825ffffff005bc20400`. Pasaron 1.006 casos aislados de aritmética, preservación de EBX y pila. No extrapolar a otra frecuencia sin recalcular y validar.

3. **Firma y alias HAL.** Firma privada de prueba SHA1 con fecha 2010, usando certificado de prueba de Vista (validez 2000–2045). No se alteró la confianza del anfitrión. El binario firmado se integra como System32/hal.dll, halacpi.dll y halacpi-tsc.dll en boot/1, boot/2 e instalación Ultimate. SHA256 firmado: `23332b447ffc66009c3f81efac8f79a0b7a9e29357e7745535d1c1177ffce027`. Las copias HAL de WinSxS permanecen originales; se usa el alias explícito para evitar una selección distinta. No se ha validado el comportamiento después de mantenimiento o actualizaciones.

4. **BCD y BCD-Template.** HAL 0x22000012 = halacpi-tsc.dll; DetectHAL 0x26000010 = 0; testsigning 0x16000049 = 1; nointegritychecks 0x16000048 = 0; DisableCrashAutoReboot 0x26000024 = 1; bootlog 0x26000090 = 1. Se modifica el BCD del DVD y las plantillas de los tres hives, incluidas las entradas BIOS winload a1943bbc-ea85-487c-97c7-c9ede908a38a y cbd971bf-b7b8-4885-951a-fa03044f5d71. La BCD creada por Setup heredó estas opciones: no se reparó a mano después de instalar. La memoria confirmó el shim y sus cinco llamadas en dos arranques del sistema instalado.

5. **Heap/LFH.** No se modificó código de ntdll ni del kernel. Se creó IFEO GlobalFlag, tipo REG_SZ UTF-16LE, valor `0x00000010`, por proceso; es tail checking, siguiendo el workaround de Vista. WinPE: csrss, vds, svchost, setup. Instalación: esos cuatro y services, lsass, sppsvc, SearchIndexer, spoolsv, msoobe, WinSAT, SearchProtocolHost, explorer y dwm. No se aplicó un GlobalFlag general de Session Manager. Su necesidad causal en Windows 7 no está demostrada: falta comparar una instalación limpia sin este cambio.

6. **Microcódigo y BSOD.** En los tres SYSTEM, ControlSet001/CrashControl/AutoReboot = DWORD 0. mcupdate_GenuineIntel.dll se renombra a .dll.overdrive-original conservando sus bytes, para omitir la ruta MSR 0x8b que falló en Vista. No se ha hecho un experimento separado que demuestre su necesidad en Windows 7.



## ACPI, GRUB y discos



GRUB2 reserva FACS en 0x90000 y prepara RSDP en 0x9ff00; durante la inyección el RSDP se reubica aproximadamente a 0x9f300 con EBDA 0x9f00. FADT usa PM I/O 0xe00 y SCI IRQ 9. Son tablas experimentales: no crean un chipset ACPI real ni un backend SCI funcional; no se anuncia APIC/HPET. El HAL utiliza TSC para evitar depender del PM timer de E/S inexistente. La configuración íntegra, FADT/DSDT y herramientas de arranque se conservan en la semilla.



Cadena: disquete → GRUB2/inyección → GRUB4DOS → búsqueda de BOOTMGR instalado, con alternativa al BOOTMGR del DVD. Se preserva el GRUB incrustado antes de la partición y los seis archivos limpios GRLDR, FADT, DSDT, G2VISTA, IORW y MENU.LST. La imagen auxiliar original limpia de 128 MiB se amplió en una copia FAT16 de 256 MiB, geometría 32/16/1024, partición LBA 2048, clúster 4 KiB. Se agregó O7SWAP.TAG. La semilla del kit reproduce exactamente el SHA256 del auxiliar limpio de 256 MiB y de su disquete de 1,44 MiB.



El auxiliar actual ya fue modificado por Setup: tiene MBR/VBR de Windows, BOOTMGR, Boot/BCD y paginación. No debe confundirse con la semilla limpia. Setup utilizó su partición como partición de sistema. El disco objetivo separado tiene 21.474.754.560 bytes lógicos, formato disperso, geometría 63/16/41610 y una partición NTFS desde LBA 2048. Las letras E:/D: vistas en WinPE no indican necesariamente la letra definitiva C: del sistema instalado.



## Paginación y lanzador



odboot.exe es un PE sin CRT compilado para i486, sin SSE/MMX/CMOV, importando kernel32 y user32. Winpeshl.ini de boot.wim índice 2 inicia ese programa. Busca entre C: y Z:, excluyendo X:, el marcador exacto `WIN7-OVERDRIVE-SWAP-7C795F9B-6FCE-40E2`; rechaza duplicados, volúmenes mayores de 300 MiB y espacio libre más pagefile existente inferior a 200 MiB. Ejecuta wpeutil CreatePageFile /path=<auxiliar>:\ODSWAP.SYS /size=96, espera éxito y registra X:\odboot.log y ODBOOT.LOG del auxiliar. No particiona ni formatea el destino. Pasaron diez casos simulados con Unicorn.



Se confirmó un archivo de 100.663.296 bytes y un límite de commit de 90.012 páginas frente a 65.436 sin él. El fallo inicial tenía 65.028/65.436 páginas comprometidas: quedaban 1,59 MiB de commit y 6,95 MiB de memoria disponible. Esto sustenta la hipótesis de agotamiento; no demuestra que todo 0xE0000100 tenga esa causa. Posteriormente Setup creó WinPEpge.sys de 256 MiB en el destino (límite 155.548 páginas). Windows instalado creó su propia paginación (límite observado 327.580 páginas). La RAM física siempre siguió en 256 MiB.



## Cronología y tiempos observados



Tiempos de anfitrión EDT salvo indicación. El reloj de invitado estaba heredado del BIOS y mostraba fechas distintas; no convertir sus duraciones en tiempos reales sin medición independiente.



| Momento | Evidencia / hecho |

|---|---|

| 18–19 oct | Fuente inglesa verificada; primer Setup completo falla antes de licencia sin paginación. |

| 19 oct, madrugada | Variante con paginación directa llega a Upgrade/Custom; el usuario se duerme unas siete horas. Esa espera no es un tiempo medido de instalación. |

| 19 oct 08:31:57 | El agente detiene y relanza 86Box para cambiar a la ISO standard, sin comprobar antes la pantalla. Esto explica la desaparición completa de la ventana; no quedó demostrado un fallo del invitado al escoger particiones. |

| 19 oct ~09:14 | Copying Windows files, formato NTFS nativo y paginación de Setup. |

| 20 oct 22:01:15 | Inicio del proceso actual PID 8624 mediante acceso directo. No asumir una ejecución continua desde el día 19. |

| 21 oct ~01:32 | Últimas escrituras nocturnas observadas; Panther acredita aplicación de imagen y fase 2 completas. |

| 21 oct antes de 07:19 | El usuario encuentra consola GRUB y reinicia manualmente. |

| 07:19–07:33 | Arranque instalado: System, después smss y setupcl. |

| 08:05–08:20 | Preparación de dispositivos: 35/76 → 49/76 → 63/76 → 74/78 → 78/78. El total cambió durante la enumeración; 100% era solo esta subfase. |

| 08:32 | CryptoSysPrep_Specialize devuelve 0. SppInstaller fase 24 / índice 2 / secuencia 27 parece no avanzar después. |

| 09:31:49 y 09:36:58 | Dos pausas breves de la interfaz para diagnóstico; se reanudó y verificó el estado. Sin escrituras de RAM ni parches nuevos. |

| 09:46–09:47 | Logs nuevos: secuencia 27 completada S_OK, pasos posteriores y petición de reinicio. setuperr vacío. |

| ~10:10 | Nuevo arranque confirmado por nuevas bases físicas de kernel/HAL y procesos nuevos. El HAL parcheado sigue coincidiendo. |

| 10:27 | Ejecutándose oobeldr y msoobe. Primer escritorio todavía no validado. |



35→49 tareas tardó 290,14 segundos de anfitrión: ~20,7 s/tarea en ese tramo. Otro promedio parcial fue ~18 s/tarea. No permite predecir tareas de licencia. WIMApplyImage registró 05:30:21→07:24:24, 1 h 54 min 3 s de reloj invitado. Desde lanzamiento 22:01 hasta escritura 01:32 fueron unas 3 h 31 min reales, incluyendo interacción y etapas distintas; no es una medida aislada de copia. No existe aún un tiempo de instalación hasta escritorio de Windows 7.



## Diagnóstico de la demora SPP



Setup esperaba mientras un hilo de sppsvc consumía CPU de usuario. Había margen de memoria; el intérprete seguía ejecutando código. Candidatos de marcos de interrupción apuntaban a aritmética escalar de sppobjs.dll alrededor de RVA 0xb68xx y sus bytes coincidían con el original. Esos marcos/pilas no equivalen a un contexto vivo garantizado: valores grandes no demuestran desbordamiento ni longitud corrupta. No se obtuvo PDB público de esa DLL (404 para los identificadores exactos); la operación criptográfica concreta no se identificó. No afirmar que era generación de RSA.



La secuencia 27 registró 13:52:15→14:28:25, 36 min 10 s de reloj invitado; se observó activa durante más de 64 minutos reales, sin extremos exactos medidos. Acabó S_OK por sí sola. La explicación más consistente es trabajo de licencias intensivo en CPU con un procesador de 83 MHz interpretado, no un bloqueo permanente. No se aplicó un parche adicional ni un reinicio para sacarla de ese punto. SPP-DIAGNOSIS-20261021.md conserva el diagnóstico bilingüe y sus límites.



## Conservación, reconstrucción y borrado futuro



Conservar juntos la ISO actual y WINDOWS7-RECONSTRUCTION-KIT-20261021.zip. El ZIP contiene ambos informes, scripts originales, JSON de pruebas, logs seleccionados, componentes modificados pequeños, semilla limpia del auxiliar, configuración/NVR y emulador completo con ROM. No incluye ISO/WIM, disco de Windows, auxiliar mutable completo, claves de firma privadas ni todas las dependencias de compilación de WSL. Su manifiesto SHA256 y comprobación CRC permiten verificar el archivo. El contenido representa esta fecha, no futuros cambios de OOBE.



Extraer el ZIP en una carpeta nueva. Con Python 3.11 o superior, ejecutar primero `python restore_preserved_vm.py --verify-seed`. Verifica la reconstrucción en memoria sin crear discos. Para otra prueba usar `python restore_preserved_vm.py --iso "RUTA/ISO-actual.iso" --new-vm "RUTA/carpeta-nueva"`. Rechaza un directorio existente y verifica el hash de la ISO; crea un disco disperso vacío de 20 GiB, auxiliar limpio de 256 MiB, disquete y configuración. La creación completa de otra VM no se ejecutó aquí para ahorrar espacio: solo se validó la semilla. Abrir después con Launch-VM.ps1 -VmPath "RUTA/carpeta-nueva". Nunca abrir dos procesos sobre los mismos discos.



Esto permite repetir una instalación experimental desde cero; no recupera cuentas, archivos personales, contraseñas, activación ni el estado actual del disco que se elimine. No garantiza el éxito pendiente. Si se borra la ISO original, reconstruir una ISO desde fuente limpia requerirá conseguir una copia con su SHA256 conocido y volver a preparar dependencias. Los scripts de compilación conservan rutas antiguas que hay que adaptar; no son un constructor universal de un clic.



Orden histórico de compilación: inspect_media.py → inspect_wim.sh → audit_components.py → patch_ram.py / patch_hal.py → prepare_hives.py → extract_templates.sh → patch_templates.py → firma HAL → validate_patches.py / verify_hives.py → build_wims.sh → build_iso.py; luego build_odboot.sh → validate_odboot.py → prepare_paging_wim.sh standard → prepare_paging_helper.py → build_iso.py --paging-standard → activate_paging_trial.py --standard, siempre con la VM detenida al cambiar sus medios. Requiere Python con pycdlib/pefile/Unicorn/Capstone, WSL, wimlib, hivex, GRUB, osslsigncode, compilador MinGW y binutils. La HAL ya firmada se conserva para reutilizar este binario exacto sin la clave privada.



No se ha borrado nada durante esta conservación. Antes de una limpieza futura: terminar de registrar OOBE, cerrar la VM correctamente, verificar ZIP e ISO conservados y decidir si se necesitan archivos del Windows instalado. Un disco disperso de 20 GiB lógicos no libera necesariamente 20 GiB físicos. La fuente original libera ~2,39 GiB; hay además variantes antiguas y WIM temporales cuya eliminación debe autorizarse por separado. Mantener la carpeta privada de 86Box hasta verificar que el paquete extraído dispone de emulador y ROM completos.



## Bare metal



La ISO es una base experimental para una prueba física, no un medio listo ni validado para instalar en una HOT-433A real. La ISO sola no incorpora toda la cadena externa GRUB/ACPI. Las tablas describen esta configuración emulada; no crean hardware ACPI, SCI o registros reales. El TSC escalado presupone la frecuencia indicada. El arreglo IDE es del dispositivo emulado de 86Box y no repara una placa física. En bare metal habría que comprobar BIOS, mapa de memoria, almacenamiento/ATAPI, interrupciones, temporización y reinicios. No escribir las imágenes auxiliares directamente sobre discos físicos que contengan datos. Incluso llegar al escritorio en 86Box no valida estos puntos.



## Evidencias y referencias



Consultar implementation-status.json (estado), iso-paging-standard-build.json (medio), hal-tsc-patch.json, bcd-template-patches.json, guest-hive-patches.json, *-validation.json y verificaciones WIM. RUNTIME-VALIDATION-20261019.md registra las variantes iniciales; RUNTIME-REVIEW-20261021.md y SPP-DIAGNOSIS-20261021.md registran el arranque instalado y SPP. evidence/ conserva Panther/BCD y observaciones de memoria seleccionadas. Los extractos de RAM son diagnósticos, no imágenes completas restaurables.



- Ramtech: https://rutube.ru/video/2e3f2f9cadcd1f6fdb9a31071a8fcceb/

- Hilo de bypass: https://www.sevenforums.com/threads/install-windows-7-on-computer-with-less-than-512mb-ram.20967/

- PE de Microsoft: https://learn.microsoft.com/en-us/windows/win32/debug/pe-format

- BCD/plantillas: https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/bcdboot-command-line-options-techref-di



