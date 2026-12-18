> Historical cumulative report. Earlier pending statements describe earlier stages; see ../README.md and the repository root for the final scope.

# Windows 7 on Pentium OverDrive: preservation record

## Trial closeout: desktop confirmed; restart deferred

The complete desktop was observed by 21:21:00 EDT, about 28 min 03 s after VM launch. A full native screenshot was preserved and live CI state was rechecked after desktop arrival. No RAM repair or installed-winload overwrite was used. Alternate loader/BCD are persistent files on the separate helper, with the original entry preserved. The user explicitly deferred the follow-up restart; reboot-1 is marked not started with a null started_utc. That restart is not counted as validated persistence.

A separate Windows 7 OverDrive - Sin Test Mode shortcut is in Downloads. Its launcher refuses a second 86Box process; original and alternate configurations share the same installed NTFS disk. The original shortcut was preserved. The main installation candidate ISO remains unchanged and TESTSIGNING-on. Full media integration and repair-free clean-install validation remain pending. The current 83 MHz CPU/HAL was not changed and no 486 trial was started.

See BOOT-TIME-COMPARISON-20261021.md, HAL-CLOCK-PORTABILITY-20261021.md and work/no-testmode-installed/runtime-validation.json. Native screenshot: work/no-testmode-installed/desktop-no-testmode.png. No worldwide record is claimed.

## Resultado actual de la prueba instalada / Current installed-trial result

The complete desktop was observed with Test Mode off in this trial; see runtime-validation.json. Loader/HAL/Winlogon are persistent and no RAM repair was used. A subsequent reboot and clean installation remain unvalidated.

## Current state — alternate loader implemented, runtime validation in progress

Isolated WinPE loaded the TSC HAL with TESTSIGNING off in BCD, created its pagefile and advanced the clock. Its native CI query is unavailable because its verified CI callbacks are null; the full probe is not claimed to pass. A separate helper now boots the installed-OS trial; odload and the patched HAL were observed in RAM. Original entry/config/helper and the main candidate ISO remain preserved. Live CI.dll state confirms Test Mode off; login/desktop and reboot validation are still pending. See NO-TESTMODE-IMPLEMENTATION-20261021.md; lower entries are historical milestones.

## Subsequent status — HAL signature rejected; original configuration restored

Normal boot with TESTSIGNING off showed 0xc0000428 for halacpi-tsc.dll. Automatic recovery had loaded WinRE rather than the desktop; its stalled instruction was not traced. The original BCD was restored byte-for-byte with TESTSIGNING and recoveryenabled on at 20:00:59 EDT, October 21. The VM is stopped during research; no new post-restoration desktop boot is claimed. Earlier first-desktop and successful-reboot milestones remain valid with Test Mode enabled.

Two alternatives were researched and the exact x86 loader was audited against primary source and matching Microsoft symbols. No alternate loader was installed and the candidate ISO was not changed. See NO-TESTMODE-RESEARCH-20261021.md for verified addresses, integrity-validation scope, an isolated WinPE experiment and the emulator-timer alternative. Earlier TESTSIGNING-off entries are historical trials; the current settings are restored.

## Diagnosing “Windows is loading files” during the TESTSIGNING-off trial

The first attempt (PID 17012) loaded installed WinRE; it is not a successful normal boot. Only the header of /Recovery/13dfe082-c264-11f1-8231-a6b04a391022/Winre.wim was read using a read-only NTFS loop: GUID b33d0860-544e-4553-bc30-83517e7bac73, one image. That GUID matched WIM headers in guest RAM. Neither the modified HAL nor a running kernel was observed in these samples. 86Box was paused and that load was closed before a recovery OS was observed running; no automatic repair was launched through the interface.

The same VM was reopened at 15:16:09 EDT, PID 12908, keeping TESTSIGNING off and all other BCD options unchanged. The user was asked to select Start Windows Normally if Windows Error Recovery appears. The reason recovery was selected is not established: do not infer a signature rejection or count this as successful validation with Test Mode off. See recovery-source-confirmed.json, boot-source.json and normal-retry.json in work/testsigning-off-20261021.

