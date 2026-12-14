<#
.SYNOPSIS
  One-click Windows setup for the portable Furniture Wizard + SketchUp + OpenCutList kit.

.DESCRIPTION
  Works both from the unpacked archive root (next to SketchUp\ and adai-sketchup\)
  and from inside <workspace>\tools\setup_new_pc.ps1.
  1. Locates Node.js >= 18 and a real Python >= 3.10 (skipping WindowsApps alias stubs).
  2. Installs/verifies the adai-sketchup Antigravity plugin, su_mcp.rbz bridge, Pillow and numpy.
  3. Installs Python packages from requirements.txt (openpyxl, PyYAML, pytest).
  4. Installs OpenCutList 7.1.0 into detected SketchUp profile Plugins folders.
  5. Runs the furniture_bom pytest suite to verify everything works out-of-the-box.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\setup_new_pc.ps1

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\setup_new_pc.ps1 -SketchUpYear 2022 -SketchUpExe "C:\Program Files\SketchUp\SketchUp 2022\SketchUp.exe"
#>
[CmdletBinding()]
param(
  [string]$WorkspaceDir = '',
  [string]$PluginDir = '',
  [string]$AdaiRepoUrl = 'https://github.com/galaxynexusby/adai-sketchup-skill-mcp.git',
  [string]$SketchUpExe = '',
  [string]$SketchUpYear = '',
  [switch]$UpdateAdai,
  [switch]$SkipAdai,
  [switch]$SkipPip,
  [switch]$SkipOpenCutList,
  [switch]$SkipTests
)

$ErrorActionPreference = 'Stop'

function Write-Step([string]$msg) { Write-Host "`n==> $msg" -ForegroundColor Cyan }
function Write-Ok([string]$msg)   { Write-Host "  [OK] $msg" -ForegroundColor Green }
function Write-Warn([string]$msg) { Write-Host "  [WARN] $msg" -ForegroundColor Yellow }

function Find-RealPython {
  $candidates = New-Object System.Collections.Generic.List[string]
  if ($env:SKETCHUP_PYTHON -and (Test-Path -LiteralPath $env:SKETCHUP_PYTHON)) { $candidates.Add($env:SKETCHUP_PYTHON) }
  if ($env:PIPCLAW_PYTHON -and (Test-Path -LiteralPath $env:PIPCLAW_PYTHON)) { $candidates.Add($env:PIPCLAW_PYTHON) }

  $pyLauncher = Get-Command py.exe -ErrorAction SilentlyContinue
  if ($pyLauncher) {
    try {
      $resolved = (& $pyLauncher.Source -3 -c "import sys; print(sys.executable)" 2>$null).Trim()
      if ($resolved -and (Test-Path -LiteralPath $resolved)) { $candidates.Add($resolved) }
    } catch {}
  }

  foreach ($cmd in @(Get-Command python.exe -All -ErrorAction SilentlyContinue)) {
    if ($cmd.Source -and ($cmd.Source -notlike '*\WindowsApps\*')) {
      $candidates.Add($cmd.Source)
    }
  }

  foreach ($dir in @(Get-ChildItem 'C:\Python3*', "$env:LOCALAPPDATA\Programs\Python\Python3*" -Directory -ErrorAction SilentlyContinue | Sort-Object Name -Descending)) {
    $exe = Join-Path $dir.FullName 'python.exe'
    if (Test-Path -LiteralPath $exe) { $candidates.Add($exe) }
  }

  foreach ($cand in ($candidates | Select-Object -Unique)) {
    try {
      $ver = (& $cand -c "import sys; print(f'{sys.version_info[0]}.{sys.version_info[1]}.{sys.version_info[2]}')" 2>$null).Trim()
      if ($ver -match '^(\d+)\.(\d+)\.') {
        if (([int]$Matches[1] -gt 3) -or (([int]$Matches[1] -eq 3) -and ([int]$Matches[2] -ge 10))) {
          return @{ Path = $cand; Version = $ver }
        }
      }
    } catch {}
  }
  return $null
}

