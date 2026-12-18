$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$taskPython = 'C:\Users\user\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
$taskLinuxRoot = '/mnt/c/Users/user/Downloads/windows7-overdrive-acpi'
$taskLinuxTools = '/mnt/c/Users/user/Downloads/vista-overdrive-acpi/tools/root'
$taskLibraries = "LD_LIBRARY_PATH=$taskLinuxTools/usr/lib/x86_64-linux-gnu"
function Invoke-TaskPython {
    param([string[]]$TaskArguments)
    & $taskPython @TaskArguments
    if ($LASTEXITCODE -ne 0) { throw "Python failed: $TaskArguments" }
}
function Invoke-TaskWsl {
    param([string[]]$TaskArguments)
    & wsl.exe --exec @TaskArguments
    if ($LASTEXITCODE -ne 0) { throw "WSL failed: $TaskArguments" }
}
if (-not (Select-String -LiteralPath (Join-Path $taskRoot 'work\source-install-verification.log') -SimpleMatch 'was successfully verified.')) {
    throw 'The source install.wim has not passed full verification'
}
Invoke-TaskPython @((Join-Path $taskRoot 'patch_ram.py'),(Join-Path $taskRoot 'work\source\sources\winsetup.dll'),(Join-Path $taskRoot 'work\patched\dvd\winsetup.dll'))
Invoke-TaskPython @((Join-Path $taskRoot 'patch_ram.py'),(Join-Path $taskRoot 'work\components\boot\2\sources\winsetup.dll'),(Join-Path $taskRoot 'work\patched\boot2\winsetup.dll'))
Invoke-TaskPython @((Join-Path $taskRoot 'patch_hal.py'))
Invoke-TaskWsl @('/usr/bin/env',$taskLibraries,'/usr/bin/python3',"$taskLinuxRoot/prepare_hives.py")
Invoke-TaskWsl @('/bin/bash',"$taskLinuxRoot/extract_templates.sh")
Invoke-TaskWsl @('/usr/bin/env',$taskLibraries,'/usr/bin/python3',"$taskLinuxRoot/patch_templates.py")
Invoke-TaskWsl @('/usr/bin/env',$taskLibraries,"$taskLinuxTools/usr/bin/osslsigncode",'sign',
  '-certs','/mnt/c/Users/user/Downloads/vista-overdrive-acpi/hal-test-signing/test-cert.pem',
  '-key','/mnt/c/Users/user/Downloads/vista-overdrive-acpi/hal-test-signing/test-key.pem',
  '-h','sha1','-time','1286668800','-in',"$taskLinuxRoot/work/patched/halacpi-tsc-unsigned.dll",
  '-out',"$taskLinuxRoot/work/patched/halacpi-tsc.dll")
Invoke-TaskPython @((Join-Path $taskRoot 'validate_patches.py'))
Invoke-TaskWsl @('/usr/bin/env',$taskLibraries,'/usr/bin/python3',"$taskLinuxRoot/verify_hives.py")
Invoke-TaskWsl @('/bin/bash','-c',"/bin/bash $taskLinuxRoot/build_wims.sh > $taskLinuxRoot/work/build-wims.log 2>&1")