## Subsequent trial: TESTSIGNING disabled on the existing installation

The user requested disabling Test Mode. Following user-confirmed clean shutdown and verification that 86Box had exited, the actual Boot/BCD on the helper disk's FAT16 partition was read and preserved as BCD-before. Read-only libhivex identified default loader {13dfe081-c264-11f1-8231-a6b04a391022}; only Boolean element 16000049 changed from 01 to 00. This edited one hive byte (offset 10732) and one helper-disk byte (offset 102325228). All BCD options and the complete 256 MiB helper disk were compared: only that byte changed. nointegritychecks remains off; no executable, cosmetic watermark patch or host setting was changed.

Fresh boot started October 21 at 15:08:56 EDT, host PID 17012, unchanged OverDrive/interpreter/board/256 MiB, with no RAM patch. Boot outcome and disappearance of the watermark remain pending. The candidate ISO and its BCD templates still enable TESTSIGNING: this trial modifies only the existing installation. It does not yet establish that all modified components run without that mode. Evidence: work/testsigning-off-20261021/{extraction.json,hive-edit.json,apply.json,boot.json}. Reversible script: set_installed_testsigning.py.

## Current status — first desktop and first successful subsequent reboot

The first desktop was confirmed on October 21 at approximately 13:38 EDT, following the temporary RAM correction. The Winlogon deadline increase from 30,000 to 600,000 ms was then integrated permanently into System32/WinSxS on the installed disk and into the candidate ISO sources. The fresh 86Box boot began at 14:37:12 EDT; at 14:50:36 EDT a read-only memory check verified that Winlogon loaded the persistent code from disk without reapplying a RAM patch. The user then confirmed successful startup in the context of returning to the desktop. This records the first user-confirmed successful reboot to desktop after the repair; no new independent desktop screenshot or exact desktop-arrival measurement was obtained.

This differs from the initial automatic Setup reboot, which previously stopped at GRUB and required intervention; that issue remains unresolved. It also does not yet demonstrate a complete installation from an empty disk using the candidate. RAM, HAL/timer, ACPI, IDE, heap/IFEO, signatures, Winlogon, native NTFS repair, offsets, hashes and limitations remain documented here and in the supporting reports. Windows 7 ntdll code was not patched; clean-installation necessity of the heap/IFEO workaround remains unproven by an A/B test.

Entries below are historical snapshots: pending, RAM-only and unmodified-disk statements describe their original time and are superseded by this current status. New evidence: work/winlogon-integration/maintenance/post-repair-desktop-confirmation.json and loaded-winlogon-verification.json.

## Subsequent boot verified — 18:50:36 UTC (14:50 EDT)

The fresh 86Box process started at 18:37:12 UTC loaded Winlogon (guest PID 424, base 0x680000) from the repaired disk. A read-only memory check with no write permissions confirmed the entire relocated fragment and its 600,000 ms immediate. No RAM patch was reapplied. This proves the persistent correction loaded, but does not yet establish completion of this new login or a clean installation of the candidate. Evidence: work/winlogon-integration/maintenance/loaded-winlogon-verification.json.

Provisional record, October 21, 2026. Read alongside the original evidence retained in the archive. The complete acceptance path, “empty disk → native Setup → OOBE → first login → desktop without repairs,” has not yet been validated.

## Original ISO deleted by the user

After candidate verification, the user deleted Win7_Ult_SP1_English_x32.iso. The candidate remains in Downloads and the original extracted WIMs in work/source/sources are still present. The updated kit and candidate can create a new empty VM without that original ISO; its identity/hash remains historical evidence.

## Permanent correction confirmed on the installed disk

