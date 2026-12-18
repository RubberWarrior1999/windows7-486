# Windows 7 on 486: ACPI integration handoff

Prepared for Bob Pony, 2026-12-17. This is a proposed PR scope, not an integration already tested.

Our reference repository: https://github.com/RubberWarrior1999/windows7-486

This note describes our published revision `45ab9ca9eba234c5ff84ea284dbb2e96bb5c43b8`. Your implementation was reviewed statically at `a995fc79c62d6ec366b12b64788667882dce8540`; later revisions may differ.

The intended change is optional winload-based ACPI injection while preserving our elapsed-time clock, direct CX8 optimizations, no-CPUID support and CPU profile selection. GRUB should remain available as the comparison path until the replacement is validated.

## 1. Existing ACPI boot path

Our chain is BIOS -> GRUB with ACPI injection -> GRUB4DOS -> Windows BOOTMGR. An optical El Torito HDD-emulation image, `ACPIBOOT.IMG`, supplies the bootstrap. Windows still uses an ACPI HAL and `acpi.sys`; this is synthetic ACPI for firmware without ACPI.

The retained tables target the Shuttle HOT-433A, not arbitrary 486 boards. Publication checks cover EBDA, conventional memory and reserved regions. The installed system currently also needs this bootstrap on subsequent boots. Adding the helper image as a real IDE hard disk previously changed disk ordering and broke BCD specialization; keeping it optical resolved that case.

An integrated loader fallback could remove that external boot dependency. Please retain native firmware tables when valid, ensure injected tables survive the loader-to-kernel handoff, validate checksums and physical pointers, and make device/resource descriptions match the target. Fixed ISA IDE resources must not conflict with a PCI IDE controller.

The fallback must be present in the loader used from the installed HDD, not only the WinPE loader. Any changed HAL/ACPI components must remain consistent across boot/install/recovery images and applicable servicing/DriverStore copies, so Setup cannot restore an incompatible copy.

Our boot selector currently lives in GRUB4DOS. Replacing GRUB also requires preserving its selection and install-image routing; injecting tables alone does not replace that functionality.

