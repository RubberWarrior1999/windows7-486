# Earlier Windows 7 / Pentium OverDrive work

Earlier P24T/HOT-433A work from October 2026. The later 486, no-CPUID,
CPU-selector and driver revisions are documented at the [root](../README.md).

## Observed results

Windows 7 Ultimate SP1 x86 reached the desktop on Pentium OverDrive P24T
at 83.333 MHz with 256 MiB, FPU, S3 Trio64 and HOT-433A in 86Box.
See the original [System control-panel capture](../screenshots/overdrive-system-properties.png).

Work included the five-call TSC/HAL adapter, ACPI/helper integration, WinPE
paging, OOBE/DPMS diagnosis and the persistent Winlogon wait change from 30,000
to 600,000 ms. The later alternate-loader boot reached the desktop without a
runtime RAM repair, with TESTSIGNING observed off through the recorded CI
inspection. These claims concern that boot: the subsequent restart was deferred
by the user and is not counted as validated.

The installed state and candidate media were separate artifacts. A source
change integrated in a candidate was not automatically demonstrated through a
complete installation from that candidate ISO.

## Contents

- `sources/`: 100 preserved scripts/auxiliary sources with historical paths
  and dependencies. They are research sources, not a standalone installer.
- [Source provenance](SOURCE-PROVENANCE.json): original/published SHA-256.
- [Installed boot validation](evidence/runtime-validation.json).
- [Desktop observation](evidence/desktop-visual.json).
- [Deferred restart](evidence/restart-deferred.json).
- [Loaded Winlogon](evidence/loaded-winlogon.json).
- [Boot-time observations](evidence/boot-time-comparison.json).
- `historical-reports/`: cumulative original reports retained as history.
  Earlier pending statements were superseded by later observations; not every
  old referenced workspace artifact is included.

Public evidence replaces local paths, product-key-like strings and machine
SIDs with placeholders. Public screenshot copies redact identity fields; the remaining decoded pixels are unchanged. Windows binaries, raw disks,
ROMs and private signing keys are omitted. No new license is assigned to
inherited third-party code.