The disk now contains the 600,000 ms Winlogon deadline in System32/WinSxS. Native WinPE NTFS recovery was followed by verified bytes, two hard links, preserved security and clean-volume readiness. The file no longer depends on rewriting this change in RAM. Subsequent boot is validated separately; this is not a repair-free clean installation. See WINLOGON-INSTALLED-DISK-20261021.md. Four old test ISOs were deleted after candidate/kit verification; the candidate is in Downloads.

## Verified media integration — October 21, after the first desktop

The candidate ISO is now in Downloads: Windows7-SP1-x86-OverDrive-83MHz-256MB-candidate.iso, 2,448,736,256 bytes, SHA256 `6de7e9ab779e647fec48b064f3b558d9986b2e3f7d2df47601bf52337d4de0ef`. It contains the 600,000 ms Winlogon timeout in System32/WinSxS for WinPE and installation. Ten paths in five indices of three WIMs were updated, test-signed, checked with isolated execution and fully WIM-verified. ISO readback compared 878 files: 876 unchanged; only boot.wim/install.wim differ. Both WIMs were also verified through ISO9660 and UDF; BOOTMGR and boot catalog were checked.

See WINLOGON-INTEGRATION-20261021.md for offsets, hashes, scripts, signature and servicing/SFC limitations. No ntdll modification was made in this integration. This is a candidate: a fresh installation and Windows acceptance of the integrated binary remain unvalidated.

The user rebooted after reaching the desktop, before the installed-disk patch; the Windows boot bar returned. The emulator was closed during that boot to prepare offline maintenance; a clean Windows shutdown was not confirmed. The NTFS write-readiness probe detected an unclean volume (exit 15). Original files were preserved and verified; no force/ntfsfix or guest-disk write was performed. The installed disk is still unmodified; a native WinPE maintenance session is being prepared to recover the journal and apply the file. Record subsequent outcomes separately.

## User-confirmed milestone: approximately 13:38 EDT — desktop reached

On October 21, 2026 the user reported that the desktop had appeared. This records confirmation time, not the exact arrival instant. Earlier observations found userinit.exe, dwm.exe and explorer.exe at 13:04:30 and visually confirmed Preparing your desktop at 13:05. No new independent screenshot, application responsiveness test or subsequent reboot validation was performed at this milestone. Earlier pending statements are historical observations superseded by this update.

Windows 7 Ultimate SP1 x86 reached the desktop with the Pentium OverDrive 83 MHz / 256 MiB / Shuttle HOT-433A configuration in the private 86Box 6.0 build. This run reached the desktop, but does NOT yet validate empty disk → installation → OOBE → first login → desktop without repairs: it required a manual reset after the GRUB console and a Winlogon LogonUI startup-wait correction applied only in guest RAM. That correction is not integrated into the guest disk or ISO, and persistence across reboot is unvalidated. No additional guest modification was made to record this milestone.

Approximately 56 host wall-clock minutes elapsed between the temporary patch at 12:42:17 and this confirmation, including a manual pause; this is NOT active installation time or an exact first-login measurement. No comparable total installation duration has been measured because monitor sleep, pauses and other interventions occurred. Also preserve test_winlogon_timeout.py, its JSON journal and WINLOGON-STARTUP-TIMEOUT-20261021.md: existing ZIPs predate this correction and desktop. No disk, ISO or evidence was deleted.

## Update: 13:05 EDT — first login and desktop preparation

“Preparing your desktop...” was visually confirmed. The 13:04:30 memory observation found userinit.exe, dwm.exe and explorer.exe after a login-notification wait. Examined Security events showed successful interactive authentication (4624 type 2); Winlogon events recorded Profiles completion after 89 guest seconds. The completed desktop/taskbar has not yet been observed.

