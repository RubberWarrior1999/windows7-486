$ErrorActionPreference='Stop'
$taskRoot=$PSScriptRoot
$taskLauncher=Join-Path $taskRoot 'Launch-NoTestMode.ps1'
$taskLink=Join-Path (Split-Path -Parent $taskRoot) 'Windows 7 OverDrive - Sin Test Mode.lnk'
$taskShellPath=Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
if (-not (Test-Path -LiteralPath $taskLauncher -PathType Leaf)) { throw 'Missing no-Test-Mode launcher.' }
$taskArguments='-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "'+$taskLauncher+'"'
$taskShell=New-Object -ComObject WScript.Shell
if (Test-Path -LiteralPath $taskLink) {
    $taskExisting=$taskShell.CreateShortcut($taskLink)
    if ($taskExisting.TargetPath -ne $taskShellPath -or $taskExisting.Arguments -ne $taskArguments) { throw 'Preserving an unrelated existing shortcut.' }
}
$taskShortcut=$taskShell.CreateShortcut($taskLink)
$taskShortcut.TargetPath=$taskShellPath
$taskShortcut.Arguments=$taskArguments
$taskShortcut.WorkingDirectory=$taskRoot
$taskShortcut.Description='Windows 7 OverDrive sin Test Mode; comparte disco con la VM original. No abrir ambas a la vez.'
$taskShortcut.WindowStyle=7
$taskShortcut.IconLocation=(Join-Path (Split-Path -Parent $taskRoot) 'vista-overdrive-acpi\emulator-86box60-idefix\86Box.exe')+',0'
$taskShortcut.Save()
$taskReadback=$taskShell.CreateShortcut($taskLink)
if ($taskReadback.TargetPath -ne $taskShellPath -or $taskReadback.Arguments -ne $taskArguments) { throw 'Shortcut readback failed.' }
[ordered]@{created_utc=[DateTime]::UtcNow.ToString('o');shortcut=$taskLink;launcher=$taskLauncher;
    target=$taskShellPath;arguments=$taskArguments;sha256=(Get-FileHash -LiteralPath $taskLink -Algorithm SHA256).Hash.ToLowerInvariant();
    emulator_started=$false;host_execution_policy_persistently_changed=$false} |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $taskRoot 'work\no-testmode-installed\shortcut.json') -Encoding UTF8
Write-Output $taskLink