References: [ACPI history](https://github.com/RubberWarrior1999/windows7-486/blob/45ab9ca9eba234c5ff84ea284dbb2e96bb5c43b8/DOCUMENTACION-ES.md#7-acpi-discos-setup-y-catálogo-rc3), [CPU routing](https://github.com/RubberWarrior1999/windows7-486/blob/45ab9ca9eba234c5ff84ea284dbb2e96bb5c43b8/R5-CPU-AUTO.md).

## 2. Preserve the elapsed-time clock

Our 486 clock measures elapsed PIT ticks. It does not advance by a fixed amount per read or exception.

| Interface | Reference behavior |
| --- | --- |
| Hardware timebase | PIT at 1,193,182 Hz |
| Paired sampling | PIT2 reload 65,521; PIT0 BIOS reload 65,536 or HAL reload 11,949 |
| HAL QPC | Extended counter, frequency 1,193,182 Hz |
| Synthetic ACPI PM reads | PIT-derived 3,579,545 Hz, masked to 24 bits |
| RDTSC replacements / boot counter scale | PIT-derived synthetic 100,000,000 units/s |
| HAL IRQ0 interval | 100,144 units of 100 ns, approximately 10.0144 ms |

The backend includes period verification over eight edges, phase handling, bounded boundary retries and BIOS-to-HAL transition handling. Preserve the complete corrected backend, not just its scaling constants. Its sampling contract is less than 80 seconds between admitted HAL samples or 200 seconds in the BIOS profile; arbitrary long gaps cannot be reconstructed unambiguously. PIT2 is reserved and HAL beep is disabled in this profile. Suspend/hibernate remain unvalidated.

HAL, winload and BOOTMGR contain coordinated clock adaptations. Kernel/NTDLL timing replacements use the corresponding performance-counter path. The no-TSC HAL also avoids the original TSC reset/restore MSR writes that previously caused a 0x78 failure. Keep these adaptations consistent during the loader change.

The 486 profile sets PRCB MHz to 100. That is synthetic and explains the displayed 100 MHz on a DX2 configured at 66.67 MHz; it is not a CPU frequency measurement.

In the reviewed revision, your synthetic HAL PM counter advances by `0x40` per read and your fallback RDTSC counter by `0x100` per trap. Please keep our elapsed-time behavior when adapting the injection mechanism. Real hardware PM reads must remain native where available; avoid treating every port-zero access as an ACPI timer. Reviewed sources: [HAL PM counter](https://github.com/TheBobPony/Win7on486/blob/a995fc79c62d6ec366b12b64788667882dce8540/nonacpi_patcher.py#L469-L534), [instruction emulator](https://github.com/TheBobPony/Win7on486/blob/a995fc79c62d6ec366b12b64788667882dce8540/x86_emu_486.py).

Sources: [clock_port.py](https://github.com/RubberWarrior1999/windows7-486/blob/45ab9ca9eba234c5ff84ea284dbb2e96bb5c43b8/sources/windows7-486/clock_port.py), with `timer_dual.py`, `timer_reload.py` and `timer_boundary.py` in the same directory.

## 3. Native CPUs and Pentium OverDrive

Before CPUID, test EFLAGS.ID. No CPUID, no leaf 1, or effective family <=4 selects the 486 profile. Family >=5 selects the native-instruction profile. The 386 rejection and FPU requirement remain in force.

GenuineIntel family 5/model 3 receives separate P24T treatment for every stepping. Do not identify it by a single stepping or fixed MHz value. CPUID identifies the CPU, not the motherboard's ACPI capabilities.

The native profile preserves original kernel, NTDLL and CI components and does not install the 486 #UD handler or synthetic 100 MHz clock. On the injected HOT-433A platform, P24T still needs an adapted HAL: five PM-timer reads use its native TSC, calibrated against PIT2, to synthesize a 24-bit 3,579,545 Hz PM counter. Other CPU models delegate those reads to the original port-read routine. QPC and the other native timing paths remain native.

Preserve the bounded calibration, speaker-port restoration and explicit failure if PIT does not advance. Changing CPU after installation does not automatically replace installed profile files.

Source: [native_pm_hal.py](https://github.com/RubberWarrior1999/windows7-486/blob/45ab9ca9eba234c5ff84ea284dbb2e96bb5c43b8/sources/windows7-486/native_pm_hal.py). No-CPUID details: [NO-CPUID.md](https://github.com/RubberWarrior1999/windows7-486/blob/45ab9ca9eba234c5ff84ea284dbb2e96bb5c43b8/NO-CPUID.md).

## 4. Preserve direct CX8 and resident fallback

Our implementation is mixed: 66 direct CAS64 sites in the Windows 7 kernel, plus 342 direct sites in 28 drivers in r6 RC2. These detours avoid taking #UD on each optimized operation. The resident handler remains necessary for other admitted sites, including user-mode operations. Keep the user-mode four-byte-alignment correction and its probing, locking and cleanup safeguards.

The driver dispatcher caches CPU selection per loaded image. Native execution requires an admitted effective family >=5 and CPUID.CX8, with EFLAGS.ID checked first. Its software path requires CPL0, UP, non-PAE, ordinary kernel RAM, four-byte alignment, all eight bytes in one page and admitted present/writable/supervisor mappings without prohibited cache or large-page attributes. It preserves registers, IF and flags other than result ZF, including failed-comparison register results and destination write-back. Both dword writes occur with interrupts disabled.

This is not a general SMP/MMIO or bus-atomic primitive against DMA/NMI/SMI. Keep rejection and fallback behavior; failed admission does not authorize relaxing the contract. Code and writable state remain separate nonpageable sections.

Of 384 driver candidates, 42 retain the previous #UD route. In particular, do not reinstate direct dispatchers in MSRPC/storvsc: `MmPageEntireDriver` could page out their private state despite section attributes. That produced the r6 RC1 0xD1 after CLI; RC2 removed those hooks. Exact-byte, symbol identity, control-flow and relocation checks must also remain.

The measured full-detour improvement was 3.61-3.65x versus our own #UD route in an isolated DX4/86Box benchmark. It is not an overall Windows speedup or a comparison against your implementation.

References: [CX8 design](https://github.com/RubberWarrior1999/windows7-486/blob/45ab9ca9eba234c5ff84ea284dbb2e96bb5c43b8/CX8-ATOMICITY.md), [driver contracts and failure history](https://github.com/RubberWarrior1999/windows7-486/blob/45ab9ca9eba234c5ff84ea284dbb2e96bb5c43b8/R6-DIRECT-DRIVERS.md), [benchmark](https://github.com/RubberWarrior1999/windows7-486/blob/45ab9ca9eba234c5ff84ea284dbb2e96bb5c43b8/BENCHMARK-CAS64.md). Offsets and component hashes are in the linked `tables/` inventories; they are specific to those exact binaries.

## 5. Proposed PR boundaries and acceptance

Keep the first draft focused on optional loader injection and its required ACPI integration. In your reviewed [acpi.sys patch](https://github.com/TheBobPony/Win7on486/blob/a995fc79c62d6ec366b12b64788667882dce8540/nonacpi_patcher.py#L541-L577), the enable-mode branch change is unconditional even though table injection is conditional. For this integration, scope that behavior to the identified synthetic-table profile so existing native ACPI initialization is preserved.

Compare against GRUB on DX2 without CPUID, DX4 and P24T; add native-ACPI/native-CPU controls. Check timer monotonicity, elapsed-time scaling, 24-bit PM wrap, PIT transitions, native routing and unchanged CX8 safeguards. Complete a fresh installation, including every reboot and OOBE/login, then boot the installed HDD with the ISO removed. Retain logs and failed cases.

Our historical installation reached the desktop after development repairs and subsequently booted on a no-CPUID DX2. The final r6 RC2 ISO reached Setup in the recorded test; a full clean installation from that final ISO remains pending. These are separate claims, and the new ACPI path needs its own end-to-end evidence.
