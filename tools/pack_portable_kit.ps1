<#
.SYNOPSIS
  Packages the portable Furniture Wizard + SketchUp + OpenCutList + adai-sketchup kit into a single ZIP archive.

.DESCRIPTION
  Builds a clean staging folder containing:
    - SketchUp/       (.agents/skills, tools/furniture_bom, tools/extensions, tv_stand_sketch, requirements.txt, pyproject.toml, README_SETUP.md)
    - adai-sketchup/  (Antigravity plugin + MCP server + su_mcp.rbz + setup-antigravity.ps1)
    - setup_new_pc.ps1 & README_SETUP.md at archive root
  Excludes .git, __pycache__, .pytest_cache, old experimental folders, and optionally dist/docs.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\tools\pack_portable_kit.ps1
#>
[CmdletBinding()]
param(
  [string]$OutputZip = '',
  [string]$PluginSource = (Join-Path $env:USERPROFILE '.gemini\config\plugins\adai-sketchup'),
  [switch]$IncludeDist,
  [switch]$IncludeAllSkills
)

$ErrorActionPreference = 'Stop'

$WorkspaceRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
if (-not $OutputZip) {
  $OutputZip = Join-Path (Split-Path $WorkspaceRoot -Parent) 'FurnitureSketchUpKit.zip'
}
$OutputZip = [IO.Path]::GetFullPath($OutputZip)

# Validate required workspace assets
$requiredPaths = @(
  '.agents\skills\furniture-wizard\SKILL.md',
  '.agents\skills\furniture-sketchup-bom\SKILL.md',
  'tools\furniture_bom\generate_production_pack.py',
  'tools\extensions\install_opencutlist.ps1',
  'tools\setup_new_pc.ps1',
  'tv_stand_sketch\model_spec.json',
  'tv_stand_sketch\production\verification_report.json',
  'requirements.txt',
  'pyproject.toml',
  'README_SETUP.md'
)
foreach ($rel in $requiredPaths) {
  $full = Join-Path $WorkspaceRoot $rel
  if (-not (Test-Path -LiteralPath $full)) {
    throw "Required workspace file missing: $full"
  }
}
$oclRbzFiles = @(Get-ChildItem -LiteralPath (Join-Path $WorkspaceRoot 'tools\extensions') -Filter 'ladb_opencutlist-*.rbz' -File -ErrorAction SilentlyContinue)
if ($oclRbzFiles.Count -eq 0) {
  throw "Required OpenCutList .rbz missing under tools\extensions\"
}
$oclRelEntry = 'SketchUp/tools/extensions/' + $oclRbzFiles[0].Name

if (-not (Test-Path -LiteralPath (Join-Path $PluginSource 'plugin.json'))) {
  throw "adai-sketchup plugin not found at: $PluginSource"
}

$stage = Join-Path $env:TEMP ("FurnitureSketchUpKit_stage_" + $PID + "_" + (Get-Random))
New-Item -ItemType Directory -Force -Path $stage | Out-Null

