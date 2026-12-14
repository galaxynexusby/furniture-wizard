<#
.SYNOPSIS
  Installs the bundled OpenCutList (.rbz) extension into SketchUp Plugins.
.DESCRIPTION
  Extracts the latest ladb_opencutlist-*.rbz in tools\extensions\ into
  %APPDATA%\SketchUp\SketchUp <Year>\SketchUp\Plugins.
  When -SketchUpYear is omitted, installs into all detected SketchUp profile folders.
  Restart SketchUp after running this script so Extensions -> OpenCutList appears.
#>
param(
    [string]$SketchUpYear = '',
    [string]$RbzPath = '',
    [switch]$AllowMissingProfile
)

$ErrorActionPreference = "Stop"

if (-not $RbzPath) {
    $candidates = @(
        Get-ChildItem -LiteralPath $PSScriptRoot -Filter "ladb_opencutlist-*.rbz" -File -ErrorAction SilentlyContinue |
        Sort-Object {
            if ($_.BaseName -match 'ladb_opencutlist-(\d+(?:\.\d+)*)') {
                [version]$Matches[1]
            } else {
                [version]'0.0'
            }
        } -Descending
    )
    if ($candidates.Count -eq 0) {
        throw "No ladb_opencutlist-*.rbz archive found in $PSScriptRoot"
    }
    $RbzPath = $candidates[0].FullName
}

if (-not (Test-Path -LiteralPath $RbzPath)) {
    throw "OpenCutList RBZ not found at $RbzPath"
}

$suBase = Join-Path $env:APPDATA "SketchUp"
$suDirs = @(Get-ChildItem -Path $suBase -Directory -Filter "SketchUp *" -ErrorAction SilentlyContinue | Sort-Object Name -Descending)
if ($SketchUpYear) {
    $suDirs = @($suDirs | Where-Object { $_.Name -match "\b$([regex]::Escape($SketchUpYear))\b" })
}

if ($suDirs.Count -eq 0) {
    $msg = "No SketchUp profile folder found under $suBase" + ($(if ($SketchUpYear) { " for year $SketchUpYear" } else { "" })) + ". Launch SketchUp once, then re-run this script."
    if ($AllowMissingProfile) {
        Write-Warning $msg
        return
    }
    throw $msg
}

Add-Type -AssemblyName System.IO.Compression.FileSystem
foreach ($suDir in $suDirs) {
    $pluginsDir = Join-Path $suDir.FullName "SketchUp\Plugins"
    New-Item -ItemType Directory -Force -Path $pluginsDir | Out-Null

    $zip = [System.IO.Compression.ZipFile]::OpenRead($RbzPath)
    try {
        foreach ($entry in $zip.Entries) {
            $rel = $entry.FullName -replace '/', '\'
            $dest = Join-Path $pluginsDir $rel
            if ($entry.FullName.EndsWith('/') -or [string]::IsNullOrEmpty($entry.Name)) {
                New-Item -ItemType Directory -Force -Path $dest | Out-Null
            } else {
                New-Item -ItemType Directory -Force -Path (Split-Path $dest -Parent) | Out-Null
                [System.IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $dest, $true)
            }
        }
    } finally {
        $zip.Dispose()
    }

    $entryRb = Join-Path $pluginsDir "ladb_opencutlist.rb"
    if (-not (Test-Path -LiteralPath $entryRb)) {
        throw "Installation verification failed: $entryRb not found."
    }

    Write-Host "OpenCutList ($(Split-Path $RbzPath -Leaf)) installed to $pluginsDir" -ForegroundColor Green
}

Write-Host "Restart SketchUp to activate Extensions -> OpenCutList." -ForegroundColor Cyan