This progress followed a post-OOBE runtime experiment: at 12:42:17 the in-memory LogonUI startup wait was extended from 30,000 to 600,000 ms with exact binary guards, preserved original value and verified readback. The normal-exit/relaunch loop stopped and Welcome appeared at 12:46. This is a maximum ending when ServerReadyEvent is signaled, not a mandatory ten-minute delay or the cause of subsequent Welcome duration. Guest disk and ISO do not yet contain this volatile change. See WINLOGON-STARTUP-TIMEOUT-20261021.md. This run is not a repair-free installation validation: integrate the correction, resolve the first GRUB reboot failure and repeat from an empty disk.

## Update: 12:10 EDT — OOBE completed successfully

After the user completed the forms and saw “Windows is finalizing your settings,” another black screen appeared. This time the monitor remained active at 61 Hz. Complete UnattendGC records confirm “OOBE wizard finish has been called,” IMAGE_STATE_UNDEPLOYABLE → IMAGE_STATE_COMPLETE, and OOBELdr/WinDeploy exit codes 0x0. Both setuperr.log files were empty. OOBE therefore completed; the first desktop is still unconfirmed. msoobe/windeploy were gone from RAM; LogonUI was present and Explorer was not yet observed. No guest restart or repair was performed. Evidence: work/cbs-20261021-161018/2-setupact.log and runtime-20261021-firstlogin-current.json. Earlier ZIPs are snapshots predating this milestone.

## Confirmed update: 11:56 EDT — black screen resolved

The black screen was NOT an OOBE deadlock: the emulated monitor was in DPMS power saving. Window structures read with the exact win32k PDB showed “Set Up Windows” and the user/computer-name controls already created, visible and inside the active desktop. The main thread was normally waiting for UI messages in MSOOBE_DisplayUI → DirectUI → RealMsgWaitForMultipleObjectsEx. Official 86Box v6.0 code confirmed the “Monitor in sleep mode” indicator reflects mon_dpms. The user canceled the video settings dialog they had opened and then used physical mouse/keyboard input inside the VM: the form appeared. A fresh screenshot confirmed it and the monitor indicator changed to 61 Hz. No reboot or Windows patch was needed.

Earlier “persistent wait without verified progress” reports were partial observations, not evidence of a deadlock or a new heap/ntdll defect. I should have checked monitor power saving sooner. Remote input captured the mouse but did not wake the display; the precise reason it behaved differently from physical input remains unproven. Full on-disk UnattendGC logs included background preparation and EULA discovery omitted by the partial RAM search. A TabletInputService warning was followed by further steps and did not prevent the form appearing.

Time spent with the monitor asleep must not be counted as active installation time. The form was ready before visual confirmation, but its actual completion time was not measured. OOBE remains incomplete: account creation, remaining screens and first desktop are still pending. The earlier first-reboot GRUB issue and the unproven necessity of the LFH workaround remain separate.

The main ZIP retains its earlier snapshot and hash. Also keep OOBE-DIAGNOSIS-SUPPLEMENT-20261021.zip with this correction and new evidence. Reference code: https://github.com/86Box/86Box/blob/v6.0/src/qt/qt_mainwindow.cpp

## Established result and limitations

Native Setup copied and applied Windows, completed phase 2, generated BCD entries preserving the custom HAL, and booted the installed system. Device preparation completed. The apparently stalled SppInstaller operation eventually completed by itself with S_OK. A subsequent reboot reached Windows. At 10:27 EDT on October 21, windeploy.exe, oobeldr.exe and msoobe.exe were present; the user had reported the mouse pointer appearing. This establishes OOBE execution, not OOBE completion or a usable desktop.

The initial automatic reboot stopped at a GRUB console. The user manually reset before the 07:19 observation. That first boot failure remains unresolved. A later successful reboot does not make this an unattended clean installation. The causal necessity of the heap workaround on Windows 7 also remains unproven.

The earlier Vista installation reached the desktop after many iterations and repairs. Its OS disk was deleted at the user's request. Its separate bilingual documentation is included for historical context; Vista results do not establish a clean Windows 7 installation.

## Machine and media

