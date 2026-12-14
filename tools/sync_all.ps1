<#
.SYNOPSIS
  Synchronizes local furniture-wizard + adai-sketchup repos with GitHub and checks upstream updates.

.DESCRIPTION
  1. Safely fast-forwards galaxynexusby/furniture-wizard (ignoring untracked client project folders).
  2. Clones or fast-forwards %USERPROFILE%\.gemini\config\plugins\adai-sketchup from origin.
  3. Re-runs OpenCutList / pip / setup-antigravity ONLY when relevant pulled files changed (or -ForceSetup).
  4. Optionally checks upstream dependencies (OpenCutList, raspil-by, dowelcraft, adai-sketchup upstream)
     and lists any open upstream Pull Requests awaiting review on GitHub.
  5. Runs pytest to verify the local workspace passes all checks.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\tools\sync_all.ps1 -CheckUpstreams
#>
[CmdletBinding()]
param(
  [switch]$CheckUpstreams,
  [switch]$ApplyUpstreams,
  [switch]$Autostash,
  [switch]$ForceSetup,
  [switch]$SkipTests,
  [string]$LogFile = ''
)

$ErrorActionPreference = 'Stop'

function Write-Step([string]$msg) { Write-Host "`n==> $msg" -ForegroundColor Cyan }
function Write-Ok([string]$msg)   { Write-Host "  [OK] $msg" -ForegroundColor Green }
function Write-Warn([string]$msg) { Write-Host "  [WARN] $msg" -ForegroundColor Yellow }

function Find-RealPython {
  $candidates = New-Object System.Collections.Generic.List[string]
  if ($env:SKETCHUP_PYTHON -and (Test-Path -LiteralPath $env:SKETCHUP_PYTHON)) { $candidates.Add($env:SKETCHUP_PYTHON) }
  $pyLauncher = Get-Command py.exe -ErrorAction SilentlyContinue
  if ($pyLauncher) {
    try {
      $resolved = (& $pyLauncher.Source -3 -c "import sys; print(sys.executable)" 2>$null).Trim()
      if ($resolved -and (Test-Path -LiteralPath $resolved)) { $candidates.Add($resolved) }
    } catch {}
  }
  foreach ($cmd in @(Get-Command python.exe -All -ErrorAction SilentlyContinue)) {
    if ($cmd.Source -and ($cmd.Source -notlike '*\WindowsApps\*')) { $candidates.Add($cmd.Source) }
  }
  foreach ($dir in @(Get-ChildItem 'C:\Python3*', "$env:LOCALAPPDATA\Programs\Python\Python3*" -Directory -ErrorAction SilentlyContinue | Sort-Object Name -Descending)) {
    $exe = Join-Path $dir.FullName 'python.exe'
    if (Test-Path -LiteralPath $exe) { $candidates.Add($exe) }
  }
  foreach ($cand in ($candidates | Select-Object -Unique)) {
    try {
      $ver = (& $cand -c "import sys; print(f'{sys.version_info[0]}.{sys.version_info[1]}')" 2>$null).Trim()
      if ($ver -match '^(\d+)\.(\d+)$' -and (([int]$Matches[1] -gt 3) -or (([int]$Matches[1] -eq 3) -and ([int]$Matches[2] -ge 10)))) {
        return $cand
      }
    } catch {}
  }
  return $null
}

function Sync-GitRepo([string]$RepoPath, [string]$Label, [switch]$UseAutostash) {
  $before = (& git.exe -C $RepoPath rev-parse HEAD 2>$null).Trim()
  $dirtyTracked = @(& git.exe -C $RepoPath status --porcelain --untracked-files=no)
  if ($dirtyTracked.Count -gt 0 -and -not $UseAutostash) {
    Write-Warn "$Label has local modified tracked files; skipping git pull (pass -Autostash to stash/pull cleanly)."
    return @{ Before = $before; After = $before; ChangedFiles = @(); Pulled = $false }
  }

  & git.exe -C $RepoPath fetch origin --quiet
  if ($LASTEXITCODE -ne 0) { throw "git fetch failed in $Label" }

  if ($dirtyTracked.Count -gt 0 -and $UseAutostash) {
    & git.exe -C $RepoPath pull --rebase --autostash origin main
  } else {
    & git.exe -C $RepoPath pull --ff-only origin main
  }
  if ($LASTEXITCODE -ne 0) { throw "git pull failed in $Label" }

  $after = (& git.exe -C $RepoPath rev-parse HEAD 2>$null).Trim()
  $changed = @()
  if ($before -and $after -and ($before -ne $after)) {
    $changed = @(& git.exe -C $RepoPath diff --name-only "$before..$after")
    Write-Ok "$Label updated ($($before.Substring(0,7)) -> $($after.Substring(0,7)), $($changed.Count) files changed)."
  } else {
    Write-Ok "$Label is up to date ($($after.Substring(0,7)))."
  }
  return @{ Before = $before; After = $after; ChangedFiles = $changed; Pulled = ($before -ne $after) }
}