try {
  Write-Host "Staging clean workspace from $WorkspaceRoot..." -ForegroundColor Cyan
  $wsDst = Join-Path $stage 'SketchUp'
  New-Item -ItemType Directory -Force -Path $wsDst | Out-Null

  if ($IncludeAllSkills) {
    Copy-Item -LiteralPath (Join-Path $WorkspaceRoot '.agents') -Destination $wsDst -Recurse -Force
  } else {
    $skillsDst = Join-Path $wsDst '.agents\skills'
    New-Item -ItemType Directory -Force -Path $skillsDst | Out-Null
    foreach ($skillName in @('furniture-wizard', 'furniture-sketchup-bom')) {
      Copy-Item -LiteralPath (Join-Path $WorkspaceRoot ".agents\skills\$skillName") -Destination $skillsDst -Recurse -Force
    }
  }
  Copy-Item -LiteralPath (Join-Path $WorkspaceRoot 'tools') -Destination $wsDst -Recurse -Force
  Copy-Item -LiteralPath (Join-Path $WorkspaceRoot 'tv_stand_sketch') -Destination $wsDst -Recurse -Force

  foreach ($rootFile in @('requirements.txt', 'pyproject.toml', 'README.md', 'README_SETUP.md')) {
    if (Test-Path -LiteralPath (Join-Path $WorkspaceRoot $rootFile)) {
      Copy-Item -LiteralPath (Join-Path $WorkspaceRoot $rootFile) -Destination $wsDst -Force
    }
  }

  # Remove Python caches from workspace stage (avoid -Include with -LiteralPath due to PS 5.1 bug)
  Get-ChildItem -LiteralPath $wsDst -Recurse -Directory -Force -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -in @('__pycache__', '.pytest_cache') } |
    Remove-Item -Recurse -Force
  Get-ChildItem -LiteralPath $wsDst -Recurse -File -Force -ErrorAction SilentlyContinue |
    Where-Object { $_.Extension -in @('.pyc', '.pyo') } |
    Remove-Item -Force

  Write-Host "Staging adai-sketchup plugin from $PluginSource..." -ForegroundColor Cyan
  $pluginDst = Join-Path $stage 'adai-sketchup'
  New-Item -ItemType Directory -Force -Path $pluginDst | Out-Null

  $pluginItems = @('plugin.json', 'mcp_config.json', 'README.md', 'LICENSE', 'NOTICE', 'assets', 'mcp', 'skill', 'scripts')
  if ($IncludeDist) { $pluginItems += 'dist', 'docs' }

  foreach ($item in $pluginItems) {
    $src = Join-Path $PluginSource $item
    if (Test-Path -LiteralPath $src) {
      Copy-Item -LiteralPath $src -Destination $pluginDst -Recurse -Force
    }
  }
  Get-ChildItem -LiteralPath $pluginDst -Recurse -Directory -Force -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -in @('__pycache__', '.pytest_cache') } |
    Remove-Item -Recurse -Force

  # Place 1-click installer & setup guide at archive top level too
  Copy-Item -LiteralPath (Join-Path $WorkspaceRoot 'tools\setup_new_pc.ps1') -Destination (Join-Path $stage 'setup_new_pc.ps1') -Force
  Copy-Item -LiteralPath (Join-Path $WorkspaceRoot 'README_SETUP.md') -Destination (Join-Path $stage 'README_SETUP.md') -Force

  $outParent = Split-Path $OutputZip -Parent
  if ($outParent -and -not (Test-Path -LiteralPath $outParent)) {
    New-Item -ItemType Directory -Force -Path $outParent | Out-Null
  }
  if (Test-Path -LiteralPath $OutputZip) {
    Remove-Item -LiteralPath $OutputZip -Force
  }

  Write-Host "Compressing archive to $OutputZip..." -ForegroundColor Cyan
  Add-Type -AssemblyName System.IO.Compression.FileSystem
  [System.IO.Compression.ZipFile]::CreateFromDirectory(
    $stage,
    $OutputZip,
    [System.IO.Compression.CompressionLevel]::Optimal,
    $false
  )

  $verifyZip = [System.IO.Compression.ZipFile]::OpenRead($OutputZip)
  try {
    $entryMap = @{}
    foreach ($entry in $verifyZip.Entries) {
      $entryMap[($entry.FullName -replace '\\', '/')] = $entry.Length
    }
    $mustExist = @(
      'setup_new_pc.ps1',
      'README_SETUP.md',
      'adai-sketchup/plugin.json',
      'SketchUp/requirements.txt',
      'SketchUp/pyproject.toml',
      'SketchUp/.agents/skills/furniture-wizard/SKILL.md',
      'SketchUp/.agents/skills/furniture-wizard/references/interview-questions.md',
      'SketchUp/.agents/skills/furniture-sketchup-bom/SKILL.md',
      'SketchUp/.agents/skills/furniture-sketchup-bom/references/opencutlist-conventions.md',
      'SketchUp/tools/furniture_bom/catalog.py',
      $oclRelEntry,
      'SketchUp/tv_stand_sketch/model_spec.json'
    )
    foreach ($reqEntry in $mustExist) {
      if (-not $entryMap.ContainsKey($reqEntry) -or $entryMap[$reqEntry] -le 0) {
        throw "Archive integrity check failed: missing or empty entry '$reqEntry'"
      }
    }
  } finally {
    $verifyZip.Dispose()
  }

  $info = Get-Item -LiteralPath $OutputZip
  $sizeMb = [math]::Round($info.Length / 1MB, 2)
  Write-Host "[OK] Created and verified $OutputZip ($sizeMb MB, $($entryMap.Count) entries)" -ForegroundColor Green
} finally {
  if (Test-Path -LiteralPath $stage) {
    Remove-Item -LiteralPath $stage -Recurse -Force -ErrorAction SilentlyContinue
  }
}
