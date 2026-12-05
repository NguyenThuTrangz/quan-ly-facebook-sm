param([string]$Screenshot, [string]$UserDataDir, [string]$DataDir)
$ErrorActionPreference = 'Stop'
$script:AppDir = $PSScriptRoot
. (Join-Path $PSScriptRoot 'src\Profiles.ps1')
. (Join-Path $PSScriptRoot 'src\Tasks.ps1')
. (Join-Path $PSScriptRoot 'src\Content.ps1')
. (Join-Path $PSScriptRoot 'src\ProfileKit.ps1')
. (Join-Path $PSScriptRoot 'src\Friends.ps1')
. (Join-Path $PSScriptRoot 'src\UI.Friends.ps1')
. (Join-Path $PSScriptRoot 'src\UI.ps1')
. (Join-Path $PSScriptRoot 'src\Theme.ps1')
. (Join-Path $PSScriptRoot 'src\UI.Content.ps1')
. (Join-Path $PSScriptRoot 'src\UI.Kit.ps1')
if (-not $UserDataDir) { $UserDataDir = Get-DefaultUserDataDir }
if (-not $DataDir) { $DataDir = Get-DefaultDataDir }
Start-SmockUI -UserDataDir $UserDataDir -DataDir $DataDir -Screenshot $Screenshot
