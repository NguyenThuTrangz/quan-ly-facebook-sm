param([string]$Screenshot, [string]$UserDataDir, [string]$DataDir)
$ErrorActionPreference = 'Stop'
$script:AppDir = $PSScriptRoot
. (Join-Path $PSScriptRoot 'src\Profiles.ps1')
. (Join-Path $PSScriptRoot 'src\Tasks.ps1')
. (Join-Path $PSScriptRoot 'src\UI.ps1')
if (-not $UserDataDir) { $UserDataDir = Get-DefaultUserDataDir }
if (-not $DataDir) { $DataDir = Get-DefaultDataDir }
Start-SmockUI -UserDataDir $UserDataDir -DataDir $DataDir -Screenshot $Screenshot
