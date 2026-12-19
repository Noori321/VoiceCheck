$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $taskRoot
$releasePython = Join-Path $taskRoot '.venv-release/Scripts/python.exe'
if (!(Test-Path -LiteralPath $releasePython)) {
    & (Join-Path $taskRoot '.venv-gpu/Scripts/python.exe') -m venv (Join-Path $taskRoot '.venv-release')
    if ($LASTEXITCODE -ne 0) { throw 'Could not create isolated release environment.' }
}
& $releasePython -m pip --disable-pip-version-check install torch==2.7.1 torchaudio==2.7.1 --index-url https://download.pytorch.org/whl/cpu
if ($LASTEXITCODE -ne 0) { throw 'CPU PyTorch installation failed.' }
& $releasePython -m pip --disable-pip-version-check install -r requirements-release.txt
if ($LASTEXITCODE -ne 0) { throw 'Application dependency installation failed.' }
& $releasePython -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Release dependencies are inconsistent.' }
