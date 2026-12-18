# Windows 7 on a 486 and Pentium OverDrive

Research, source code, component patches, offsets, screenshots and test evidence
for **Windows 7 Ultimate SP1 x86, build 6.1.7601.17514**, on emulated 486 CPUs
and Pentium OverDrive. Author: [RubberWarrior1999](https://github.com/RubberWarrior1999).

**The installation was completed**, including OOBE, first login and the desktop,
with fixes and repairs applied during development. The installed system also
booted to the desktop on an **Intel i486DX2 without native CPUID**. The independent
reinstall still to be checked is a run from a blank disk using the final ISO
alone, without the manual interventions used during the original installation.

Documentation updated 2026-12-17. This publication is not a new installation
test or validation on physical hardware.

## Portable ISO builder: Vista / Windows 7

The **0.1.1 source** includes direct CX8 patches for `netio.sys` on Vista and
Windows 7 and for `rmcast.sys` on Vista. Both final DVDs booted WinPE on an
emulated Intel 486DX4. See the [driver offsets and test results](tools/legacy-iso-builder/NETWORK-CX8.md)
and the [builder source and instructions](tools/legacy-iso-builder/README.md).

The [Legacy ISO Builder 0.1.0 preview release](https://github.com/RubberWarrior1999/windows7-486/releases/tag/legacy-iso-builder-v0.1.0)
provides a single Windows x64 `.exe` with Python, Tkinter, pycdlib, wimlib and
the pinned boot resources included. No Python installation is required.
The updated window asks only for the original ISO. It detects the exact
supported source by size/SHA-256 and creates a unique results directory under
Downloads / Legacy ISO Builder. The 0.1.0 executable embeds four patch packages.
The 0.1.1 source adds two packages for the network drivers.
Windows 7 SP1 x86 media with the verified original WIM pair now produces
**Starter, Home Basic, Home Premium, Professional and Ultimate** images for
both CPU routes. The verified **Vista SP2 x86** multiedition original retains
Business, Home Basic, Home Premium, Ultimate, Home Basic N, Business N and
Starter in both routes. The legacy Vista Ultimate source is still accepted.
See [edition support](tools/legacy-iso-builder/EDITION-SUPPORT.md)
for accepted media, per-edition integration and validation limits.

See [executable usage and rebuilding](tools/legacy-iso-builder/EXECUTABLE.md)
and [the app sources](tools/legacy-iso-builder/README.md). Windows 11 x64 is the
checked host. The final executable passed an isolated-PATH self-test and a
complete Vista ISO build with all 739 payloads verified. A fresh Windows 7
original-ISO build and new guest-installation tests were not repeated for this
release; see [validation details](tools/legacy-iso-builder/EXECUTABLE-VALIDATION.json).

The research files below are retained. At the owner's request, `main` is
published as one consolidated commit; a complete local history backup was
saved before changing the branch. The executable is a release asset, not a
binary checked into the source tree.

## Screenshots

### Intel i486DX2 without native CPUID

![Windows 7 desktop on a DX2 without native CPUID](screenshots/dx2-sin-cpuid.png)

System Properties displayed `80486-C0 100 MHz`; the configured DX2 was running
at **66.67 MHz**. The 100 MHz display comes from the patch's synthetic timer,
not a measurement of the emulated CPU clock. See [CPUID handling](NO-CPUID.md).

### Pentium OverDrive P24T

![Windows 7 System control panel on a Pentium OverDrive](screenshots/overdrive-system-properties.png)

The privacy-redacted capture shows family 5, model 3, stepping 2, **83 MHz and 256 MB RAM**.
The window title identifies Pentium OverDrive. The earlier investigation is
indexed in [legacy-overdrive](legacy-overdrive/README.md).

### 486 with CPUID

![Windows 7 System control panel on a family-4 CPU](screenshots/am5x86-system-properties.png)

Public screenshots have opaque redactions over computer-identity fields; all other decoded pixels are unchanged. See [redaction provenance](screenshots/README.md). Processor labels, clock readings
and emulator titles must be interpreted with the recorded configuration.

## Results

| Stage | Observed result |
| --- | --- |
| Earlier P24T / HOT-433A investigation | Desktop reached; persistent Winlogon timeout and TSC/HAL work documented |
| r3 on a blank target | First installation stage completed; installed boot then stopped with 0x6B |
| r4 / RC4 | Boot, CI and CAS64 fixes; NSI/NDIS corrected; filesystem, SYSTEM and account repaired; installation completed to the desktop |
| DX2 without native CPUID | The installed system booted to login and desktop; the emulator's native CPUID gate was independently read as zero |
| r5 CPU selector | Separate 486/native profiles; special handling for Intel family 5/model 3 P24T |
| r6 RC2 | 342 direct CAS64 sites in 28 drivers; 42 sites retain the resident fallback; WinPE and Setup language screen observed |
| CAS64 microbenchmark | 3.61–3.65x for a full direct detour versus #UD on DX4/86Box; not overall Windows performance |
| ISO reproduction | Recorded byte-identical mastering runs using frozen, hash-checked inputs |

CPU settings changed during development, including DX4, Am5x86 and later DX2.
The project does not attribute every installation stage to one CPU model.
HOT-433A-specific ACPI injection is part of the tested setup.

## Documentation

- [ACPI integration handoff for Bob: PIT clock, direct CX8 patches and proposed PR scope](TECHNICAL-HANDOFF-FOR-BOB.md).
- [Without native CPUID: implementation, evidence, offsets and an English explanation](NO-CPUID.md).
- [Informe técnico completo en español](DOCUMENTACION-ES.md).
- [Current state and validation scope / Estado actual](CURRENT-STATE.md).
- [r5 CPU selector and Pentium OverDrive](R5-CPU-AUTO.md).
- [r6 direct driver patches](R6-DIRECT-DRIVERS.md).
- [CX8: direct binary patches versus the #UD fallback](CX8-ATOMICITY.md).
- [CAS64 benchmark](BENCHMARK-CAS64.md).
- [Reconstruction and required inputs](REPRODUCCION.md).
- [Evidence index](EVIDENCIAS.md), [status](STATUS.json), [forum text](PARA-FOROS.md).
- [Earlier OverDrive research and sources](legacy-overdrive/README.md).
- [Provenance and distribution](PROCEDENCIA.md).

## Patches, offsets and sources

- [Offsets](tables/OFFSETS.csv), [changed byte ranges](tables/PATCH-BYTES.csv),
  [generated-code labels](tables/LABELS.csv), [PE sections](tables/SECTIONS.csv).
- [Original/output identities](tables/COMPONENTS.json),
  [WIM integration](tables/INTEGRATION.json), [revisions](tables/REVISIONS.json).
- Preserved generators and test scripts are in `sources/windows7-486/`.
- Four `.w7p` packages cover historical r3, RC4, r5 native components and r6
  drivers. [restore_components.py](restore_components.py) requires exact
  original inputs and validates hashes before reconstruction.

The latest recorded ISO revision was **r6 RC2**:

```text
Windows7-SP1-x86-486-Pentium-ACPI-r6-rc2-direct-drivers.iso
4,704,704,512 bytes
SHA-256 7ca23e0327296a484fd4bec009078b91b838ad44c36fcd5fe49819aaae1eb7a2
```

Windows binaries, installation media, WIMs, disk/RAM images, ROMs and private
signing keys are not included. Rebuilding components and mastering the ISO
require different inputs. The full ISO recipe depends on the additional
artifacts listed in [REPRODUCCION.md](REPRODUCCION.md); downloading this
repository alone does not supply them.

## Verify the published files

From the repository root, using Python 3:

```console
python verify_package.py
```

Checks sizes, SHA-256, payload inventory and local links in the root Markdown
files. Git metadata and Python bytecode caches are excluded. This does not
execute Windows, rerun accepted experiments or certify a new installation.

## Estado en español

La instalación **sí se completó**, después de corregir los fallos encontrados,
reparar el sistema y recuperar la cuenta. Se llegó a OOBE, inicio de sesión y
escritorio; posteriormente arrancó con DX2 sin CPUID. Se conservan pruebas,
resultados negativos, scripts y offsets. Queda pendiente repetir la instalación
desde cero con la ISO final sin las intervenciones manuales del desarrollo,
además de hardware físico y estabilidad prolongada.

[CURRENT-STATE.md](CURRENT-STATE.md) aclara los checkpoints y medios históricos
que se borraron o archivaron posteriormente. Las revisiones de arranque, las
medidas aisladas y el sistema instalado tienen evidencias y alcances propios.

No new blanket license is assigned to Windows or inherited third-party code.
See [PROCEDENCIA.md](PROCEDENCIA.md) for authorship and distribution scope.