# Resolve WorkspaceDir automatically if not supplied
if (-not $WorkspaceDir) {
  $parentDir = Split-Path $PSScriptRoot -Parent
  $candidates = @(
    (Join-Path $PSScriptRoot 'SketchUp'),
    $PSScriptRoot,
    $parentDir
  )
  foreach ($cand in $candidates) {
    if ($cand -and (Test-Path -LiteralPath (Join-Path $cand '.agents\skills\furniture-wizard\SKILL.md'))) {
      $WorkspaceDir = (Resolve-Path -LiteralPath $cand).Path
      break
    }
  }
}
if (-not $WorkspaceDir -or -not (Test-Path -LiteralPath (Join-Path $WorkspaceDir 'tools\furniture_bom'))) {
  throw "Could not locate SketchUp workspace directory. Pass -WorkspaceDir '<path>'."
}

# Resolve adai-sketchup source directory if not supplied
if (-not $PluginDir) {
  $wsParent = Split-Path $WorkspaceDir -Parent
  $pluginCandidates = @(
    (Join-Path $PSScriptRoot 'adai-sketchup'),
    (Join-Path $wsParent 'adai-sketchup'),
    (Join-Path $env:USERPROFILE '.gemini\config\plugins\adai-sketchup')
  )
  foreach ($pc in $pluginCandidates) {
    if ($pc -and (Test-Path -LiteralPath (Join-Path $pc 'plugin.json'))) {
      $PluginDir = (Resolve-Path -LiteralPath $pc).Path
      break
    }
  }
}

Write-Host 'Portable Furniture Kit Setup (Google Antigravity + SketchUp + OpenCutList)' -ForegroundColor White
Write-Host "Workspace: $WorkspaceDir"

Write-Step 'Checking Python (>= 3.10)'
$pyInfo = Find-RealPython
if (-not $pyInfo) {
  throw 'Python 3.10+ not found. Install Python 3.10+ from https://www.python.org/downloads/ and re-run.'
}
Write-Ok "Python $($pyInfo.Version) ($($pyInfo.Path))"

