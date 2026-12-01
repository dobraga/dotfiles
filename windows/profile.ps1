# PowerShell port of ../.zshrc. Dot-sourced by the $PROFILE stubs that install.ps1 writes,
# so it works in both PowerShell 7 (pwsh) and Windows PowerShell 5.1.
# Machine-local tweaks go in ~/.profile.local.ps1 (not versioned).

$DotfilesDir = Split-Path -Parent $PSScriptRoot
$env:STARSHIP_CONFIG = Join-Path $DotfilesDir 'starship.toml'
$env:PYTHONUTF8 = '1'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()

# --- PATH: same precedence as .zshrc (~/.local/bin first, then ~/.bun/bin, ~/bin) -------------
foreach ($p in @("$HOME\.cargo\bin", "$HOME\bin", "$HOME\.bun\bin", "$HOME\.local\bin")) {
  if ((Test-Path $p) -and (($env:PATH -split ';') -notcontains $p)) { $env:PATH = "$p;$env:PATH" }
}

# --- History + autosuggestions + highlighting (zsh-autosuggestions / -syntax-highlighting) ---
if (Get-Module -ListAvailable -Name PSReadLine) {
  Import-Module PSReadLine
  $psrl = @{ HistoryNoDuplicates = $true; MaximumHistoryCount = 10000; BellStyle = 'None' }
  if ((Get-Module PSReadLine).Version -ge [version]'2.1.0' -and -not [Console]::IsOutputRedirected) {
    $psrl.PredictionSource = 'History'          # grey inline suggestion, accept with RightArrow
  }
  Set-PSReadLineOption @psrl
  Set-PSReadLineKeyHandler -Key Tab -Function MenuComplete
  Set-PSReadLineKeyHandler -Key UpArrow -Function HistorySearchBackward
  Set-PSReadLineKeyHandler -Key DownArrow -Function HistorySearchForward
}

# --- Aliases (functions, since PowerShell aliases can't take arguments) -----------------------
# gc/gp/ls/cat are built-in aliases (Get-Content, Get-ItemProperty, ...): drop them first.
foreach ($a in 'gc', 'gp', 'ls', 'cat') {
  if (Test-Path "Alias:$a") { Remove-Item "Alias:$a" -Force }
}
function g { git @args }
function gp { git push @args }
function gc { git commit -m @args }
function gst { git status @args }
function m { make @args }
function d { docker @args }
function dc { docker compose @args }
if (Get-Command btm -ErrorAction Ignore) { function top { btm @args } }   # ytop is unmaintained
if (Get-Command bat -ErrorAction Ignore) { function cat { bat @args } } else { Set-Alias cat Get-Content }
if (Get-Command eza -ErrorAction Ignore) {
  function ls { eza --icons --git @args }
  function ll { eza -l --icons --git @args }
} else {
  Set-Alias ls Get-ChildItem
  function ll { Get-ChildItem -Force @args }
}
function .. { Set-Location .. }
function ... { Set-Location ..\.. }
# `cd..` and `cls` already exist in PowerShell.

# --- ~/.env -> environment (same as `set -a; source ~/.env`) ----------------------------------
$envFile = Join-Path $HOME '.env'
if (Test-Path $envFile) {
  foreach ($line in Get-Content $envFile) {
    if ($line -match '^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$') {
      $name = $Matches[1]; $value = $Matches[2]
      if ($value -match '^(["''])(.*)\1$') { $value = $Matches[2] }
      Set-Item -Path "Env:$name" -Value $value
    }
  }
  Remove-Variable line, name, value -ErrorAction Ignore
}

# --- Claude Code against other Anthropic-compatible providers ---------------------------------
# Env vars are set only for the child process and restored afterwards (like zsh `local -x`).
function Invoke-ClaudeWithEnv([hashtable]$Vars, [object[]]$ClaudeArgs) {
  $saved = @{}
  foreach ($k in $Vars.Keys) {
    $saved[$k] = [Environment]::GetEnvironmentVariable($k, 'Process')
    [Environment]::SetEnvironmentVariable($k, $Vars[$k], 'Process')
  }
  try {
    $exe = Get-Command claude -CommandType Application -ErrorAction Stop | Select-Object -First 1
    & $exe @ClaudeArgs
  } finally {
    foreach ($k in $saved.Keys) { [Environment]::SetEnvironmentVariable($k, $saved[$k], 'Process') }
  }
}

function Assert-ProviderKey([string]$Name) {
  if ([Environment]::GetEnvironmentVariable($Name)) { return $true }
  Write-Host "Error: $Name is not set. Export it or add it to your ~/.env file." -ForegroundColor Red
  return $false
}

function openrouter {
  if (-not (Assert-ProviderKey 'OPENROUTER_API_KEY')) { return }
  Invoke-ClaudeWithEnv @{
    ANTHROPIC_BASE_URL             = 'https://openrouter.ai/api'
    ANTHROPIC_AUTH_TOKEN           = $env:OPENROUTER_API_KEY
    ANTHROPIC_API_KEY              = ''
    CLAUDE_CODE_SUBAGENT_MODEL     = 'z-ai/glm-5.2'
    ANTHROPIC_DEFAULT_OPUS_MODEL   = 'z-ai/glm-5.2'
    ANTHROPIC_DEFAULT_SONNET_MODEL = 'minimax/minimax-m3'
    ANTHROPIC_DEFAULT_HAIKU_MODEL  = 'minimax/minimax-m3'
  } $args
}

function glm {
  if (-not (Assert-ProviderKey 'GLM_API_KEY')) { return }
  Invoke-ClaudeWithEnv @{
    ANTHROPIC_BASE_URL             = 'https://api.z.ai/api/anthropic'
    ANTHROPIC_AUTH_TOKEN           = $env:GLM_API_KEY
    ANTHROPIC_API_KEY              = ''
    API_TIMEOUT_MS                 = '3000000'
    ANTHROPIC_MODEL                = 'glm-5.2'
    ANTHROPIC_DEFAULT_OPUS_MODEL   = 'glm-5.2'
    ANTHROPIC_DEFAULT_SONNET_MODEL = 'glm-4.7'
    ANTHROPIC_DEFAULT_HAIKU_MODEL  = 'glm-4.7'
  } $args
}

function minimax {
  if (-not (Assert-ProviderKey 'MINIMAX_API_KEY')) { return }
  Invoke-ClaudeWithEnv @{
    ANTHROPIC_BASE_URL             = 'https://api.minimax.io/anthropic'
    ANTHROPIC_AUTH_TOKEN           = $env:MINIMAX_API_KEY
    ANTHROPIC_API_KEY              = ''
    API_TIMEOUT_MS                 = '3000000'
    ANTHROPIC_MODEL                = 'MiniMax-M2.7'
    ANTHROPIC_DEFAULT_OPUS_MODEL   = 'MiniMax-M2.7'
    ANTHROPIC_DEFAULT_SONNET_MODEL = 'MiniMax-M2.7'
    ANTHROPIC_DEFAULT_HAIKU_MODEL  = 'MiniMax-M2.7'
  } $args
}

# --- Node: fnm replaces nvm on Windows (auto-switches on cd when a .nvmrc/.node-version exists)
if (Get-Command fnm -ErrorAction Ignore) {
  fnm env --use-on-cd --shell powershell | Out-String | Invoke-Expression
}

# --- Local overrides, then the prompt ---------------------------------------------------------
$localProfile = Join-Path $HOME '.profile.local.ps1'
if (Test-Path $localProfile) { . $localProfile }

if (Get-Command starship -ErrorAction Ignore) {
  Invoke-Expression (& starship init powershell --print-full-init | Out-String)
}
