# 启动《反诈方舟》后端 API（Windows）
# 用法示例：
#   pwsh -File scripts/start_backend.ps1                      # 本地开发：0.0.0.0:8000
#   pwsh -File scripts/start_backend.ps1 -Reload              # 开发热重载
#   pwsh -File scripts/start_backend.ps1 -AppEnv production -TrustProxyHeaders
param(
    [string]$ListenHost = "0.0.0.0",
    [int]$Port = 8000,
    [ValidateSet("development", "production")]
    [string]$AppEnv = "development",
    [switch]$TrustProxyHeaders,
    [switch]$Reload,
    [string]$CorsOrigins = ""
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$app = Join-Path $root "theater-module\anti-fraud-game"
$py = Join-Path $app ".venv\Scripts\python.exe"

if (-not (Test-Path $py)) {
    throw "未找到虚拟环境，请先运行：pwsh -File scripts/setup_backend.ps1"
}
if ($CorsOrigins) { $env:CORS_ORIGINS = $CorsOrigins }
$env:APP_ENV = $AppEnv
if ($TrustProxyHeaders) { $env:TRUST_PROXY_HEADERS = "1" }

Write-Host "[start] APP_ENV=$AppEnv listen=$ListenHost`:$Port"
Write-Host "[start] 健康检查：http://127.0.0.1:$Port/api/health"

$uvicornArgs = @("-m", "uvicorn", "api:app", "--host", $ListenHost, "--port", "$Port")
if ($Reload) { $uvicornArgs += "--reload" }

Push-Location $app
try {
    & $py @uvicornArgs
} finally {
    Pop-Location
}
