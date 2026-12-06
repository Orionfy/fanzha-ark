# 演示环境状态检查（Windows）
# 输出：Python 环境 / 后端进程 / 端口 / 健康检查 / 运行版本 / 数据目录与数据库 / 日志 / 四模块接口 / 隧道状态（独立于后端）
# 退出码：0=全部正常；1=后端在运行但部分模块或数据检查失败；2=后端未运行；3=环境/配置错误
# 用法：
#   powershell -File scripts/check_demo.ps1
#   powershell -File scripts/check_demo.ps1 -Port 8020 -AsJson > runtime\demo\check.json
#   powershell -File scripts/check_demo.ps1 -CheckPublic
param(
    [int]$Port = 8000,
    [switch]$AsJson,
    [switch]$CheckPublic
)

$ErrorActionPreference = "Continue"
. (Join-Path $PSScriptRoot "demo_common.ps1")

$exitCode = 0
$failures = @()
$result = [ordered]@{
    checkedAt   = (Get-Date).ToString("o")
    gitCommit   = ""
    config      = @{}
    python      = @{}
    backend     = @{}
    health      = @{}
    data        = @{}
    modules     = @()
    research    = @{}
    tunnel      = @{}
    failures    = @()
    ok          = $false
}

try {
    $config = Get-DemoConfig -Port $Port
} catch {
    $result.failures = @("读取配置失败：$($_.Exception.Message)")
    if ($AsJson) { $result | ConvertTo-Json -Depth 8 } else { Write-DemoLine "FAIL" $result.failures[0] }
    exit 3
}
$result.gitCommit = $config.GitCommit
$effectiveData = Get-EffectiveDataConfig -Config $config
$result.config = [ordered]@{
    backendPort = $config.BackendPort; backendHost = $config.BackendHost; apiBase = $config.ApiBase
    appEnv = $config.AppEnv; dataDir = $effectiveData.DataDir; researchDb = $effectiveData.ResearchDb
    researchMode = $config.ResearchMode; logDir = $config.LogDir; pidFile = $config.PidFile
    frontendUrl = $config.FrontendUrl; corsOrigins = $config.CorsOrigins
}

function Write-Section {
    param([string]$Title)
    Write-Host ""
    Write-Host "---- $Title ----"
}

# 1) Python 环境
$pyInfo = Test-DemoPythonEnv -Config $config
$result.python = [ordered]@{ ok = $pyInfo.Ok; version = $pyInfo.Version; venv = $config.VenvPy; deps = $pyInfo.Deps; error = $pyInfo.Error }
if (-not $pyInfo.Ok) {
    $exitCode = 3
    $failures += "Python 环境：$($pyInfo.Error)"
}

# 2) 后端进程 / 端口 / 健康检查
$pidInfo = Get-DemoPidInfo -Config $config
$owner = Get-PortOwnerProcess -Port $config.BackendPort
$health = Get-DemoHealth -Port $config.BackendPort -TimeoutSec 3
$result.backend = [ordered]@{
    pidRecord = if ($pidInfo) { $pidInfo.pid } else { $null }
    pidRecordMatches = if ($pidInfo) { Test-DemoBackendCommandLine -ProcessId ([int]$pidInfo.pid) -Port $config.BackendPort } else { $false }
    portOwnerPid = if ($owner) { $owner.Pid } else { $null }
    portOwnerName = if ($owner) { $owner.Name } else { $null }
    portInUse = [bool]$owner
    logFile = $config.BackendLog
    errLog = $config.BackendErrLog
}
$result.health = if ($health) {
    [ordered]@{ ok = ($health.status -eq "ok"); status = $health.status; service = $health.service; env = $health.env; version = $health.version; uptimeSeconds = $health.uptime_seconds; sessions = $health.sessions }
} else { [ordered]@{ ok = $false; error = "健康检查无响应" } }

$running = [bool]$health
if (-not $running) {
    $exitCode = 2
    $failures += "后端未运行或健康检查失败（$($config.ApiBase)/api/health）"
}

