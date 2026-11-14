$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
if (!(Test-Path '.venv\Scripts\python.exe')) { py -3.12 -m venv .venv; if($LASTEXITCODE -ne 0){throw 'Python 3.12 环境创建失败'} }
& .\.venv\Scripts\python.exe -m pip install -r requirements-web.txt
if($LASTEXITCODE -ne 0){throw 'Python 依赖安装失败'}
if (!(Test-Path 'dist/index.html')) {
    npm.cmd ci
    if($LASTEXITCODE -ne 0){throw '前端依赖安装失败'}
    npm.cmd run build
    if($LASTEXITCODE -ne 0){throw '前端构建失败'}
}
Write-Host '安装完成。双击 打开气象智核.bat。'