Shuttle HOT-433A, hot433a_v451pg BIOS, Pentium OverDrive P24T at 83,333,333 Hz, multiplier 2.5, 256 MiB RAM, CPU interpreter (dynarec off), S3 Trio64 PCI, PS/2 keyboard/mouse, clock synchronization disabled. The host identifies an i7-1185G7. Host load and actual emulation speed affect elapsed times.

The private 86Box 6.0 build 9001 carries the Vista experiment's UMC IDE correction: PCI function 0 advertises multifunction (bit 0x80); function 1 advertises ProgIF 0x00. No CPU-core modification is established. The archive retains the executable, runtime DLLs, assets and ROMs so reinstalling this experiment need not depend on keeping the old Vista folder.

| Medium | Purpose and observed result |
|---|---|
| Win7_Ult_SP1_English_x32.iso | Untouched verified source, Ultimate x86 SP1 6.1.7601.17514. Full install.wim integrity passed. |
| windows7-ultimate-sp1-x32-esp.iso | Rejected earlier source: install.wim was corrupt before patching. Two extractors produced identical data; hwruklm.dat failed integrity. |
| windows7-overdrive-winpe-test.iso | Diagnostic WinPE only; no install.wim, cannot perform a full installation. |
| windows7-overdrive-test.iso | Initial complete variant, no additional pagefile. Failed before license UI with 0xE0000100. |
| windows7-overdrive-paging-test.iso | Bootstrap v1 adds 96 MiB paging and directly starts X:\Sources\setup.exe. Reached Upgrade/Custom. |
| windows7-overdrive-paging-standard-test.iso | Current variant; bootstrap v2 starts original X:\setup.exe, preserving DVD welcome flow. Applied Windows and reached OOBE processes. |

The English source was UDF; the rebuilt image includes ISO9660/Joliet/UDF 2.60 to let GRUB4DOS locate BOOTMGR. Final install.wim contains Ultimate only, exported from source index 5 to output index 1. Source autounattend was disabled. Exact ISO, WIM, component and evidence hashes are retained in JSON reports and the kit manifest.

Current ISO: 2,442,668,032 bytes; SHA256 `8d2d1c11afada898c27bf8c0bf428687746c13191b1563b94fb86c35effa8bb7`.

English source: 2,564,476,928 bytes; SHA256 `e2c009a66d63a742941f5087acae1aa438dcbe87010bddd53884b1af6b22c940`.

## Exact modifications

