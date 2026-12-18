param([Parameter(Mandatory=$true)][string]$VmPath)
$ErrorActionPreference = 'Stop'
$taskVmPath = (Resolve-Path -LiteralPath $VmPath).Path
$taskEmulator = Join-Path $PSScriptRoot 'emulator\86Box.exe'
$taskRoms = Join-Path $PSScriptRoot 'emulator\roms'
if (-not (Test-Path -LiteralPath $taskEmulator -PathType Leaf)) { throw 'Extract the complete reconstruction ZIP before launching.' }
foreach ($taskRequired in @('86box.cfg','disk.img','grub2-win7-paging.img','acpi-boot-paging.img')) {
    if (-not (Test-Path -LiteralPath (Join-Path $taskVmPath $taskRequired) -PathType Leaf)) { throw "Missing VM file: $taskRequired" }
}
$taskRunning = Get-CimInstance Win32_Process -Filter "Name='86Box.exe'" | Where-Object { $_.CommandLine -and $_.CommandLine.IndexOf($taskVmPath,[StringComparison]::OrdinalIgnoreCase) -ge 0 }
if ($taskRunning) { throw 'This VM directory is already in use by 86Box.' }
# This is the interactive VM requested by the user, so its window is visible.
Start-Process -FilePath $taskEmulator -WorkingDirectory $taskVmPath -ArgumentList @('-P',('"'+$taskVmPath+'"'),'-R',('"'+$taskRoms+'"'),'-V','"Windows 7 - Pentium OverDrive 83 MHz - 256 MB"')
