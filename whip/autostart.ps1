# Run by the setup program (already with admin rights): a Python for all users if there is none, then the logon task.
$ErrorActionPreference = 'Stop'
$env:PSModulePath = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\Modules"   # not the user's own modules
& (Join-Path $PSScriptRoot 'ensure_python.ps1') -Machine -Yes
if ($LASTEXITCODE -ne 0) { exit 1 }
$py = (Get-Content (Join-Path $env:LOCALAPPDATA 'Whip\python.txt') -TotalCount 1 -Encoding UTF8).Trim()
# the note sits in a user folder: only run what is under Program Files
if (-not $py.StartsWith([Environment]::GetFolderPath('ProgramFiles') + '\', [StringComparison]::OrdinalIgnoreCase)) { exit 1 }
& $py -I (Join-Path $PSScriptRoot 'setup_task.py') install --auto
exit $LASTEXITCODE