1. **Ramtech RAM bypass.** For x86 winsetup.dll 6.1.7601.17514, file offset 0x8e7f5 / RVA 0x8f1f5: `77 07 3D 78 01` → `E9 04 00 00 00`. Applied to DVD sources and boot.wim index 2 sources. Guards cover unique signature, version, sections, relocations, branch target and checksum. Thirty-two execution cases and two negative cases passed. Runtime Setup logs show the 256 MiB versus 376 MiB check was bypassed. This does not add memory or prevent commit exhaustion.
2. **HAL timer.** Uses Windows 7's own HAL, not Vista's binary. Five READ_PORT_ULONG call sites at RVAs 0x961a, 0x96c5, 0x96e0, 0x97ef and 0xb740 point to shim RVA 0x120f0. Formula: `((TSC * 184488345) >> 32) & 0xffffff`, scaling 83,333,333 Hz to the 3,579,545 Hz PM timer. Shim bytes: `530f3189c189d3b89911ff0af7e189d1b89911ff0af7e301c825ffffff005bc20400`. The 1,006 isolated arithmetic/EBX/stack cases passed. A different CPU frequency requires recalculation and validation.
3. **HAL signing and alias.** Private SHA1 test signature dated 2010, using the Vista test certificate valid 2000–2045. The host trust store was not modified. The signed file is installed as System32/hal.dll, halacpi.dll and halacpi-tsc.dll in boot/1, boot/2 and installed Ultimate. Signed SHA256: `23332b447ffc66009c3f81efac8f79a0b7a9e29357e7745535d1c1177ffce027`. WinSxS HAL copies remain stock. The explicit boot alias avoids selecting a different HAL. Servicing/update behavior has not been validated.
4. **BCD and BCD-Template.** HAL 0x22000012 = halacpi-tsc.dll; DetectHAL 0x26000010 = 0; testsigning 0x16000049 = 1; nointegritychecks 0x16000048 = 0; DisableCrashAutoReboot 0x26000024 = 1; bootlog 0x26000090 = 1. DVD BCD and all three private templates were patched, including BIOS winload entries a1943bbc-ea85-487c-97c7-c9ede908a38a and cbd971bf-b7b8-4885-951a-fa03044f5d71. Native Setup inherited these settings without a post-install manual BCD repair. Memory checks confirmed the shim and five call sites in two installed-system boots.
5. **Heap/LFH.** No ntdll or kernel code patch was made. Per-process IFEO GlobalFlag, REG_SZ UTF-16LE `0x00000010`, enables tail checking following the Vista workaround. WinPE targets: csrss, vds, svchost, setup. Installed targets: those four plus services, lsass, sppsvc, SearchIndexer, spoolsv, msoobe, WinSAT, SearchProtocolHost, explorer and dwm. No global Session Manager flag was set. Its causal necessity on Windows 7 remains unknown; a clean comparison without this setting is still required.
6. **Microcode and crash settings.** ControlSet001/CrashControl/AutoReboot = DWORD 0 in all three SYSTEM hives. mcupdate_GenuineIntel.dll is renamed to .dll.overdrive-original with its bytes preserved, bypassing the MSR 0x8b path that failed in Vista. An isolated Windows 7 necessity test has not been performed.

## ACPI, GRUB and disk layout

GRUB2 reserves FACS at 0x90000 and seeds RSDP at 0x9ff00. Injection relocates RSDP to approximately 0x9f300 with EBDA 0x9f00. FADT advertises PM I/O 0xe00 and SCI IRQ 9. These experimental tables do not create real ACPI chipset hardware or a working SCI backend; no APIC/HPET is advertised. The HAL uses scaled TSC instead of the unavailable I/O PM timer. Full boot configuration and FADT/DSDT bytes are retained in the seed.

Boot chain: floppy → GRUB2/injection → GRUB4DOS → installed BOOTMGR search, with DVD BOOTMGR fallback. The preserved seed includes embedded GRUB before the partition and six clean root files: GRLDR, FADT, DSDT, G2VISTA, IORW, MENU.LST. The untouched 128 MiB helper was expanded into a separate 256 MiB FAT16 copy, geometry 32/16/1024, partition LBA 2048, 4 KiB clusters, adding O7SWAP.TAG. The kit seed reproduces the exact original clean 256 MiB helper and 1.44 MiB boot floppy hashes.

The live helper was subsequently changed by Setup: Windows MBR/VBR, BOOTMGR, Boot/BCD and paging. It is not the pristine seed. Setup used its partition as the system partition. The separate sparse target is 21,474,754,560 logical bytes, geometry 63/16/41610, with native NTFS at LBA 2048. E:/D: letters during WinPE phases do not establish the installed OS's final C: letter.

## Paging bootstrap

odboot.exe is an i486 PE without CRT, SSE/MMX/CMOV, importing kernel32/user32 only. boot.wim index 2 Winpeshl.ini starts it. It scans C: through Z: except X: for exact marker `WIN7-OVERDRIVE-SWAP-7C795F9B-6FCE-40E2`. It rejects duplicates, volumes larger than 300 MiB and free space plus existing pagefile smaller than 200 MiB. It runs wpeutil CreatePageFile /path=<helper>:\ODSWAP.SYS /size=96, waits for success and logs to X:\odboot.log and helper ODBOOT.LOG. It does not partition or format the OS target. Ten mocked Unicorn cases passed.

