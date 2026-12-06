# 创建后端虚拟环境并安装依赖（Windows）
# 用法：pwsh -File scripts/setup_backend.ps1 [-WithDev]
param(
    [string]$Python = "python",
    [switch]$WithDev
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$app = Join-Path $root "theater-module\anti-fraud-game"
$venvPy = Join-Path $app ".venv\Scripts\python.exe"

if (-not (Test-Path $venvPy)) {
    Write-Host "[setup] 创建虚拟环境：$app\.venv"
    & $Python -m venv (Join-Path $app ".venv")
} else {
    Write-Host "[setup] 复用已有虚拟环境：$app\.venv"
}

Write-Host "[setup] 升级 pip ..."
& $venvPy -m pip install --upgrade pip | Out-Null

$requirements = if ($WithDev) { "requirements-dev.txt" } else { "requirements.txt" }
Write-Host "[setup] 安装 $requirements ..."
& $venvPy -m pip install -r (Join-Path $app $requirements)
if ($LASTEXITCODE -ne 0) { throw "依赖安装失败" }

Write-Host ""
Write-Host "[setup] 完成。下一步："
Write-Host "  启动后端：pwsh -File scripts/start_backend.ps1"
Write-Host "  公网隧道：pwsh -File scripts/start_public_tunnel.ps1"