# 1. Setup adai-sketchup Antigravity plugin + MCP + SketchUp bridge
if (-not $SkipAdai) {
  Write-Step 'Setting up adai-sketchup plugin and SketchUp MCP bridge'
  $globalPluginDir = Join-Path $env:USERPROFILE '.gemini\config\plugins\adai-sketchup'
  if (-not $PluginDir) {
    $gitCmd = Get-Command git.exe -ErrorAction SilentlyContinue
    if ($gitCmd) {
      Write-Host "  adai-sketchup not found locally; cloning from $AdaiRepoUrl..."
      New-Item -ItemType Directory -Force -Path (Split-Path $globalPluginDir -Parent) | Out-Null
      & $gitCmd.Source clone $AdaiRepoUrl $globalPluginDir
      if ($LASTEXITCODE -ne 0) {
        throw "Failed to clone adai-sketchup from $AdaiRepoUrl"
      }
      $PluginDir = $globalPluginDir
    } else {
      Write-Warn "adai-sketchup plugin not found locally and git.exe is not in PATH."
      Write-Warn "Clone manually: git clone $AdaiRepoUrl `"$globalPluginDir`""
    }
  } elseif ($UpdateAdai -and (Test-Path -LiteralPath (Join-Path $PluginDir '.git'))) {
    $gitCmd = Get-Command git.exe -ErrorAction SilentlyContinue
    if ($gitCmd) {
      Write-Host "  Updating adai-sketchup via git pull..."
      & $gitCmd.Source -C $PluginDir pull --ff-only
      if ($LASTEXITCODE -ne 0) {
        throw "git pull failed in $PluginDir"
      }
    }
  }

  if ($PluginDir) {
    $setupScript = Join-Path $PluginDir 'scripts\setup-antigravity.ps1'
    if (-not (Test-Path -LiteralPath $setupScript)) {
      throw "Missing adai-sketchup installer: $setupScript"
    }
    $splat = @()
    if ($SketchUpExe)  { $splat += '-SketchUpExe', $SketchUpExe }
    if ($SketchUpYear) { $splat += '-SketchUpYear', $SketchUpYear }
    if ($SkipPip)      { $splat += '-SkipPip' }

    & powershell.exe -ExecutionPolicy Bypass -File $setupScript @splat
    if ($LASTEXITCODE -ne 0) {
      throw "adai-sketchup setup script exited with code $LASTEXITCODE."
    }
    Write-Ok 'adai-sketchup plugin and MCP bridge configured.'
  }
} else {
  Write-Warn 'Skipped adai-sketchup setup (-SkipAdai).'
}

# 2. Install furniture_bom Python dependencies
if (-not $SkipPip) {
  Write-Step 'Checking furniture_bom Python dependencies (openpyxl, PyYAML, pytest)'
  $reqPath = Join-Path $WorkspaceDir 'requirements.txt'
  if (-not (Test-Path -LiteralPath $reqPath)) {
    throw "Missing requirements.txt at $reqPath"
  }
  & $pyInfo.Path -c "import openpyxl, yaml, pytest" 2>$null
  if ($LASTEXITCODE -ne 0) {
    Write-Host "  Installing packages from $reqPath..."
    & $pyInfo.Path -m pip install -r $reqPath
    if ($LASTEXITCODE -ne 0) {
      throw "pip install -r $reqPath failed."
    }
  }
  & $pyInfo.Path -c "import openpyxl, yaml, pytest; print(openpyxl.__version__, yaml.__version__, pytest.__version__)" | Out-Null
  if ($LASTEXITCODE -ne 0) { throw 'Python dependency check failed after pip install.' }
  Write-Ok 'openpyxl, PyYAML, and pytest are ready.'
} else {
  Write-Warn 'Skipped Python requirements installation (-SkipPip).'
}

# 3. Install OpenCutList extension
if (-not $SkipOpenCutList) {
  Write-Step 'Installing OpenCutList 7.1.0 into SketchUp Plugins'
  $oclScript = Join-Path $WorkspaceDir 'tools\extensions\install_opencutlist.ps1'
  if (-not (Test-Path -LiteralPath $oclScript)) {
    throw "Missing OpenCutList installer: $oclScript"
  }
  $oclArgs = @('-AllowMissingProfile')
  if ($SketchUpYear) { $oclArgs += '-SketchUpYear', $SketchUpYear }
  & powershell.exe -ExecutionPolicy Bypass -File $oclScript @oclArgs
  if ($LASTEXITCODE -ne 0) {
    throw "OpenCutList installation exited with code $LASTEXITCODE."
  }
} else {
  Write-Warn 'Skipped OpenCutList installation (-SkipOpenCutList).'
}

# 4. Run pytest verification suite
if (-not $SkipTests) {
  Write-Step 'Running furniture_bom test suite'
  Push-Location -LiteralPath $WorkspaceDir
  try {
    & $pyInfo.Path -m pytest tools/furniture_bom/tests/ -v
    if ($LASTEXITCODE -ne 0) {
      throw "pytest exited with code $LASTEXITCODE."
    }
    Write-Ok 'All furniture_bom tests passed.'
  } finally {
    Pop-Location
  }
} else {
  Write-Warn 'Skipped tests (-SkipTests).'
}

Write-Host "`nPortable Furniture Kit is ready!" -ForegroundColor Green
Write-Host 'Next steps:' -ForegroundColor White
Write-Host "  1. Start (or restart) SketchUp."
Write-Host "  2. Open folder '$WorkspaceDir' as your Workspace in Google Antigravity."
Write-Host '  3. Attach a sketch image and ask: "Start furniture-wizard for this sketch".'