Runtime confirmed the 100,663,296-byte file and commit limit 90,012 pages versus 65,436 without it. The initial failed trial had 65,028/65,436 committed pages: only 1.59 MiB commit headroom and 6.95 MiB available physical memory. This supports memory exhaustion for that trial, not a universal explanation for 0xE0000100. Native Setup later created a 256 MiB target WinPEpge.sys (155,548-page limit). Installed Windows created its normal pagefile (327,580-page limit observed). Physical RAM remained 256 MiB throughout.

## Timeline and measured time

Host times below are EDT. Guest clock dates were inherited from BIOS and differed from real dates. Guest log durations cannot be treated as wall-clock measurements without independent timing.

| Time | Observation / event |
|---|---|
| October 18–19 | English source verified; initial full Setup failed before license UI without additional paging. |
| October 19, early morning | Direct paging variant reached Upgrade/Custom. User slept about seven hours; this is not measured installation time. |
| October 19 08:31:57 | Agent stopped and reopened 86Box to switch to the standard ISO without first checking the display. This explains the entire window disappearing; a guest partition-screen crash was not established. |
| October 19 ~09:14 | Copying Windows files, native NTFS formatting and Setup paging observed. |
| October 20 22:01:15 | Current PID 8624 started via shortcut. Do not assume continuous execution since October 19. |
| October 21 ~01:32 | Overnight disk-write milestone; Panther records completed image application and phase 2. |
| Before 07:19 | User found GRUB console and manually reset. |
| 07:19–07:33 | Installed boot: System, then smss and setupcl. |
| 08:05–08:20 | Device preparation 35/76 → 49/76 → 63/76 → 74/78 → 78/78. Enumeration expanded the total; 100% concerned this subphase only. |
| 08:32 | CryptoSysPrep_Specialize returned 0. SppInstaller phase 24 / index 2 / sequence 27 subsequently appeared stationary. |
| 09:31:49, 09:36:58 | Two short UI pauses for diagnosis, then verified resume. No RAM writes or new patches. |
| 09:46–09:47 | New logs show sequence 27 S_OK, later steps and requested reboot. setuperr empty. |
| ~10:10 | New boot confirmed by changed kernel/HAL physical bases and new processes; custom HAL still matches. |
| 10:27 | oobeldr and msoobe executing. First desktop not yet validated. |

Tasks 35→49 took 290.14 host seconds: approximately 20.7 seconds/task for that interval. Another partial average was about 18 seconds/task. Neither predicts licensing operations. WIMApplyImage logged 05:30:21→07:24:24, 1 h 54 min 3 s on the guest clock. Launch at 22:01 to the 01:32 write milestone was approximately 3 h 31 min wall time, including interaction and several phases, not an isolated copy benchmark. No measured Windows 7 time-to-desktop exists yet.

## SPP delay diagnosis

Setup waited while one sppsvc thread consumed user CPU. There was memory headroom, and the interpreter continued executing instructions. Candidate interrupt frames pointed to scalar arithmetic in sppobjs.dll around RVA 0xb68xx; instruction bytes matched the source binary. These stack/frame candidates are not guaranteed live contexts: large values do not establish overflow or corrupt lengths. The exact public PDB was unavailable (404 for the matching identifiers), so the precise cryptographic operation was not identified. Do not claim RSA key generation.

Sequence 27 logged 13:52:15→14:28:25, 36 min 10 s guest time. It was directly observed active for more than 64 wall minutes, without exact start/end measurements. It eventually returned S_OK by itself. CPU-intensive licensing work on the interpreted 83 MHz processor is the most consistent explanation; a permanent deadlock was not established. No additional patch or reset was needed to pass this point. SPP-DIAGNOSIS-20261021.md preserves the detailed bilingual diagnosis and its limitations.

## Preservation, reconstruction and later cleanup

Keep the current ISO alongside WINDOWS7-RECONSTRUCTION-KIT-20261021.zip. The ZIP retains both reports, original scripts, JSON tests, selected logs, small modified components, clean helper seed, configuration/NVR and full emulator/ROMs. It excludes ISO/WIM files, the installed Windows disk, full mutable helper, private signing keys and most WSL build dependencies. Its SHA256 manifest and CRC verification support integrity checks. It records this date, not later OOBE changes.

