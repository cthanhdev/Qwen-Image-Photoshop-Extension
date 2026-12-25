<#
.SYNOPSIS
    Sideloads or uninstalls the Qwen-Image-Photoshop-Extension CEP panel on Windows.
.DESCRIPTION
    Windows-specific installer (modifies per-user HKCU Adobe CSXS registry keys to enable
    unsigned local CEP extensions without Adobe Marketplace review or Creative Cloud).
    Links (Junction) or copies `cep-extension/` into `%APPDATA%\Adobe\CEP\extensions\`.
    Sets `PlayerDebugMode` = "1" (String) across CSXS.6 through CSXS.12
    (covering Photoshop CC 2015 through 2025+).
.NOTES
    Windows PowerShell 5.1+ compatible. Runs per-user (HKCU + %APPDATA%), no admin required.
#>
[CmdletBinding()]
param(
    [ValidateSet("Junction", "Copy")]
    [string]$Mode = "Junction",
    [switch]$Force,
    [switch]$Uninstall,
    [string]$ExtensionId = "com.qwen.image.photoshop",
    [int]$CsxsMin = 6,
    [int]$CsxsMax = 12
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if ($env:OS -ne "Windows_NT") {
    throw "This script is Windows-specific (requires %APPDATA% and HKCU CSXS registry keys)."
}

if ([string]::IsNullOrWhiteSpace($env:APPDATA)) {
    throw "APPDATA environment variable is not set."
}

$ProjectRoot = [System.IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot))
$SourceDir = Join-Path $ProjectRoot "cep-extension"
$CepExtensionsRoot = Join-Path $env:APPDATA "Adobe\CEP\extensions"
$TargetDir = Join-Path $CepExtensionsRoot $ExtensionId

function Remove-ExtensionTarget {
    param([string]$PathToRemove)
    if (-not (Test-Path -LiteralPath $PathToRemove)) {
        return
    }
    $item = Get-Item -LiteralPath $PathToRemove -Force
    $isReparse = (($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0)
    if ($isReparse) {
        # Remove the junction/symlink itself without touching the source directory contents.
        [System.IO.Directory]::Delete($PathToRemove)
    } else {
        Remove-Item -LiteralPath $PathToRemove -Recurse -Force
    }
}

Write-Host "=== Qwen-Image CEP Windows Installer ===" -ForegroundColor Cyan
Write-Host "Extension ID : $ExtensionId"
Write-Host "Target Path  : $TargetDir"

if ($Uninstall) {
    if (Test-Path -LiteralPath $TargetDir) {
        Remove-ExtensionTarget -PathToRemove $TargetDir
        Write-Host "[OK] Removed sideloaded extension from $TargetDir" -ForegroundColor Green
    } else {
        Write-Host "[OK] Extension was not installed at $TargetDir" -ForegroundColor Yellow
    }
    Write-Host "Note: HKCU CSXS PlayerDebugMode keys were left unchanged to avoid affecting other local extensions."
    exit 0
}

if (-not (Test-Path -LiteralPath $SourceDir)) {
    throw "Source extension directory not found: $SourceDir"
}

if (-not (Test-Path -LiteralPath $CepExtensionsRoot)) {
    New-Item -ItemType Directory -Path $CepExtensionsRoot -Force | Out-Null
}

if (Test-Path -LiteralPath $TargetDir) {
    if (-not $Force) {
        throw "Target already exists: $TargetDir. Re-run with -Force to replace or -Uninstall to remove."
    }
    Remove-ExtensionTarget -PathToRemove $TargetDir
    Write-Host "[OK] Replaced existing target at $TargetDir" -ForegroundColor Yellow
}

if ($Mode -eq "Junction") {
    New-Item -ItemType Junction -Path $TargetDir -Target $SourceDir | Out-Null
    Write-Host "[OK] Created Junction: $TargetDir -> $SourceDir" -ForegroundColor Green
} else {
    Copy-Item -LiteralPath $SourceDir -Destination $TargetDir -Recurse -Force
    Write-Host "[OK] Copied extension files to: $TargetDir" -ForegroundColor Green
}

# Enable unsigned local CEP extensions for CSXS.6 through CSXS.12 (Photoshop CC 2015-2025+)
for ($ver = $CsxsMin; $ver -le $CsxsMax; $ver++) {
    $regPath = "HKCU:\Software\Adobe\CSXS.$ver"
    if (-not (Test-Path -LiteralPath $regPath)) {
        New-Item -Path $regPath -Force | Out-Null
    }
    Set-ItemProperty -Path $regPath -Name "PlayerDebugMode" -Value "1" -Type String
    Write-Host "[OK] Enabled PlayerDebugMode=1 at $regPath" -ForegroundColor Green
}

Write-Host ""
Write-Host "Restart Adobe Photoshop, then open: Window -> Extensions -> Qwen Image" -ForegroundColor Cyan
