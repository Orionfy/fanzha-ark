# 启动公网 HTTPS 隧道（Cloudflare 快速隧道，无需注册账号）
# 前置条件：后端已在 127.0.0.1:<Port> 运行（scripts/start_backend.ps1）。
# 用法：pwsh -File scripts/start_public_tunnel.ps1 [-Port 8000]
# 说明：
#   - 生成的 https://xxx.trycloudflare.com 为临时公网地址，进程停止/重启后会变化；
#   - 地址会写入 runtime/public_url.txt，并提示同步到 api-config.js 的 DEPLOYED_API_BASE；
#   - 若需长期稳定域名，请按 docs/DEPLOYMENT.md 的「永久部署」方案使用 Render 等平台。
param(
    [int]$Port = 8000,
    [string]$CloudflaredPath = "",
    [switch]$NoDownload
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$tools = Join-Path $root "runtime\tools"
$runtime = Join-Path $root "runtime"
New-Item -ItemType Directory -Force -Path $runtime | Out-Null

if (-not $CloudflaredPath) { $CloudflaredPath = Join-Path $tools "cloudflared.exe" }
if (-not (Test-Path $CloudflaredPath)) {
    if ($NoDownload) { throw "未找到 cloudflared：$CloudflaredPath" }
    New-Item -ItemType Directory -Force -Path $tools | Out-Null
    Write-Host "[tunnel] 下载 cloudflared（约 55MB，来自 GitHub Releases）..."
    Invoke-WebRequest -Uri "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe" -OutFile $CloudflaredPath -TimeoutSec 300
}

try {
    $health = Invoke-RestMethod "http://127.0.0.1:$Port/api/health" -TimeoutSec 5
    Write-Host "[tunnel] 后端在线：status=$($health.status) version=$($health.version)"
} catch {
    throw "后端未在 127.0.0.1:$Port 运行，请先执行：pwsh -File scripts/start_backend.ps1"
}

$log = Join-Path $runtime "cloudflared.log"
if (Test-Path $log) { Remove-Item $log -Force }
Write-Host "[tunnel] 启动 cloudflared ..."
$proc = Start-Process -FilePath $CloudflaredPath `
    -ArgumentList @("tunnel", "--url", "http://127.0.0.1:$Port", "--no-autoupdate", "--logfile", $log) `
    -WindowStyle Hidden -PassThru

$url = $null
for ($i = 0; $i -lt 80; $i++) {
    Start-Sleep -Milliseconds 1500
    if (Test-Path $log) {
        $match = Select-String -Path $log -Pattern "https://[a-z0-9-]+\.trycloudflare\.com" -ErrorAction SilentlyContinue |
            Select-Object -First 1
        if ($match) { $url = $match.Matches[0].Value; break }
    }
}
if (-not $url) {
    throw "未能解析公网地址（首次建立隧道可能需要 1-2 分钟）。请查看日志：$log；若 cloudflared 进程仍在可稍后重新运行本脚本。"
}

$url | Set-Content -Path (Join-Path $runtime "public_url.txt") -Encoding ASCII
Write-Host ""
Write-Host "================ 公网 HTTPS 地址（Cloudflare 快速隧道）================"
Write-Host "  $url"
Write-Host "  健康检查：$url/api/health"
Write-Host "  前端配置：把该地址填入 api-config.js 的 DEPLOYED_API_BASE（或页面加 ?api=$url 临时验证）"
Write-Host "  进程 PID：$($proc.Id)（停止：Stop-Process -Id $($proc.Id)）"
Write-Host "======================================================================"