Extract to a new folder. With Python 3.11 or newer, first run `python restore_preserved_vm.py --verify-seed`. This reconstructs the helper in memory without creating VM disks. For another trial run `python restore_preserved_vm.py --iso "PATH/current.iso" --new-vm "PATH/new-folder"`. It refuses existing directories and verifies the ISO hash, then creates a blank sparse 20 GiB disk, clean 256 MiB helper, floppy and configuration. Full new-VM creation was not exercised here to conserve space; seed reconstruction was verified. Then use Launch-VM.ps1 -VmPath "PATH/new-folder". Never run two processes against the same VM disks.

This supports a fresh experimental installation attempt. It does not restore existing accounts, personal files, passwords, activation or the deleted disk's state, and it cannot guarantee the still-pending installation result. Deleting the original ISO means that rebuilding from a clean source requires reacquiring a copy with the recorded SHA256 and restoring build dependencies. Historical build scripts contain old absolute paths requiring adaptation; they are not a universal one-click builder.

Historical build order: inspect_media.py → inspect_wim.sh → audit_components.py → patch_ram.py / patch_hal.py → prepare_hives.py → extract_templates.sh → patch_templates.py → HAL signing → validate_patches.py / verify_hives.py → build_wims.sh → build_iso.py; followed by build_odboot.sh → validate_odboot.py → prepare_paging_wim.sh standard → prepare_paging_helper.py → build_iso.py --paging-standard → activate_paging_trial.py --standard. Stop the VM before changing its media. Dependencies include Python with pycdlib/pefile/Unicorn/Capstone, WSL, wimlib, hivex, GRUB, osslsigncode, MinGW compiler and binutils. The already signed HAL is retained so this exact binary can be reused without a private key.

No files were deleted during preservation. Before later cleanup: record the final OOBE outcome, shut down the VM correctly, verify the retained ZIP and ISO, and decide whether installed files must be recovered. A sparse disk's logical 20 GiB does not imply 20 GiB recoverable host space. The original ISO occupies approximately 2.39 GiB; older variants and temporary WIMs are separate cleanup candidates requiring authorization. Keep the private emulator folder until the extracted kit has been checked for emulator/ROM completeness.

## Bare metal

The ISO is an experimental starting point, not validated ready-to-install media for a physical HOT-433A. The ISO alone does not contain the entire external GRUB/ACPI chain. Tables describe this emulated configuration; they do not create real ACPI hardware, SCI or registers. Scaled TSC assumes the stated frequency. The UMC IDE correction changes 86Box's emulated device, not a physical board. Bare-metal work must check BIOS, memory map, storage/ATAPI, interrupts, timing and restart behavior. Do not write helper images directly over physical disks containing data. A successful 86Box desktop would not validate those hardware dependencies.

## Evidence and references

implementation-status.json records status; iso-paging-standard-build.json records media. See hal-tsc-patch.json, bcd-template-patches.json, guest-hive-patches.json, *-validation.json and WIM verification reports. RUNTIME-VALIDATION-20261019.md covers early variants; RUNTIME-REVIEW-20261021.md and SPP-DIAGNOSIS-20261021.md cover installed boot and SPP. evidence/ retains selected Panther/BCD and memory observations. Memory extracts are diagnostics, not full restorable RAM images.

- Ramtech: https://rutube.ru/video/2e3f2f9cadcd1f6fdb9a31071a8fcceb/
- RAM bypass discussion: https://www.sevenforums.com/threads/install-windows-7-on-computer-with-less-than-512mb-ram.20967/
- Microsoft PE format: https://learn.microsoft.com/en-us/windows/win32/debug/pe-format
- BCD/templates: https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/bcdboot-command-line-options-techref-di

