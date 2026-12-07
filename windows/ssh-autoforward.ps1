<#
.SYNOPSIS
  Use a remote server like WSL: every TCP port that starts listening on it shows up on this PC's
  localhost, and disappears when the listener stops (what VS Code Remote-SSH does, without VS Code).

.DESCRIPTION
  One ssh connection streams `ss -ltn` from the server every few seconds; for each new port it
  starts `ssh -N -L port:localhost:port`, and kills the forward when the port goes away.
  Win32-OpenSSH has no ControlMaster, hence one small ssh process per port.
  Needs key/agent auth (BatchMode), since the forwards run unattended. Works in pwsh 7 and PS 5.1.

.EXAMPLE
  .\ssh-autoforward.ps1 myserver
  .\ssh-autoforward.ps1 myserver -Exclude 5432,6379 -MinPort 3000
  # at logon: Task Scheduler -> pwsh -WindowStyle Hidden -File <this> myserver
#>
param(
  [Parameter(Mandatory, Position = 0)][string]$Server,   # ssh alias or user@host
  [int]$Interval = 3,                                    # seconds between server polls
  [int]$MinPort = 1024,                                  # ignore system ports (22, 80, ...)
  [int[]]$Exclude = @(9333),                             # remote ports never to forward (9333 = browser-use -R tunnel)
  [int[]]$Only = @()                                     # if set, forward only these
)

$ErrorActionPreference = 'Stop'
$sshOpts = @('-o', 'BatchMode=yes', '-o', 'ServerAliveInterval=15', '-o', 'ServerAliveCountMax=3',
  '-o', 'ExitOnForwardFailure=yes')
$forwards = @{}      # port -> Process
$skipped = @{}       # port -> $true (local port busy, warned once)

function Log($m) { Write-Host ("{0:HH:mm:ss} {1}" -f (Get-Date), $m) }

function Stop-Forward([int]$port) {
  $p = $forwards[$port]
  if ($p -and -not $p.HasExited) { $p.Kill() }
  $forwards.Remove($port)
}

function Test-LocalFree([int]$port) {
  try {
    $l = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, $port)
    $l.Start(); $l.Stop(); return $true
  } catch { return $false }
}

function Sync-Forwards([int[]]$remote) {
  foreach ($port in @($forwards.Keys)) {
    if ($remote -notcontains $port -or $forwards[$port].HasExited) {
      Stop-Forward $port; $skipped.Remove($port); Log "- :$port"
    }
  }
  foreach ($port in $remote) {
    if ($forwards.ContainsKey($port)) { continue }
    if (-not (Test-LocalFree $port)) {
      if (-not $skipped[$port]) { Log "! :$port busy on this PC, skipped"; $skipped[$port] = $true }
      continue
    }
    $sshArgs = $sshOpts + @('-N', '-L', "${port}:localhost:${port}", $Server)
    $forwards[$port] = Start-Process ssh -ArgumentList $sshArgs -WindowStyle Hidden -PassThru
    Log "+ :$port -> http://localhost:$port"
  }
}

# Remote loop prints one `ss` snapshot per tick, ended by a marker line.
$poll = "while :; do ss -ltnH 2>/dev/null; echo '--'; sleep $Interval; done"

try {
  while ($true) {
    Log "connecting to $Server"
    $ports = [Collections.Generic.HashSet[int]]::new()
    & ssh @sshOpts $Server $poll | ForEach-Object {
      if ($_ -eq '--') {
        $want = @($ports | Where-Object {
            $_ -ge $MinPort -and $Exclude -notcontains $_ -and ($Only.Count -eq 0 -or $Only -contains $_)
          })
        Sync-Forwards $want
        $ports.Clear()
      } elseif ($_ -match '^\S+\s+\d+\s+\d+\s+(\S+):(\d+)\s') {   # State Recv-Q Send-Q Local:Port
        # only loopback/wildcard listeners (a port bound to a specific LAN IP is not "localhost")
        $addr = $Matches[1]; $lport = [int]$Matches[2]   # the next -match would overwrite $Matches
        if ($addr -match '^(127\.0\.0\.1|0\.0\.0\.0|\*|\[::\]|\[::1\])$') { [void]$ports.Add($lport) }
      }
    }
    Log "connection lost (exit $LASTEXITCODE), retrying in 5s"
    foreach ($port in @($forwards.Keys)) { Stop-Forward $port }
    Start-Sleep 5
  }
} finally {
  foreach ($port in @($forwards.Keys)) { Stop-Forward $port }
}