# 3) 四模块接口与知识库基本链路
$moduleChecks = @(
    @{ name = "闯关剧场-场景列表"; path = "/api/scenarios"; key = "scenarios"; expected = 9 },
    @{ name = "话术实战营-剧本列表"; path = "/api/battle/scenarios"; key = "scenarios"; expected = 5 },
    @{ name = "反诈海龟汤-谜题列表"; path = "/api/soup/puzzles"; key = "puzzles"; expected = 6 },
    @{ name = "反诈知识库-主题列表"; path = "/api/knowledge/topics"; key = "topics"; expected = 10 }
)
if ($running) {
    foreach ($check in $moduleChecks) {
        $response = Invoke-DemoHttp -Url ($config.ApiBase + $check.path) -TimeoutSec 10
        $count = 0
        $ok = $false
        if ($response.Ok -and $response.Data -and $response.Data.($check.key)) {
            $count = @($response.Data.($check.key)).Count
            $ok = ($count -eq $check.expected)
        }
        $detail = if ($response.Ok) { "HTTP 200，$count 条（期望 $($check.expected)）" } else { "请求失败：$($response.Error)（HTTP $($response.StatusCode)）" }
        $result.modules += [ordered]@{ name = $check.name; ok = $ok; detail = $detail; statusCode = $response.StatusCode }
        if (-not $ok) { $failures += "$($check.name)：$detail"; if ($exitCode -eq 0) { $exitCode = 1 } }
    }
    # 依赖就绪检查：数据库不可用时 /api/health/ready 返回 503（liveness 不能替代 readiness）
    $readyResponse = Invoke-DemoHttp -Url ($config.ApiBase + "/api/health/ready") -TimeoutSec 10
    $readyOk = [bool]($readyResponse.Ok -and $readyResponse.Data -and $readyResponse.Data.status -eq "ready")
    $readyDetail = if ($readyOk) { "HTTP 200，status=ready，research_db=$($readyResponse.Data.research_db)" } else { "HTTP $($readyResponse.StatusCode)：$($readyResponse.Error)$($readyResponse.Raw)" }
    $result.modules += [ordered]@{ name = "依赖就绪检查(/api/health/ready)"; ok = $readyOk; detail = $readyDetail; statusCode = $readyResponse.StatusCode }
    if (-not $readyOk) { $failures += "依赖就绪检查：$readyDetail"; if ($exitCode -eq 0) { $exitCode = 1 } }

    # 知识库抽题基本链路（不泄露答案）
    $quiz = Invoke-DemoHttp -Url ($config.ApiBase + "/api/knowledge/quiz?count=2") -TimeoutSec 10
    $quizOk = ($quiz.Ok -and @($quiz.Data.questions).Count -eq 2)
    $result.modules += [ordered]@{ name = "知识库-抽题"; ok = $quizOk; detail = if ($quizOk) { "HTTP 200，2 题，含 quiz_id=$([bool]$quiz.Data.quiz_id)" } else { "抽题失败：$($quiz.Error)" }; statusCode = $quiz.StatusCode }
    if (-not $quizOk) { $failures += "知识库抽题失败"; if ($exitCode -eq 0) { $exitCode = 1 } }

    # C 组研究数据接口（存在则检查；不存在则跳过，不代表后端失败）
    $notice = Invoke-DemoHttp -Url ($config.ApiBase + "/api/research/notice") -TimeoutSec 10
    if ($notice.Ok) {
        $exportCheck = Invoke-DemoHttp -Url ($config.ApiBase + "/api/research/export.csv?dataset_name=development") -TimeoutSec 10
        $exportNote = if ($exportCheck.StatusCode -eq 503) { "export 503（未配置导出令牌，符合公开演示预期）" } elseif ($exportCheck.StatusCode -eq 403) { "export 403（未授权，符合预期）" } else { "export HTTP $($exportCheck.StatusCode)" }
        $result.research = [ordered]@{ available = $true; version = $notice.Data.version; dataset = $notice.Data.dataset; export = $exportNote }
    } else {
        $result.research = [ordered]@{ available = $false; note = "研究接口未挂载（可能为纯 B 组后端），已跳过" }
    }
} else {
    $result.modules = @()
    $result.research = [ordered]@{ available = $false; note = "后端未运行，跳过" }
}

# 4) 数据目录 / SQLite 检查
$dbInfo = Get-DemoDbInfo -Config $config -DbPath $effectiveData.ResearchDb
$dataOk = [bool]($dbInfo -and $dbInfo.ok)
$result.data = [ordered]@{
    dir = $effectiveData.DataDir
    researchDb = $effectiveData.ResearchDb
    source = $effectiveData.Source
    exists = [bool](Test-Path $effectiveData.ResearchDb)
    sizeBytes = if (Test-Path $effectiveData.ResearchDb) { (Get-Item $effectiveData.ResearchDb).Length } else { 0 }
    integrity = if ($dbInfo) { $dbInfo.integrity } else { "" }
    tables = if ($dbInfo) { $dbInfo.tables } else { @() }
    rowCounts = if ($dbInfo) { $dbInfo.row_counts } else { $null }
    ok = $dataOk
}
if (-not $dataOk -and $running) {
    $failures += "研究数据库检查失败：$(if ($dbInfo) { $dbInfo.error } else { '无法读取' })"
    if ($exitCode -eq 0) { $exitCode = 1 }
}

# 5) 隧道状态（独立于后端，不参与后端可用性判定）
$tunnel = Get-DemoTunnelState
$result.tunnel = [ordered]@{ cloudflaredCount = $tunnel.CloudflaredCount; publicUrl = $tunnel.PublicUrl; publicUrlFile = $tunnel.PublicUrlFile; checkPublic = [bool]$CheckPublic }
if ($CheckPublic -and $tunnel.PublicUrl) {
    try {
        $handler = New-Object System.Net.Http.HttpClientHandler
        $handler.UseProxy = $false
        $client = New-Object System.Net.Http.HttpClient($handler)
        $client.Timeout = [TimeSpan]::FromSeconds(20)
        $response = $client.GetAsync($tunnel.PublicUrl + "/api/health").GetAwaiter().GetResult()
        $content = $response.Content.ReadAsStringAsync().GetAwaiter().GetResult()
        $result.tunnel.publicHealth = [ordered]@{ statusCode = [int]$response.StatusCode; body = $content }
        $client.Dispose()
    } catch {
        $result.tunnel.publicHealth = [ordered]@{ error = $_.Exception.Message }
    }
}

