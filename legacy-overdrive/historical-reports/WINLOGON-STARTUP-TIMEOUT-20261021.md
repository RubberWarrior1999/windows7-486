> Historical cumulative report. Earlier pending statements describe earlier stages; see ../README.md and the repository root for the final scope.

# Winlogon / LogonUI startup deadline — 2026-10-21

**13:05 EDT update / actualización:** “Preparing your desktop...” visually confirmed. Userinit, DWM and Explorer present at 13:04:30; successful interactive login events and completed Profiles notification were recorded. No further guest changes were applied. Desktop/taskbar still pending. / Se confirmó «Preparing your desktop...», con userinit, DWM y Explorer presentes; login interactivo correcto y notificación Profiles completada. Sin otros cambios del invitado. Escritorio/barra de tareas todavía pendientes.

## Español

OOBE terminó correctamente antes de este problema: UnattendGC registró IMAGE_STATE_COMPLETE y OOBELdr/WinDeploy terminaron con 0x0. Después se repetía una pantalla negra con destellos de «Please wait», con monitor activo a 61 Hz. No era el episodio anterior de ahorro DPMS.

Se observaron sucesivos LogonUI.exe, sin Explorer ni userinit. La vigilancia de objetos EPROCESS capturó salidas normales 0x0, no una excepción: por ejemplo PID 1788 y después PID 2012. Sus intervalos CreateTime→ExitTime fueron aproximadamente 36,6 y 37,3 segundos del reloj del invitado; no se midieron íntegramente los extremos de tiempo real de esos dos procesos. No interpretar el tiempo de la primera observación como su instante de creación. Los eventos de aplicación leídos no mostraron una caída de LogonUI, y no se encontró un error de autenticación interactiva en los registros de inicio de sesión examinados. Esto no prueba la ausencia universal de otros errores.

Las pilas guardadas se resolvieron con PDB exactos de Microsoft. Winlogon esperaba en WluiRequestCredentials → WluiiWaitForServer. Una instantánea de LogonUI capturó preparación de la barra de idioma (CLogonLanguageBar::Init / CLogonFrame::_InitializeLanguageBar) y proveedores de credenciales; otras instantáneas capturaron una instancia recién creada. Son lecturas de pilas guardadas, no un desenrollado vivo garantizado. Se verificaron también objetos de ventanas con los tipos exactos de win32k: «Windows Logon» se creaba pero estaba oculto en la lectura capturada. No se introdujeron credenciales mediante herramientas.

El código original de winlogon.exe contiene una espera fija de 30.000 ms para ServerReadyEvent. En RVA 0x4e8c aparece `68 30 75 00 00` (push 30000), seguido de WaitForSingleObject; el retorno no satisfactorio lleva a WluiiShutdownImpl (RVA 0x2e84). Los símbolos exactos y las instrucciones apoyan la hipótesis de que la preparación de LogonUI en este procesador excede el plazo y se cancela/reintenta. No es una prueba de un nuevo defecto de heap o ntdll.

Se investigó también el teclado: no se observaron estados no nulos para Escape o Enter en la lectura efectuada. La pista de un reloj acelerado no quedó demostrada: una comparación separada dio 63,08 segundos de InterruptTime del invitado por 93,66 segundos del anfitrión, coherente con ejecución emulada más lenta. Los cambios de reloj civil y las observaciones parciales de creación de procesos no deben confundirse con una medición de velocidad del temporizador.

### Prueba controlada en memoria

- Aplicada a las 16:42:17 UTC / 12:42:17 EDT sobre PID anfitrión 8624, exclusivamente dentro de su RAM de invitado. Winlogon del invitado: PID 784, base virtual 0x550000.
- Fuente original SHA256: `be40e84a824cb201f9c54db4f860f3937630fda3423940d44fcf4ac5dff44271`.
- Se verificaron ejecutable anfitrión exacto, firma FACS de RAM, identidad EPROCESS, cabecera PE, timestamp/tamaño y el fragmento completo reubicado de RVA 0x4e68–0x4ede antes de escribir.
- Se cambió únicamente el inmediato de RVA 0x4e8d: `30 75 00 00` → `c0 27 09 00`, es decir 30.000 → 600.000 ms. Se verificó la lectura posterior. Dirección física del invitado en esta ejecución: 0x90c6e8d; no reutilizarla en otra ejecución.
- La VM se pausó brevemente para escribir cuatro bytes y se reanudó. Después el usuario volvió a pausarla al capturar el fondo azul; se inspeccionó y se reanudó. Ese intervalo en pausa no valida la permanencia del proceso ni cuenta como tiempo de instalación activo.
- A las 12:46 EDT, una nueva captura mostró «Welcome» y seguía vivo LogonUI PID 1596. La intervención está asociada al cese del ciclo y al avance de inicio de sesión; no se efectuó una prueba inversa A/B ni una instalación limpia con este cambio integrado.

Los diez minutos son un **máximo**, no una demora añadida: la espera termina cuando LogonUI señala que está listo. Reducirlo a uno o dos minutos no acelera una instancia que ya alcanzó Welcome. Dos minutos es un candidato para pruebas futuras; no se ha validado que 60 o 120 segundos basten en arranques fríos. El umbral final debe medirse en varias pruebas, no elegirse por el tiempo de Welcome.

