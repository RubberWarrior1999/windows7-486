> Historical cumulative report. Earlier pending statements describe earlier stages; see ../README.md and the repository root for the final scope.

# Windows 7 OverDrive sin Test Mode / without Test Mode

## Actualización de implementación / Implementation update

La ruta A ya está implementada en copias separadas. WinPE arrancó con la HAL modificada y TESTSIGNING apagado en BCD; se explicó la consulta CI no disponible sin fingir un resultado positivo. También está en marcha la prueba del Windows instalado desde un auxiliar alternativo, con odload/HAL observados en RAM. Ver NO-TESTMODE-IMPLEMENTATION-20261021.md. Las afirmaciones inferiores «no se ha generado» y «ninguna ruta validada» corresponden a la investigación anterior; no describen el estado actual. Installed login/reboot and a clean installation remain unvalidated.

## Español — resultado y estado actual, 21 de octubre de 2026

La prueba directa ya tiene resultado negativo: con TESTSIGNING apagado y recuperación automática temporalmente apagada, Windows Boot Manager mostró `0xc0000428` para `\Windows\system32\halacpi-tsc.dll`: no pudo verificar su firma. La prueba anterior cargó WinRE del disco, identificado por su GUID WIM en RAM; no constituye un arranque normal. No se trazó la instrucción concreta donde WinRE quedó detenido. La ausencia de nuestra HAL parcheada en esa muestra es compatible con que recuperación siga usando su HAL original.

A las 20:00:59 EDT del 21 de octubre se terminó de restaurar TESTSIGNING y recoveryenabled. El BCD completo volvió al SHA256 `4516cbae3f5bb45356a7020c64e2368e4047ac2ca972f7a0c818e5a5b27bddba`, idéntico al anterior a las pruebas. La VM quedó apagada mientras se investiga. No se alteraron ejecutables del disco instalado ni la ISO candidata.

### Ruta A: cargador alternativo BIOS x86

