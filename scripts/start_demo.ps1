# 一键启动《反诈方舟》演示后端（Windows）
# 特性：环境/依赖/端口检查、PID 与日志落盘、等待健康检查、失败给出原因、重复启动保护。
# 用法示例：
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start_demo.ps1
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start_demo.ps1 -Port 8020 -DataDir runtime\demo-test\data
param(
    [int]$Port = 8000,
    [string]$ListenHost = "",
    [ValidateSet("", "development", "production")]
    [string]$AppEnv = "",
    [string]$DataDir = "",
    [switch]$Reload
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "demo_common.ps1")

try {
    $config = Get-DemoConfig -Port $Port -DataDir $DataDir -ListenHost $ListenHost
    if ($AppEnv) { $config.AppEnv = $AppEnv }
} catch {
    Write-DemoLine "FAIL" "读取演示配置失败：$($_.Exception.Message)"
    exit 3
}

Write-Host "================================================================"
Write-Host " 反诈方舟演示后端启动"
Write-Host " 端口=$($config.BackendPort)  环境=$($config.AppEnv)  代码=$($config.GitCommit)"
Write-Host " 数据=$($config.ResearchDb)"
Write-Host " 日志=$($config.BackendLog)"
Write-Host "================================================================"

Initialize-DemoDirs -Config $config

# 1) Python 环境与依赖
$pyInfo = Test-DemoPythonEnv -Config $config
if (-not $pyInfo.Ok) {
    Write-DemoLine "FAIL" "Python 环境检查未通过：$($pyInfo.Error)"
    Write-Host "        修复：先运行 scripts/setup_backend.ps1 安装依赖"
    exit 3
}
Write-DemoLine "OK" "Python 环境：$($pyInfo.Version)；$($pyInfo.Deps)"

# 2) 重复启动保护 / 端口占用检查（绝不结束非本脚本启动的进程）
$owner = Get-PortOwnerProcess -Port $config.BackendPort
$pidInfo = Get-DemoPidInfo -Config $config
if ($owner) {
    if (Test-DemoBackendCommandLine -ProcessId $owner.Pid -Port $config.BackendPort) {
        $health = Get-DemoHealth -Port $config.BackendPort -TimeoutSec 3
        if ($health) {
            if (-not $pidInfo) {
                $pidInfo = [pscustomobject]@{
                    pid = [int]$owner.Pid; listenerPid = [int]$owner.Pid; port = $config.BackendPort; appEnv = $config.AppEnv
                    dataDir = $config.DataDir; researchDb = $config.ResearchDb
                    logFile = $config.BackendLog; startedAt = ""; gitCommit = $config.GitCommit
                    note = "外部启动的同类后端，已登记 PID"
                }
                Save-DemoPidInfo -Config $config -Info $pidInfo
            }
            Write-DemoLine "WARN" "演示后端已在运行（PID=$($owner.Pid)），不会重复启动。"
            Write-Host "        健康检查：$($config.ApiBase)/api/health"
            exit 0
        }
        Write-DemoLine "FAIL" "端口 $($config.BackendPort) 被本项目的 uvicorn 进程占用（PID=$($owner.Pid)），但健康检查未通过。"
        Write-Host "        可能正在启动或已异常；请先运行 scripts/stop_demo.ps1 -Port $($config.BackendPort) 再启动。"
        exit 2
    }
    Write-DemoLine "FAIL" "端口 $($config.BackendPort) 已被其他程序占用（PID=$($owner.Pid)，$($owner.Name)），脚本不会启动，也不会终止该进程。"
    Write-Host "        处理：换端口（-Port 8020）或由用户自行确认后关闭占用进程。"
    exit 2
}

if ($pidInfo -and -not (Get-Process -Id ([int]$pidInfo.pid) -ErrorAction SilentlyContinue)) {
    Write-DemoLine "WARN" "清理上次遗留的 PID 记录（进程已不存在）。"
    Remove-DemoPidInfo -Config $config
    $pidInfo = $null
}

# 3) 数据目录初始化（不覆盖已有数据；首次可从历史演示库种子复制）
Initialize-DemoData -Config $config

