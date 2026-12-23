# Finds a usable Python (3.10+ with tkinter). If there is none, asks, then installs the official
# python.org build for this user only. The path found is written to %LOCALAPPDATA%\Whip\python.txt.
#   -Check : only look; exit 1 if nothing usable (never installs)
#   -Machine : only a Python under Program Files counts (needed to start Whip with admin rights); installs for all users
#   -Yes     : do not ask (the setup program already did, with its checkbox)
param([switch]$Check, [switch]$Machine, [switch]$Yes)
$ErrorActionPreference = 'Stop'
$ver = '3.13.17'
$data = Join-Path $env:LOCALAPPDATA 'Whip'
$note = Join-Path $data 'python.txt'

function Test-Python($exe) {
    if (-not $exe -or -not (Test-Path $exe)) { return $null }
    if ($Machine -and -not $exe.StartsWith([Environment]::GetFolderPath('ProgramFiles') + '\', [StringComparison]::OrdinalIgnoreCase)) { return $null }
    try {
        $out = & $exe -c "import sys, tkinter; sys.version_info >= (3, 10) or sys.exit(1); print(sys.executable)" 2>$null
        if ($LASTEXITCODE -eq 0 -and $out) { return "$out".Trim() }
    } catch {}
    return $null
}

function Find-Python {
    $list = @()
    if (Test-Path $note) { $list += (Get-Content $note -TotalCount 1 -Encoding UTF8) }
    foreach ($root in 'HKCU:\Software\Python\PythonCore', 'HKLM:\Software\Python\PythonCore') {
        Get-ChildItem $root -ErrorAction SilentlyContinue | Sort-Object PSChildName -Descending | ForEach-Object {
            $p = Get-ItemProperty (Join-Path $_.PSPath 'InstallPath') -ErrorAction SilentlyContinue
            if ($p.ExecutablePath) { $list += $p.ExecutablePath }
        }
    }
    $list += (Get-Command python.exe -All -ErrorAction SilentlyContinue | ForEach-Object Source)
    foreach ($c in $list) {
        $ok = Test-Python $c
        if ($ok) { return $ok }
    }
    return $null
}

function Save-Path($exe) {
    New-Item -ItemType Directory -Force $data | Out-Null
    [IO.File]::WriteAllText($note, $exe, (New-Object Text.UTF8Encoding $false))
}

$py = Find-Python
if ($py) { Save-Path $py; exit 0 }
if ($Check) { exit 1 }

Add-Type -AssemblyName System.Windows.Forms
$msg = "Whip을 실행하려면 Python이 필요해요.`n`npython.org의 공식 설치 파일(약 29MB)을 받아 내 계정에만 설치할까요?`n(관리자 권한은 필요 없어요)"
if ($Machine) { $msg = "관리자 권한 자동 실행에는 Program Files에 설치한 Python이 필요해요.`n`npython.org의 공식 설치 파일(약 29MB)을 모든 사용자용으로 설치할까요? (관리자 확인 창이 떠요)`n`n'아니요'를 누르면 일반 권한으로 자동 실행해요." }
if (-not $Yes -and [System.Windows.Forms.MessageBox]::Show($msg, 'Whip', 'YesNo', 'Question') -ne 'Yes') { exit 1 }

try {
    $arch = 'amd64'
    if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64') { $arch = 'arm64' }
    $url = "https://www.python.org/ftp/python/$ver/python-$ver-$arch.exe"
    $dir = [IO.Path]::GetTempPath()
    # run by the setup program with admin rights: keep the file where normal programs cannot swap it before it runs
    if ($Yes) { $dir = $PSScriptRoot }
    $file = Join-Path $dir "whip-python-$ver-$arch.exe"
    Write-Host "Python $ver 내려받는 중... (약 29MB)"
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $ProgressPreference = 'SilentlyContinue'
    Invoke-WebRequest -UseBasicParsing $url -OutFile $file
    $sig = Get-AuthenticodeSignature $file
    if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'Python Software Foundation') {
        Remove-Item $file -Force
        throw "설치 파일의 서명을 확인할 수 없어요"
    }
    Write-Host "설치 중..."
    $scope = 'InstallAllUsers=0'; $onPath = 'PrependPath=1'
    if ($Machine) { $scope = 'InstallAllUsers=1'; $onPath = 'PrependPath=0' }
    $p = Start-Process $file -ArgumentList '/passive', $scope, $onPath, 'Include_tcltk=1', 'Include_test=0' -Wait -PassThru
    Remove-Item $file -Force -ErrorAction SilentlyContinue
    if ($p.ExitCode -notin 0, 3010) { throw "설치가 끝나지 않았어요 (코드 $($p.ExitCode))" }
    $py = Find-Python
    if (-not $py) { throw "설치한 Python을 찾지 못했어요" }
    Save-Path $py
    exit 0
} catch {
    [System.Windows.Forms.MessageBox]::Show("Python 설치에 실패했어요.`n$($_.Exception.Message)`n`npython.org에서 직접 설치한 뒤 다시 실행해 주세요.", 'Whip', 'OK', 'Error') | Out-Null
    exit 1
}