if ($LogFile) {
  $logParent = Split-Path $LogFile -Parent
  if ($logParent) { New-Item -ItemType Directory -Force -Path $logParent | Out-Null }
  Start-Transcript -Path $LogFile -Append | Out-Null
}

try {
  $WorkspaceRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
  $PluginDir = Join-Path $env:USERPROFILE '.gemini\config\plugins\adai-sketchup'
  $gitCmd = Get-Command git.exe -ErrorAction SilentlyContinue
  if (-not $gitCmd) { throw 'git.exe not found in PATH.' }
  $pyExe = Find-RealPython
  if (-not $pyExe) { throw 'Python 3.10+ not found.' }

  # 1. Pull furniture-wizard
  Write-Step "Syncing furniture-wizard ($WorkspaceRoot)"
  $fwSync = Sync-GitRepo -RepoPath $WorkspaceRoot -Label 'furniture-wizard' -UseAutostash:$Autostash

  # 2. Clone or pull adai-sketchup plugin
  Write-Step "Syncing adai-sketchup ($PluginDir)"
  $adaiSync = @{ Pulled = $false; ChangedFiles = @() }
  if (-not (Test-Path -LiteralPath (Join-Path $PluginDir '.git'))) {
    New-Item -ItemType Directory -Force -Path (Split-Path $PluginDir -Parent) | Out-Null
    & git.exe clone https://github.com/galaxynexusby/adai-sketchup-skill-mcp.git $PluginDir
    if ($LASTEXITCODE -ne 0) { throw 'Failed to clone adai-sketchup-skill-mcp.' }
    $adaiSync.Pulled = $true
  } else {
    $adaiSync = Sync-GitRepo -RepoPath $PluginDir -Label 'adai-sketchup' -UseAutostash:$Autostash
  }

  # 3. Apply installer updates only when relevant files changed (or -ForceSetup)
  $needReq = $ForceSetup -or ($fwSync.ChangedFiles -contains 'requirements.txt')
  $needOcl = $ForceSetup -or (@($fwSync.ChangedFiles | Where-Object { $_ -like 'tools/extensions/*' }).Count -gt 0)
  $needAdai = $ForceSetup -or $adaiSync.Pulled

  if ($needReq) {
    Write-Step 'Updating Python packages from requirements.txt'
    & $pyExe -m pip install -r (Join-Path $WorkspaceRoot 'requirements.txt')
    if ($LASTEXITCODE -ne 0) { throw 'pip install failed.' }
  }
  if ($needOcl) {
    Write-Step 'Updating OpenCutList extension in SketchUp'
    & powershell.exe -ExecutionPolicy Bypass -File (Join-Path $WorkspaceRoot 'tools\extensions\install_opencutlist.ps1') -AllowMissingProfile
    if ($LASTEXITCODE -ne 0) { throw 'OpenCutList install failed.' }
  }
  if ($needAdai) {
    Write-Step 'Re-applying adai-sketchup bridge setup'
    & powershell.exe -ExecutionPolicy Bypass -File (Join-Path $PluginDir 'scripts\setup-antigravity.ps1')
    if ($LASTEXITCODE -ne 0) { throw 'setup-antigravity.ps1 failed.' }
  }

  # 4. Optional local upstream check (works with private raspil-by too via gh CLI)
  if ($CheckUpstreams -or $ApplyUpstreams) {
    Write-Step 'Checking upstream repositories'
    Push-Location -LiteralPath $WorkspaceRoot
    try {
      $syncArgs = @('-m', 'tools.furniture_bom.sync_upstreams')
      if ($ApplyUpstreams) { $syncArgs += '--apply' }
      & $pyExe @syncArgs
      if ($LASTEXITCODE -ne 0) { throw 'sync_upstreams failed.' }
    } finally {
      Pop-Location
    }
  }

  # 5. Report open PRs awaiting review on GitHub (if gh CLI is authenticated)
  $ghCmd = Get-Command gh.exe -ErrorAction SilentlyContinue
  if ($ghCmd) {
    foreach ($repo in @('galaxynexusby/furniture-wizard', 'galaxynexusby/adai-sketchup-skill-mcp')) {
      $prs = (& $ghCmd.Source pr list --repo $repo --state open --json number,title,url 2>$null)
      if ($LASTEXITCODE -eq 0 -and $prs -and $prs.Trim() -ne '[]') {
        $parsed = $prs | ConvertFrom-Json
        foreach ($pr in $parsed) {
          Write-Warn "Open PR in $repo #$($pr.number): $($pr.title) -> $($pr.url)"
        }
      }
    }
  }

  # 6. Verify workspace tests
  if (-not $SkipTests) {
    Write-Step 'Running pytest verification'
    Push-Location -LiteralPath $WorkspaceRoot
    try {
      & $pyExe -m pytest -v
      if ($LASTEXITCODE -ne 0) { throw 'pytest failed.' }
      Write-Ok 'All workspace tests passed.'
    } finally {
      Pop-Location
    }
  }

  Write-Host "`nSync complete!" -ForegroundColor Green
} finally {
  if ($LogFile) { Stop-Transcript | Out-Null }
}
