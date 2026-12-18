# The two configurations share one NTFS image. Refuse a second emulator process.
$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$taskVm = Join-Path $taskRoot 'vm\no-testmode-installed'
$taskDisk = Join-Path $taskRoot 'vm\overdrive-256\disk.img'
$taskEmulator = Join-Path (Split-Path -Parent $taskRoot) 'vista-overdrive-acpi\emulator-86box60-idefix\86Box.exe'
$taskRoms = Join-Path (Split-Path -Parent $taskRoot) 'vista-overdrive-acpi\emulator-86box60-idefix\roms'
if (-not (Test-Path -LiteralPath $taskEmulator -PathType Leaf)) {
    $taskEmulator = Join-Path $taskRoot 'emulator\86Box.exe'
    $taskRoms = Join-Path $taskRoot 'emulator\roms'
}
if (Get-Process -Name 86Box -ErrorAction SilentlyContinue) {
    throw '86Box is already running. Stop that VM before starting another configuration of this shared Windows disk.'
}
foreach ($taskRequired in @($taskEmulator,$taskDisk,(Join-Path $taskVm '86box.cfg'),(Join-Path $taskVm 'grub2-win7-paging.img'))) {
    if (-not (Test-Path -LiteralPath $taskRequired -PathType Leaf)) { throw "Missing file: $taskRequired" }
}
if (-not (Test-Path -LiteralPath $taskRoms -PathType Container)) { throw 'Missing 86Box ROM directory.' }
$taskCfg = Get-Content -LiteralPath (Join-Path $taskVm '86box.cfg') -Raw
if ($taskCfg -notmatch '(?m)^cpu_family\s*=\s*pentium_p24t\s*$' -or
    $taskCfg -notmatch '(?m)^mem_size\s*=\s*262144\s*$' -or
    $taskCfg -notmatch '(?m)^cpu_use_dynarec\s*=\s*0\s*$') { throw 'Unexpected OverDrive hardware configuration.' }
# This is the interactive VM requested by the user; its window must be visible.
$taskProcess = Start-Process -FilePath $taskEmulator -WorkingDirectory $taskVm -ArgumentList @(
    '-P',('"'+$taskVm+'"'),'-R',('"'+$taskRoms+'"'),'-V','"Windows 7 OverDrive - no Test Mode"'
) -WindowStyle Normal -PassThru
[ordered]@{started_utc=[DateTime]::UtcNow.ToString('o');pid=$taskProcess.Id;vm=$taskVm;shared_disk=$taskDisk} |
    ConvertTo-Json -Compress | Add-Content -LiteralPath (Join-Path $taskRoot 'work\no-testmode-installed\launch-history.jsonl') -Encoding UTF8
