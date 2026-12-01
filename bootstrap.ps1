# One-shot entry point for a fresh Windows machine. Runs in Windows PowerShell 5.1:
#   irm https://raw.githubusercontent.com/dobraga/dotfiles/master/bootstrap.ps1 | iex
# Installs Git + PowerShell 7, clones the repo to ~/src/dotfiles, then runs install.ps1 under pwsh.
$ErrorActionPreference = 'Stop'
$Dest = if ($env:DOTFILES_DIR) { $env:DOTFILES_DIR } else { Join-Path $HOME 'src\dotfiles' }

function Install-IfMissing([string]$Id, [string]$Cmd) {
  if (Get-Command $Cmd -ErrorAction SilentlyContinue) { return }
  Write-Host "[+] Installing $Id..."
  winget install --id $Id --exact --silent --accept-package-agreements --accept-source-agreements --disable-interactivity
}
Install-IfMissing 'Git.Git' 'git'
Install-IfMissing 'Microsoft.PowerShell' 'pwsh'
$env:PATH = [Environment]::GetEnvironmentVariable('PATH', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('PATH', 'User')

if (-not (Test-Path (Join-Path $Dest '.git'))) {
  # autocrlf=false: keep the LF endings bash/python hooks need, even before .gitattributes applies
  git clone -c core.autocrlf=false https://github.com/dobraga/dotfiles.git $Dest
}
& pwsh -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Dest 'install.ps1') @args