[PatchPae2, fuente original de wj32](https://github.com/wj32/PatchPae2) documenta un cargador alternativo y una entrada BCD aparte. Su código permite identificar una comprobación de firma del cargador. La auditoría local encontró una coincidencia única en nuestra copia x86 6.1.7601.17514; no se ha generado ni desplegado un ejecutable parcheado.

| Dato comprobado localmente | Resultado |
| --- | --- |
| Winload SHA256 | `1a516bc932b16ae132cc8a59791abd28b3b343f94b522e2491409dc689c4c8d4` |
| Validación identificada por símbolos públicos | `ImgpValidateImageHash`, RVA `0x29485` |
| Llamador relevante | `ImgpLoadPEImage`, RVA `0x28911` |
| Rama de interés | offset de archivo `0x28327`, RVA `0x28f27` |
| Destino de éxito | RVA `0x28f57` |

La modificación de referencia no se limita a la HAL: ignora fallos de esa llamada de validación. Una excepción limitada al nombre y al hash exacto de nuestra HAL necesita diseño adicional. No equivale a una firma de Microsoft ni restaura su política normal de confianza. El kernel/PAE del proyecto de referencia NO forma parte de lo que necesitamos: el OverDrive tiene 256 MiB.

Hay un punto que debe resolverse experimentalmente: [Microsoft indica que Windows 7 ignora nointegritychecks](https://learn.microsoft.com/en-us/windows-hardware/drivers/devtest/bcdedit--set), mientras que el método de referencia lo usa para el cargador alternativo. No se considera demostrado que nuestra cadena BOOTMGR → winload modificado lo acepte. Tampoco se considera EfiGuard una solución directamente utilizable: esta máquina arranca mediante BIOS, no UEFI.

La siguiente implementación sería una prueba pequeña de WinPE con copia privada de su cargador, BCD y HAL, manteniendo los originales. Una VM separada usaría el mismo OverDrive/placa/256 MiB, un auxiliar nuevo y ningún disco del Windows instalado. Primero comprobaría si BOOTMGR acepta el cargador alternativo; después, que se carga la HAL TSC sin TESTSIGNING. Si cambia el archivo rechazado a winload, se registra ese nuevo límite en lugar de ampliar indiscriminadamente la excepción. La candidata definitiva sigue intacta.

### Ruta B: HAL original y temporizador implementado en 86Box

La FADT que usamos tiene PM_TMR_BLK = 0 y PM_TMR_LEN = 0; PM1a_CNT_BLK = `0xe00`. Es insuficiente anunciar una nueva tabla: el contador necesita un dispositivo que responda a lecturas de E/S. El [API de temporizadores de 86Box](https://86box.readthedocs.io/en/v5.0/dev/api/timer.html) describe cómo integrar temporización en el emulador; la adaptación a nuestra rama 6.0 aún debe comprobarse.

El prototipo debe reservar un puerto sin colisiones, exponer el contador ACPI de 3.579.545 Hz/24 bits, actualizar FADT y checksum, y comprobar control PM/SCI. Solo entonces se ensayaría la HAL original firmada, sin el parche TSC. No se ha implementado ese dispositivo. Sería emulación asistida: no demuestra que una HOT-433A física tenga ese hardware, y no sustituye la solución para bare metal.

### Validación y conservación

Para cualquiera de las rutas faltan pruebas reales: carga del componente esperado, ausencia de 0xc0000428, avance del reloj, primer login/escritorio y dos reinicios sin reparaciones. La aceptación final sigue siendo disco vacío → Setup → OOBE → escritorio, incluyendo el primer GRUB y las fuentes de WinPE, sistema instalado y recuperación. No se puede dar por necesaria o innecesaria la corrección heap/IFEO sin su prueba A/B.

Evidencias: `work/testsigning-off-20261021/runtime-validation.json`, `restored-state.json`, ambos `restore.json`, y `work/no-testmode-research/loader-signature-audit.json`. Los scripts de auditoría solo leen el cargador. Se corrigieron caracteres de codificación dañados en el documento español; se conservaron copias y se verificó que todo su contenido ASCII, incluidos números y offsets, permaneciera idéntico.

## English — findings and implementation outline

The normal TESTSIGNING-off trial conclusively rejected `halacpi-tsc.dll` with `0xc0000428`. The earlier stalled attempt had loaded installed WinRE. Its exact stalled instruction was not traced. Both TESTSIGNING and automatic recovery were restored at 20:00:59 EDT, October 21; the original BCD was verified byte-for-byte. The VM is stopped. No installed executable or candidate ISO was changed by these trials.

The [original PatchPae2 source](https://github.com/wj32/PatchPae2) provides a BIOS x86 loader approach. Static analysis found its relevant location uniquely in our exact Winload build; the table above records locally verified addresses and hash. The reference bypass is broader than this HAL. A filename/hash-scoped exception remains additional work. No modified loader has been generated or deployed, and none of the reference project's PAE/kernel changes are required.

The first implementation experiment should use a separate WinPE VM with the same OverDrive hardware, a new helper and no installed-system disk attached. It must first prove that BOOTMGR accepts the alternate loader, then that the TSC HAL loads with TESTSIGNING off. [Microsoft's documented Windows 7 caveat for nointegritychecks](https://learn.microsoft.com/en-us/windows-hardware/drivers/devtest/bcdedit--set) must be tested against this exact boot chain rather than assumed away. This approach changes integrity validation; it does not provide a Microsoft signature.

The second route would implement an actual ACPI PM timer backend in 86Box, update FADT and test the original signed HAL. Our current FADT has no PM timer block or length and uses PM control port 0xe00. The [86Box timer API](https://86box.readthedocs.io/en/v5.0/dev/api/timer.html) supplies an architectural reference; compatibility with the private 6.0 branch, port allocation, counter rollover, PM/SCI behavior and boot success remain unimplemented. Such emulator assistance cannot prove support on physical HOT-433A hardware.

Neither route has passed runtime validation. Future acceptance requires the correct HAL, timer progress, login/desktop, repeated successful reboots and a repair-free installation from an empty disk. The existing ISO remains a candidate; the original successful desktop/reboot with TESTSIGNING stays a separate historical milestone.
