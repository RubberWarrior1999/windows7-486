> Aclaración del 17-12-2026: la instalación se completó con ajustes y reparaciones. La repetición desde disco vacío con la última ISO sin intervenciones manuales sigue pendiente. El soporte sin CPUID se explica en NO-CPUID.md.

# Windows 7 SP1 x86 en un 486: escritorio y arranque sin CPUID

He estado trabajando en un parche experimental de Windows 7 Ultimate SP1 x86
6.1.7601.17514 para 486 con FPU, tomando como antecedente el parche de Vista.
El desarrollo y las pruebas se hicieron en 86Box; todavía no hay validación
en hardware físico.

La r3 completó la primera etapa de instalación, pero falló en el primer arranque
con 0x6B al validar NTDLL modificada. La r4 resolvió esa política del kernel.
Después se diagnosticó un bloqueo NSI/NDIS causado por nuestra emulación de
CMPXCHG8B: exigía 8 bytes de alineación en usuario y una ruta SLIST de NTDLL
usaba un operando alineado a 4 con AC=0. RC4 corrige esa política central,
sin parches individuales en los controladores de red.

La instalación avanzó, aunque sufrió corrupción NTFS y necesitó restaurar
SYSTEM y recuperar la creación de la cuenta. La causa inicial de esa corrupción
sigue pendiente. Tras esas reparaciones llegó al escritorio con Am5x86.

Después cambiamos a **Intel i486DX2 a 66,67 MHz sin CPUID nativo** y también
llegó al escritorio con el mismo parche. Verificamos el indicador CPUID del
emulador a cero y los bytes de sus manejadores. System Properties muestra
**80486-C0 100 MHz**: los 100 MHz proceden del reloj sintético del parche,
no de la frecuencia configurada en 86Box.

La ISO consolidada RC4 se construyó dos veces con idéntico SHA-256:

```text
Windows7-SP1-x86-486-ACPI-r4-rc4-reproducible.iso
2,472,192,000 bytes
3f0ac8bdef18eff0dc6760a1a1d217f11909a0011027b11c31b5624c43fce46d
```

**Lo pendiente:** instalación completa desde disco vacío con esta ISO y DX2,
prueba independiente del checkpoint, reinicios sin reparaciones y explicación
del origen de la corrupción. El escritorio recuperado no se presenta como
una instalación limpia validada.

El paquete adjunto reúne el historial r1–r4, diagnóstico de los BSOD,
offsets/bytes por revisión, hashes de componentes, scripts y receta de ISO,
evidencias y capturas. Incluye deltas verificables a partir de originales
exactos; no incluye Windows, ISO, WIM, ROM ni discos de VM.

Para acompañar la publicación: captura `screenshots/dx2-sin-cpuid.png`,
este resumen y el ZIP documental. El README enlaza el informe técnico completo.

Después se añadió r5 para elegir el perfil de instalación según CPUID real.
El OverDrive P24T tiene una regla por Intel/familia 5/modelo 3 para cualquier
stepping; la ruta de familia >=5 conserva instrucciones nativas y distingue
los ajustes de plataforma. Sus candidatas, fallos y validación funcional están
documentados aparte; no se presenta como otra instalación limpia ya completada.

La r6 RC2 posterior añade 342 redirecciones directas de CMPXCHG8B en 28 drivers,
con selección de CPU y respaldo #UD. Conserva el perfil nativo de r5 para
Pentium y superiores y el tratamiento P24T. Pasaron 1.036 casos del código
generado; los resultados de arranque están separados de las pruebas aisladas.
El microbenchmark de CAS64 en DX4/86Box midió un desvío directo completo
3.61–3.65× frente a #UD, a cambio de nuevas secciones residentes. Los resultados,
muestras y límites están separados del rendimiento global de Windows.

## Short English version

Experimental Windows 7 SP1 x86 compatibility work reached a recovered 486
desktop and subsequently booted the same installation on an emulated Intel
i486DX2 at 66.67 MHz without native CPUID. Existing software instruction
fallbacks handled the boot. RC4 also fixes a captured user-mode CMPXCHG8B
alignment rejection that was blocking NSI/NDIS during Setup.

The final ISO was built twice with identical hashes. A complete clean install
of that ISO has not yet been validated. The working installation needed NTFS,
SYSTEM and account recovery; the original corruption trigger remains unknown.
Documentation, offset tables, sources, evidence and component deltas are
provided separately from Windows installation media.
