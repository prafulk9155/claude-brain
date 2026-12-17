<#
  Claude Brain installer (Windows, current user only).

    .\install.ps1                 install (or update) everything
    .\install.ps1 -DryRun         show what would change, change nothing
    .\install.ps1 -Sync           also import your existing Claude transcripts now
    .\install.ps1 -Only claude,antigravity   only these tools (claude, antigravity, codex, windsurf)
    .\install.ps1 -NoPath         do not touch your PATH (no `brain` command)
    .\install.ps1 -NoApp          do not add the Claude Brain app to the Start menu / Desktop
    .\install.ps1 -Uninstall      remove hooks, rules and PATH entry (your notes stay)

  Needs Python 3.8+ on PATH. Safe to run again; changed files are backed up as <name>.brain-backup.
#>
[CmdletBinding()]
param(
  [switch]$DryRun, [switch]$Sync, [switch]$NoPath, [switch]$NoApp, [switch]$Uninstall,
  [string[]]$Only = @(), [string]$HomeDir = ''
)
$ErrorActionPreference = 'Stop'
$Brain = $PSScriptRoot
$BinDir = Join-Path $Brain 'tools\bin'

# Python (the real one, not the Microsoft Store stub)
$py = $null
foreach ($c in 'python', 'py') {
  $cmd = Get-Command $c -ErrorAction SilentlyContinue
  if (-not $cmd) { continue }
  try {
    $v = & $cmd.Source -c "import sys; print(sys.version_info[0]*100+sys.version_info[1])" 2>$null
    if ($LASTEXITCODE -eq 0 -and [int]$v -ge 308) { $py = $cmd.Source; break }
  } catch { }
}
if (-not $py) {
  Write-Host 'Python 3.8+ was not found. Install it first:  winget install Python.Python.3.12' -ForegroundColor Red
  Write-Host 'Then open a NEW terminal and run this installer again.'
  exit 1
}

$args2 = @((Join-Path $Brain 'tools\install.py'))
if ($DryRun) { $args2 += '--dry-run' }
if ($Uninstall) { $args2 += '--uninstall' }
if ($NoApp) { $args2 += '--no-app' }
if ($Only.Count) { $args2 += @('--only', ($Only -join ',')) }
if ($HomeDir) { $args2 += @('--home', $HomeDir) }
& $py @args2
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

# PATH: `brain` command (user scope, no admin needed)
if (-not $NoPath -and -not $HomeDir) {
  $cur = [Environment]::GetEnvironmentVariable('Path', 'User')
  $parts = @($cur -split ';' | Where-Object { $_ })
  # drop stale entries from an older install location of this same tool
  $keep = @($parts | Where-Object { $_ -ne $BinDir -and -not (Test-Path (Join-Path $_ 'brain.cmd')) })
  if ($Uninstall) { $new = $keep }
  else { $new = $keep + $BinDir }
  if (($new -join ';') -ne ($parts -join ';')) {
    if ($DryRun) { Write-Host "  PATH       would $(if ($Uninstall) {'remove'} else {'add'}) $BinDir" }
    else {
      [Environment]::SetEnvironmentVariable('Path', ($new -join ';'), 'User')
      Write-Host "  PATH       $(if ($Uninstall) {'removed'} else {'added'}) $BinDir  (open a NEW terminal)"
    }
  } else { Write-Host '  ok         PATH already up to date' }
}

if ($Sync -and -not $Uninstall -and -not $DryRun) {
  Write-Host 'Importing existing Claude sessions...'
  & $py (Join-Path $Brain 'tools\brain_save.py') backfill
}
if (-not $Uninstall -and -not $DryRun) {
  Write-Host "`nNext: open a NEW terminal, start Claude Code in any project, and try:  /brain status"
  Write-Host 'Tell Claude: "update my brain profile" to fill in profile\me.md. Run `brain` for all commands.'
}
