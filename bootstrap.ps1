<#
  One-command setup for Claude Brain on a new computer (Windows, current user). macOS / Linux: bootstrap.sh

    irm https://raw.githubusercontent.com/<you>/<repo>/main/bootstrap.ps1 | iex

  or, from a downloaded copy:   .\bootstrap.ps1 -RepoUrl <git-url>

  Clones the repo to ~\claude-brain (or pulls if it is already there), then runs install.ps1.
  Set $env:BRAIN_REPO to the git URL when piping from irm, or edit $DefaultRepo below.
#>
param(
  [string]$RepoUrl = $env:BRAIN_REPO,
  [string]$Dir = (Join-Path $HOME 'claude-brain'),
  [switch]$Sync
)
$ErrorActionPreference = 'Stop'
$DefaultRepo = ''   # <- put the repo's git URL here once it is pushed
if (-not $RepoUrl) { $RepoUrl = $DefaultRepo }

if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw 'Git is required: winget install Git.Git' }

if (Test-Path (Join-Path $Dir '.git')) {
  Write-Host "Updating $Dir ..."
  git -C $Dir pull --ff-only
} else {
  if (-not $RepoUrl) { throw 'No repo URL. Run: $env:BRAIN_REPO="<git-url>"; then this script again (or pass -RepoUrl).' }
  Write-Host "Cloning $RepoUrl into $Dir ..."
  git clone $RepoUrl $Dir
}
if ($LASTEXITCODE -ne 0) { throw 'git failed' }

$flags = @(); if ($Sync) { $flags += '-Sync' }
& (Join-Path $Dir 'install.ps1') @flags
