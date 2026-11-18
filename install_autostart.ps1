# Registers the TorRotate logon task for the computer and user running it.
# Run through install_autostart.bat. Safe to run again (it replaces the task).
$ErrorActionPreference = 'Stop'
$dir = $PSScriptRoot
$interval = 150  # seconds between rotations

$pythonw = (Get-Command pythonw.exe -ErrorAction SilentlyContinue).Source
if (-not $pythonw) {
    throw 'pythonw.exe not found. Install Python 3.9+ from python.org and tick "Add python.exe to PATH", then run this again.'
}

Write-Host 'Installing Python libraries (stem, requests[socks])...'
& python -m pip install -q -r (Join-Path $dir 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'pip install failed.' }

# Fill the template with this computer's paths and the current user.
$user = "$env:USERDOMAIN\$env:USERNAME"
$xml = (Get-Content -Path (Join-Path $dir 'tor_rotate_task.template.xml') -Raw) `
    -replace '__USER__', $user `
    -replace '__PYTHONW__', $pythonw `
    -replace '__DIR__', $dir `
    -replace '__INTERVAL__', $interval

$tmp = Join-Path $env:TEMP 'TorRotate_task.xml'
Set-Content -Path $tmp -Value $xml -Encoding Unicode  # Task Scheduler wants UTF-16

schtasks /End /TN TorRotate 2>$null | Out-Null  # stop an older copy, if one runs
schtasks /Create /TN TorRotate /XML $tmp /F | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Could not create the scheduled task.' }
Remove-Item $tmp -ErrorAction SilentlyContinue

schtasks /Run /TN TorRotate | Out-Null
Write-Host ''
Write-Host "Installed. TorRotate starts at each logon and waits for Tor Browser."
Write-Host "Rotations every $interval seconds. Log: $(Join-Path $dir 'rotate.log')"