No se modificaron contraseñas, cuentas, resultados de autenticación, opciones de seguridad, heap, ntdll, archivos del disco, ISO ni Winlogon del anfitrión. El cambio es volátil y puede perderse al reiniciar o al recargarse la página de código. Script con guardas y reversión: test_winlogon_timeout.py; usar --check primero y --apply/--restore únicamente con la CPU del emulador pausada. El registro winlogon-timeout-runtime.json conserva bytes y verificación de lectura.

Pendiente: llegar al escritorio, medir el margen necesario, integrar una corrección verificada en las fuentes pertinentes de la ISO y validar desde disco vacío. La ISO y los ZIP de conservación anteriores todavía reconstruyen la variante previa a este cambio. No afirmar instalación limpia sin reparaciones: esta ejecución recibió una modificación de memoria posterior a OOBE y ya había requerido un reinicio manual ante el primer fallo de GRUB.

## English

OOBE had already completed successfully: UnattendGC recorded IMAGE_STATE_COMPLETE and OOBELdr/WinDeploy exited 0x0. Afterwards, a black screen alternated with brief “Please wait” flashes while the monitor remained active at 61 Hz. This was separate from the earlier DPMS monitor-sleep incident.

Successive LogonUI.exe instances appeared without Explorer or userinit. EPROCESS observation captured normal exit status 0x0, not an exception, including PIDs 1788 and 2012. Their CreateTime→ExitTime intervals were approximately 36.6 and 37.3 guest-clock seconds; complete wall-clock endpoints were not measured. First observation is not creation time. Examined Application records did not show a LogonUI crash; examined login records did not establish an interactive authentication failure. This is not proof that every possible error is absent.

Matching Microsoft PDBs resolved saved stacks: Winlogon waited in WluiRequestCredentials → WluiiWaitForServer. One LogonUI sample showed language-bar initialization (CLogonLanguageBar::Init / CLogonFrame::_InitializeLanguageBar) and credential-provider work; others caught a newly created instance. These are saved-stack observations, not guaranteed live unwinds. Exact win32k layouts also showed a created but hidden “Windows Logon” window. Tools did not enter credentials.

Stock winlogon.exe has a hardcoded 30,000 ms ServerReadyEvent wait. RVA 0x4e8c contains `68 30 75 00 00` (push 30000), followed by WaitForSingleObject; an unsuccessful result leads to WluiiShutdownImpl (RVA 0x2e84). This supports a startup-deadline hypothesis on the slow CPU, rather than establishing a new heap/ntdll defect.

Escape/Enter were not observed with nonzero keyboard state in the captured sample. An accelerated-clock hypothesis was not established: a separate comparison showed 63.08 guest InterruptTime seconds over 93.66 host seconds, consistent with slower emulation. Civil-clock changes and partial process observations must not be mistaken for timer-rate measurements.

### Runtime experiment

At 16:42:17 UTC / 12:42:17 EDT, only four bytes were changed inside guest RAM hosted by 86Box PID 8624. Guest Winlogon PID 784, virtual base 0x550000. Exact source SHA256: `be40e84a824cb201f9c54db4f860f3937630fda3423940d44fcf4ac5dff44271`. Guards checked host executable, guest RAM FACS, EPROCESS identity, PE header, timestamp/size and the complete relocated RVA 0x4e68–0x4ede fragment. The immediate at RVA 0x4e8d changed from `30 75 00 00` to `c0 27 09 00` (30,000 → 600,000 ms), with verified readback. Guest physical 0x90c6e8d belongs only to this execution.

The emulator was briefly paused for the write and resumed. The user later paused while the blue background was visible; it was inspected and resumed. Paused time is excluded from process-persistence and installation timing claims. At 12:46 EDT, a fresh screenshot showed “Welcome,” with LogonUI PID 1596 still active. The intervention is associated with the loop ending and login advancing. No reverse A/B experiment or clean installation with an integrated media patch has been performed.

Ten minutes is a **maximum**, not an added delay: readiness immediately ends the wait. Lowering it to one or two minutes does not speed up a session already showing Welcome. Two minutes is a future test candidate, not a validated cold-start threshold. Measure several starts before selecting the final limit.

No passwords, accounts, authentication results, security options, heap, ntdll, disk files, ISO or host Winlogon were changed. The patch is volatile and can disappear after reboot or code-page reload. test_winlogon_timeout.py provides guarded --check and --apply/--restore modes; writes require a paused emulator CPU. winlogon-timeout-runtime.json records original bytes and readback verification.

Pending: first desktop, measuring the necessary margin, integrating a verified change into relevant media sources and a fresh empty-disk installation. Earlier ISO/ZIP artifacts reproduce the pre-change variant. This run is not a repair-free clean-install validation: it received this post-OOBE memory change and previously needed a manual reset after the first GRUB failure.

## Evidence / Evidencias

- work/oobe-diagnosis/winlogon-timeout-runtime.json; test_winlogon_timeout.py.
- work/oobe-diagnosis/logonui-exit-watch-before-timeout.json; logonui-exit-watch.json (later sample may include user pause).
- work/oobe-diagnosis/resolved-login-stacks.json; login-symbol-resolution.log.
- runtime-20261021-logonui-diagnosis.json; runtime-20261021-logonui-ui-base.json.
- runtime-20261021-timeout-paused-frame.json; runtime-20261021-welcome-after-timeout.json.
- work/login-20261021-162153 and work/login-20261021-162553 contain private event-log copies. Do not distribute unredacted Security logs as part of a public reconstruction package.
- Exact symbol source: https://msdl.microsoft.com/download/symbols/winlogon.pdb/2F2713CBCF40400789D0B3EB4919D75E2/winlogon.pdb
