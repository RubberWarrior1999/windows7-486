param(
    [Parameter(Mandatory=$true)][string]$Salida,
    [string]$RevisionTrabajo = 'r91',
    [switch]$ReintegrarWim,
    [switch]$SoloVerificar
)
$ErrorActionPreference = 'Stop'
$scriptArgs = @(
    (Join-Path $PSScriptRoot 'rebuild_first_stage_iso.py'),
    '--build-revision', $RevisionTrabajo,
    '--output', $Salida
)
if ($ReintegrarWim) { $scriptArgs += '--reintegrate-wims' }
if ($SoloVerificar) { $scriptArgs += '--verify-only' }
& python @scriptArgs
if ($LASTEXITCODE -ne 0) { throw "No se completó la construcción: código $LASTEXITCODE" }
