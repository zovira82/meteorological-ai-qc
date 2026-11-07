$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PIP_CACHE_DIR=Join-Path $PSScriptRoot 'cache\pip'
if(!(Test-Path '.venv\Scripts\python.exe')) { py -3.12 -m venv .venv; if($LASTEXITCODE -ne 0){throw '创建环境失败'} }
& .\.venv\Scripts\python.exe -m pip install -r requirements-web.txt
if($LASTEXITCODE -ne 0){throw '安装Python依赖失败'}
Write-Host '环境准备完成，双击 打开气检网页版.bat；原页面已直接集成事件与 AI 调查。'