# 4) 启动后端进程（子进程环境变量只影响本进程）
$env:APP_ENV = $config.AppEnv
$env:ARK_RESEARCH_DB = $config.ResearchDb
$env:ARK_RESEARCH_MODE = $config.ResearchMode
$env:CORS_ORIGINS = $config.CorsOrigins
$env:TRUST_PROXY_HEADERS = [string]$config.TrustProxyHeaders
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUNBUFFERED = "1"

if (Test-Path $config.BackendLog) { Remove-Item $config.BackendLog -Force -ErrorAction SilentlyContinue }
if (Test-Path $config.BackendErrLog) { Remove-Item $config.BackendErrLog -Force -ErrorAction SilentlyContinue }

$uvicornArgs = @("-m", "uvicorn", "api:app", "--host", $config.BackendHost, "--port", [string]$config.BackendPort, "--proxy-headers")
if ($Reload) { $uvicornArgs += "--reload" }

try {
    $process = Start-Process -FilePath $config.VenvPy -ArgumentList ($uvicornArgs -join " ") `
        -WorkingDirectory $config.AppDir `
        -RedirectStandardOutput $config.BackendLog -RedirectStandardError $config.BackendErrLog `
        -WindowStyle Hidden -PassThru
} catch {
    Write-DemoLine "FAIL" "启动后端进程失败：$($_.Exception.Message)"
    exit 1
}

$pidInfo = [pscustomobject]@{
    pid          = [int]$process.Id
    listenerPid  = 0
    port         = [int]$config.BackendPort
    host         = $config.BackendHost
    appEnv       = $config.AppEnv
    dataDir      = $config.DataDir
    researchDb   = $config.ResearchDb
    researchMode = $config.ResearchMode
    startedAt    = (Get-Date).ToString("o")
    gitCommit    = $config.GitCommit
    logFile      = $config.BackendLog
    errLog       = $config.BackendErrLog
    apiBase      = $config.ApiBase
    command      = ($config.VenvPy + " " + ($uvicornArgs -join " "))
}
Save-DemoPidInfo -Config $config -Info $pidInfo
Write-DemoLine "INFO" "已启动 uvicorn（PID=$($process.Id)），等待健康检查（最多 $($config.HealthTimeoutSec)s）..."

# 5) 等待健康检查
$health = Wait-DemoHealth -Port $config.BackendPort -TimeoutSec $config.HealthTimeoutSec -IntervalMs $config.HealthIntervalMs
if (-not $health) {
    Write-DemoLine "FAIL" "后端启动失败：健康检查超时（$($config.HealthTimeoutSec)s）。常见原因：端口不可用、依赖缺失、代码异常。"
    $logTail = Get-DemoLogTail -Path $config.BackendErrLog -Lines 15
    if ($logTail.Count -gt 0) {
        Write-Host "        ---- 错误日志（$($config.BackendErrLog)）----"
        $logTail | ForEach-Object { Write-Host "        $_" }
    }
    $outTail = Get-DemoLogTail -Path $config.BackendLog -Lines 10
    if ($outTail.Count -gt 0) {
        Write-Host "        ---- 运行日志（$($config.BackendLog)）----"
        $outTail | ForEach-Object { Write-Host "        $_" }
    }
    Stop-DemoProcessTree -ProcessId $process.Id -Port $config.BackendPort
    Remove-DemoPidInfo -Config $config
    exit 1
}

# 记录实际监听端口的进程 PID（venv 启动器与真实监听进程可能不同，便于 stop 精确清理）
$listener = Get-PortOwnerProcess -Port $config.BackendPort
if ($listener) {
    $pidInfo.listenerPid = [int]$listener.Pid
    Save-DemoPidInfo -Config $config -Info $pidInfo
}

Write-DemoLine "OK" "后端启动成功：status=$($health.status) env=$($health.env) version=$($health.version) uptime=$($health.uptime_seconds)s"
Write-Host ""
Write-Host "下一步："
Write-Host "  检查状态：powershell -File scripts/check_demo.ps1 -Port $($config.BackendPort)"
Write-Host "  运行验收：powershell -File scripts/run_demo_acceptance.ps1 -Port $($config.BackendPort)"
Write-Host "  停止服务：powershell -File scripts/stop_demo.ps1 -Port $($config.BackendPort)"
Write-Host "  公网隧道（可选，独立进程）：powershell -File scripts/start_public_tunnel.ps1 -Port $($config.BackendPort)"
exit 0