# 6) 输出
if ($AsJson) {
    $result.ok = ($exitCode -eq 0)
    $result.failures = $failures
    $result | ConvertTo-Json -Depth 10
    exit $exitCode
}

Write-Host "================================================================"
Write-Host " 反诈方舟演示环境检查  $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
Write-Host " 仓库=$($config.RepoRoot)  提交=$($config.GitCommit)"
Write-Host "================================================================"

Write-Section "Python 环境"
if ($pyInfo.Ok) { Write-DemoLine "OK" "$($pyInfo.Version)；$($pyInfo.Deps)" } else { Write-DemoLine "FAIL" $pyInfo.Error }

Write-Section "后端进程 / 端口 / 健康检查"
if ($health) {
    Write-DemoLine "OK" "健康检查：status=$($health.status) env=$($health.env) version=$($health.version) uptime=$($health.uptime_seconds)s"
} else {
    Write-DemoLine "FAIL" "健康检查失败：$($config.ApiBase)/api/health 无响应"
}
if ($pidInfo) {
    $match = Test-DemoBackendCommandLine -ProcessId ([int]$pidInfo.pid) -Port $config.BackendPort
    if ($match) { Write-DemoLine "OK" "PID 记录匹配：PID=$($pidInfo.pid)（由 start_demo.ps1 启动）" }
    else { Write-DemoLine "WARN" "PID 记录存在但进程命令行不匹配（可能已被系统回收）：PID=$($pidInfo.pid)" }
} else {
    Write-DemoLine "INFO" "无本脚本 PID 记录（可能为外部/旧方式启动）"
}
if ($owner) {
    Write-DemoLine "INFO" "端口 $($config.BackendPort) 监听进程：PID=$($owner.Pid) 名称=$($owner.Name)"
} else {
    Write-DemoLine "INFO" "端口 $($config.BackendPort) 空闲"
}
Write-Host "        日志：$($config.BackendLog)"
Write-Host "        错误日志：$($config.BackendErrLog)"

Write-Section "运行版本 / 数据"
Write-Host "        Git 提交：$($config.GitCommit)；API version：$(if ($health) { $health.version } else { 'N/A' })；APP_ENV：$($config.AppEnv)"
Write-Host "        数据目录：$($effectiveData.DataDir)（来源：$($effectiveData.Source)）"
Write-Host "        研究数据库：$($effectiveData.ResearchDb)（$(if ($dbInfo.exists) { "$([math]::Round($dbInfo.size_bytes/1KB,1)) KB，integrity=$($dbInfo.integrity)" } else { '不存在' })）"
if ($dbInfo -and $dbInfo.row_counts) {
    $counts = ($dbInfo.row_counts.PSObject.Properties | ForEach-Object { "$($_.Name)=$($_.Value)" }) -join ", "
    Write-Host "        表行数：$counts"
}

Write-Section "四模块接口"
if ($result.modules.Count -eq 0) {
    Write-DemoLine "SKIP" "后端未运行，跳过"
} else {
    foreach ($item in $result.modules) {
        if ($item.ok) { Write-DemoLine "OK" "$($item.name)：$($item.detail)" } else { Write-DemoLine "FAIL" "$($item.name)：$($item.detail)" }
    }
}

Write-Section "C 组研究数据接口"
if ($result.research.available) {
    Write-DemoLine "OK" "研究接口可用：version=$($result.research.version) dataset=$($result.research.dataset)；$($result.research.export)"
} else {
    Write-DemoLine "SKIP" $result.research.note
}

Write-Section "公网隧道（独立进程，失败不影响后端判定）"
Write-Host "        cloudflared 进程数：$($tunnel.CloudflaredCount)"
Write-Host "        当前记录地址：$(if ($tunnel.PublicUrl) { $tunnel.PublicUrl } else { '（无）' })"
if ($CheckPublic -and $result.tunnel.publicHealth) {
    if ($result.tunnel.publicHealth.statusCode -eq 200) {
        Write-DemoLine "OK" "公网健康检查：HTTP 200"
    } else {
        Write-DemoLine "WARN" "公网健康检查异常：$($result.tunnel.publicHealth.error)$($result.tunnel.publicHealth.statusCode)"
    }
}

Write-Section "结论"
if ($failures.Count -eq 0) {
    Write-DemoLine "OK" "全部检查通过（退出码 0）"
} else {
    foreach ($failure in $failures) { Write-DemoLine "FAIL" $failure }
    Write-DemoLine "WARN" "存在失败项（退出码 $exitCode）"
}
exit $exitCode
