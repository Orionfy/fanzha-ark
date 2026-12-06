# 统一自动验收入口（Windows）
# 覆盖：运行环境/后端健康/四模块 API/知识库基本链路/C 组研究数据链路（HTTP+自动化测试）/可选公网检查
# 区分标记：LOCAL（本机演示后端）、INTEGRATION（进程内自动化测试）、PUBLIC（公网地址，需显式传入）
# 退出码：0=全部通过（允许 SKIP）；1=存在 FAIL；2=后端未运行；3=配置/环境错误
# 用法：
#   powershell -File scripts/run_demo_acceptance.ps1
#   powershell -File scripts/run_demo_acceptance.ps1 -Port 8020 -PublicUrl https://xxx.trycloudflare.com
param(
    [int]$Port = 8000,
    [string]$PublicUrl = "",
    [switch]$SkipIntegrationTests,
    [string]$ReportDir = ""
)

$ErrorActionPreference = "Continue"
. (Join-Path $PSScriptRoot "demo_common.ps1")

try { $config = Get-DemoConfig -Port $Port } catch {
    Write-DemoLine "FAIL" "读取演示配置失败：$($_.Exception.Message)"
    exit 3
}
$reportRoot = if ($ReportDir) { Resolve-DemoPath $config.RepoRoot $ReportDir } else { Join-Path $config.RepoRoot "runtime\demo\acceptance" }
New-Item -ItemType Directory -Force -Path $reportRoot | Out-Null
$effectiveData = Get-EffectiveDataConfig -Config $config
$timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$logPath = Join-Path $reportRoot "acceptance-$timestamp.log"
$jsonPath = Join-Path $reportRoot "acceptance-$timestamp.json"
$mdPath = Join-Path $reportRoot "acceptance-$timestamp.md"
$pytestLog = Join-Path $reportRoot "pytest-$timestamp.txt"

$results = New-Object System.Collections.ArrayList
$script:LogLines = New-Object System.Collections.ArrayList

function Write-AcceptanceLog {
    param([string]$Line)
    [void]$script:LogLines.Add($Line)
    Write-Host $Line
}

function Add-Result {
    param([string]$Environment, [string]$Name, [string]$Status, [string]$Detail)
    $item = [pscustomobject]@{ environment = $Environment; name = $Name; status = $Status; detail = $Detail }
    [void]$results.Add($item)
    $tag = switch ($Status) { "PASS" { "[PASS]" } "FAIL" { "[FAIL]" } default { "[SKIP]" } }
    $color = switch ($Status) { "PASS" { "Green" } "FAIL" { "Red" } default { "DarkGray" } }
    Write-Host ("  {0} {1} :: {2}" -f $tag, $Environment, $Name) -ForegroundColor $color
    if ($Status -ne "PASS" -and $Detail) { Write-Host "         $Detail" -ForegroundColor $color }
    [void]$script:LogLines.Add(("  {0} [{1}] {2} :: {3}" -f $tag, $Environment, $Name, $Detail))
}

function Invoke-PublicJson {
    param([string]$Url, [int]$TimeoutSec = 20)
    try {
        $handler = New-Object System.Net.Http.HttpClientHandler
        $handler.UseProxy = $false
        $client = New-Object System.Net.Http.HttpClient($handler)
        $client.Timeout = [TimeSpan]::FromSeconds($TimeoutSec)
        $response = $client.GetAsync($Url).GetAwaiter().GetResult()
        $content = $response.Content.ReadAsStringAsync().GetAwaiter().GetResult()
        $client.Dispose()
        $data = $null
        try { $data = $content | ConvertFrom-Json } catch { }
        return [pscustomobject]@{ Ok = [bool]($response.IsSuccessStatusCode); StatusCode = [int]$response.StatusCode; Data = $data; Raw = $content }
    } catch {
        return [pscustomobject]@{ Ok = $false; StatusCode = 0; Data = $null; Error = $_.Exception.Message }
    }
}

Write-AcceptanceLog "================================================================"
Write-AcceptanceLog " 反诈方舟统一自动验收  $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
Write-AcceptanceLog " 代码版本=$($config.GitCommit)  端口=$($config.BackendPort)  环境=$($config.AppEnv)"
Write-AcceptanceLog " 数据=$($effectiveData.ResearchDb)"
Write-AcceptanceLog " 报告=$jsonPath"
Write-AcceptanceLog "================================================================"

# ---------- 0. 运行环境 ----------
Write-AcceptanceLog ""
Write-AcceptanceLog "---- [ENV] 运行环境 ----"
$pyInfo = Test-DemoPythonEnv -Config $config
Add-Result "LOCAL" "Python 环境与依赖" $(if ($pyInfo.Ok) { "PASS" } else { "FAIL" }) "$($pyInfo.Version)；$($pyInfo.Deps)$($pyInfo.Error)"
if (-not $pyInfo.Ok) { $envFailed = $true } else { $envFailed = $false }

# ---------- 1. 后端运行与健康检查 ----------
Write-AcceptanceLog ""
Write-AcceptanceLog "---- [LOCAL] 后端服务 ----"
$health = Get-DemoHealth -Port $config.BackendPort -TimeoutSec 3
if (-not $health) {
    Add-Result "LOCAL" "后端健康检查" "FAIL" "$($config.ApiBase)/api/health 无响应；请先运行 scripts/start_demo.ps1"
    $finalExit = 2
} else {
    Add-Result "LOCAL" "后端健康检查" "PASS" "status=$($health.status) env=$($health.env) version=$($health.version) uptime=$($health.uptime_seconds)s"
    $finalExit = if ($envFailed) { 1 } else { 0 }
}

if ($finalExit -eq 2) {
    # 后端未运行：写出报告并退出
    $summary = [ordered]@{ generatedAt = (Get-Date).ToString("o"); gitCommit = $config.GitCommit; port = $config.BackendPort; exitCode = 2; results = $results }
    $summary | ConvertTo-Json -Depth 8 | Set-Content -Path $jsonPath -Encoding UTF8
    $script:LogLines | Set-Content -Path $logPath -Encoding UTF8
    Write-DemoLine "FAIL" "验收中止：后端未运行（报告已保存：$jsonPath）"
    exit 2
}

# ---------- 2. 四模块 API ----------
Write-AcceptanceLog ""
Write-AcceptanceLog "---- [LOCAL] 四模块 API ----"
$moduleChecks = @(
    @{ name = "剧场-场景列表"; path = "/api/scenarios"; key = "scenarios"; expected = 9 },
    @{ name = "实战营-剧本列表"; path = "/api/battle/scenarios"; key = "scenarios"; expected = 5 },
    @{ name = "海龟汤-谜题列表"; path = "/api/soup/puzzles"; key = "puzzles"; expected = 6 },
    @{ name = "知识库-主题列表"; path = "/api/knowledge/topics"; key = "topics"; expected = 10 }
)
foreach ($check in $moduleChecks) {
    $response = Invoke-DemoHttp -Url ($config.ApiBase + $check.path) -TimeoutSec 15
    if ($response.Ok -and $response.Data -and @($response.Data.($check.key)).Count -eq $check.expected) {
        Add-Result "LOCAL" $check.name "PASS" "HTTP 200，$($check.expected) 条"
    } else {
        Add-Result "LOCAL" $check.name "FAIL" "HTTP $($response.StatusCode)：$($response.Error)；返回数据=$($response.Data | ConvertTo-Json -Compress -Depth 3)"
        $finalExit = 1
    }
}

# 知识库基本链路：抽题 → 交卷
Write-AcceptanceLog ""
Write-AcceptanceLog "---- [LOCAL] 知识库基本链路 ----"
$quiz = Invoke-DemoHttp -Url ($config.ApiBase + "/api/knowledge/quiz?count=2") -TimeoutSec 15
if ($quiz.Ok -and @($quiz.Data.questions).Count -eq 2) {
    $answers = @()
    foreach ($q in $quiz.Data.questions) { $answers += [ordered]@{ qid = $q.qid; choice = 0 } }
    $submitBody = [ordered]@{ answers = $answers }
    if ($quiz.Data.quiz_id) { $submitBody["quiz_id"] = $quiz.Data.quiz_id }
    $submit = Invoke-DemoHttp -Method "POST" -Url ($config.ApiBase + "/api/knowledge/quiz/submit") -Body $submitBody -TimeoutSec 15
    if ($submit.Ok -and $submit.Data -and @($submit.Data.review).Count -eq 2) {
        Add-Result "LOCAL" "知识库抽题→交卷→判分" "PASS" "2 题；accuracy=$($submit.Data.accuracy)；review=$(@($submit.Data.review).Count) 条"
    } else {
        Add-Result "LOCAL" "知识库交卷判分" "FAIL" "HTTP $($submit.StatusCode)：$($submit.Error)"
        $finalExit = 1
    }
} else {
    Add-Result "LOCAL" "知识库抽题" "FAIL" "HTTP $($quiz.StatusCode)：$($quiz.Error)"
    $finalExit = 1
}

# ---------- 3. C 组研究数据链路（HTTP，若接口存在） ----------
Write-AcceptanceLog ""
Write-AcceptanceLog "---- [LOCAL] C 组研究数据链路（HTTP） ----"
$notice = Invoke-DemoHttp -Url ($config.ApiBase + "/api/research/notice") -TimeoutSec 10
if (-not $notice.Ok) {
    Add-Result "LOCAL" "研究数据接口" "SKIP" "未挂载 /api/research（纯 B 组后端），跳过；集成版本应启用"
} else {
    $uuid = [guid]::NewGuid().ToString("D")
    $headers = @{ "X-Anonymous-ID" = $uuid }
    $consentGet = Invoke-DemoHttp -Url ($config.ApiBase + "/api/research/consent") -Headers $headers -TimeoutSec 10
    $consentPut = Invoke-DemoHttp -Method "PUT" -Url ($config.ApiBase + "/api/research/consent") -Headers $headers -Body @{ accepted = $true; version = "midterm-v1" } -TimeoutSec 10
    $quizR = Invoke-DemoHttp -Url ($config.ApiBase + "/api/knowledge/quiz?count=2") -Headers $headers -TimeoutSec 10
    $chainOk = $false
    $detail = ""
    if ($consentGet.Ok -and $consentPut.Ok -and $quizR.Ok -and $quizR.Data.quiz_id) {
        $answersR = @()
        foreach ($q in $quizR.Data.questions) { $answersR += [ordered]@{ qid = $q.qid; choice = 0 } }
        $submitR = Invoke-DemoHttp -Method "POST" -Url ($config.ApiBase + "/api/knowledge/quiz/submit") -Headers $headers -Body @{ quiz_id = $quizR.Data.quiz_id; answers = $answersR } -TimeoutSec 10
        $profileR = Invoke-DemoHttp -Url ($config.ApiBase + "/api/research/profile") -Headers $headers -TimeoutSec 10
        $knowledgeStat = if ($profileR.Ok) { $profileR.Data.modules.knowledge } else { $null }
        $chainOk = [bool]($submitR.Ok -and $profileR.Ok -and $knowledgeStat -and $knowledgeStat.completed -ge 1)
        $detail = "quiz_id=$([bool]$quizR.Data.quiz_id)；submit HTTP=$($submitR.StatusCode)；profile knowledge.completed=$(if ($knowledgeStat) { $knowledgeStat.completed } else { 'N/A' })"
        # 清理：撤回同意（删除该匿名标识研究记录）
        $cleanup = Invoke-DemoHttp -Method "PUT" -Url ($config.ApiBase + "/api/research/consent") -Headers $headers -Body @{ accepted = $false; version = "midterm-v1" } -TimeoutSec 10
        if ($cleanup.Ok) { $detail += "；已撤回同意并清理测试记录" }
    } else {
        $detail = "consent GET/PUT 或 quiz_id 失败：GET=$($consentGet.Ok) PUT=$($consentPut.Ok) quiz_id=$([bool]$quizR.Data.quiz_id)"
    }
    if ($chainOk) { Add-Result "LOCAL" "知情同意→答题→研究记录→档案" "PASS" $detail }
    else { Add-Result "LOCAL" "知情同意→答题→研究记录→档案" "FAIL" $detail; $finalExit = 1 }
}

# ---------- 4. 数据目录与 SQLite 完整性 ----------
Write-AcceptanceLog ""
Write-AcceptanceLog "---- [LOCAL] 演示数据 ----"
$dbInfo = Get-DemoDbInfo -Config $config -DbPath $effectiveData.ResearchDb
if ($dbInfo -and $dbInfo.ok) {
    $countText = if ($dbInfo.row_counts) { ($dbInfo.row_counts.PSObject.Properties | ForEach-Object { "$($_.Name)=$($_.Value)" }) -join ", " } else { "" }
    Add-Result "LOCAL" "研究数据库完整性" "PASS" "路径=$($effectiveData.ResearchDb)；integrity=ok；$countText"
} else {
    Add-Result "LOCAL" "研究数据库完整性" "FAIL" "$(if ($dbInfo) { $dbInfo.error } else { '无法读取' })；路径=$($effectiveData.ResearchDb)"
    $finalExit = 1
}

# ---------- 5. 已有自动化测试（进程内集成测试） ----------
Write-AcceptanceLog ""
Write-AcceptanceLog "---- [INTEGRATION] 已有自动化测试（pytest，进程内） ----"
if ($SkipIntegrationTests) {
    Add-Result "INTEGRATION" "C 组数据链路自动化测试" "SKIP" "显式传入 -SkipIntegrationTests"
} elseif (-not $pyInfo.Ok) {
    Add-Result "INTEGRATION" "C 组数据链路自动化测试" "SKIP" "Python 环境不可用"
} else {
    Push-Location $config.AppDir
    try {
        $pytestOut = & $config.VenvPy -m pytest tests/test_research.py -q 2>&1 | Out-String
        $pytestOut | Set-Content -Path $pytestLog -Encoding UTF8
        $pytestExit = $LASTEXITCODE
    } finally {
        Pop-Location
    }
    $summaryLine = (($pytestOut -split "`r?`n") | Where-Object { $_ -match "passed|failed|error" } | Select-Object -Last 1)
    if ($pytestExit -eq 0) {
        Add-Result "INTEGRATION" "C 组数据链路自动化测试（tests/test_research.py）" "PASS" $summaryLine
    } else {
        Add-Result "INTEGRATION" "C 组数据链路自动化测试（tests/test_research.py）" "FAIL" "退出码=$pytestExit；$summaryLine；日志=$pytestLog"
        $finalExit = 1
    }
}

# ---------- 6. 公网检查（可选，显式传入 PublicUrl 才执行） ----------
Write-AcceptanceLog ""
Write-AcceptanceLog "---- [PUBLIC] 公网检查 ----"
if (-not $PublicUrl) {
    Add-Result "PUBLIC" "公网 API 检查" "SKIP" "未提供 -PublicUrl；公网验收需在发布后单独执行"
} else {
    $publicBase = $PublicUrl.TrimEnd("/")
    $publicHealth = Invoke-PublicJson -Url ($publicBase + "/api/health")
    if ($publicHealth.Ok) {
        Add-Result "PUBLIC" "公网健康检查" "PASS" "HTTP $($publicHealth.StatusCode)；env=$($publicHealth.Data.env)"
    } else {
        Add-Result "PUBLIC" "公网健康检查" "FAIL" "HTTP $($publicHealth.StatusCode)；$($publicHealth.Error)"
        $finalExit = 1
    }
    foreach ($check in $moduleChecks) {
        $publicModule = Invoke-PublicJson -Url ($publicBase + $check.path)
        if ($publicModule.Ok -and @($publicModule.Data.($check.key)).Count -eq $check.expected) {
            Add-Result "PUBLIC" $check.name "PASS" "HTTP 200，$($check.expected) 条"
        } else {
            Add-Result "PUBLIC" $check.name "FAIL" "HTTP $($publicModule.StatusCode)"
            $finalExit = 1
        }
    }
}

# ---------- 7. 汇总与报告 ----------
$passCount = @($results | Where-Object { $_.status -eq "PASS" }).Count
$failCount = @($results | Where-Object { $_.status -eq "FAIL" }).Count
$skipCount = @($results | Where-Object { $_.status -eq "SKIP" }).Count
Write-AcceptanceLog ""
Write-AcceptanceLog "================================================================"
Write-AcceptanceLog " 验收结果：PASS=$passCount  FAIL=$failCount  SKIP=$skipCount  退出码=$finalExit"
Write-AcceptanceLog " 报告：$jsonPath"
Write-AcceptanceLog " 日志：$logPath"
Write-AcceptanceLog "================================================================"

$report = [ordered]@{
    generatedAt = (Get-Date).ToString("o")
    gitCommit   = $config.GitCommit
    backendPort = $config.BackendPort
    appEnv      = $config.AppEnv
    dataDir     = $effectiveData.DataDir
    researchDb  = $effectiveData.ResearchDb
    publicUrl   = $PublicUrl
    exitCode    = $finalExit
    summary     = [ordered]@{ pass = $passCount; fail = $failCount; skip = $skipCount }
    results     = $results
}
$report | ConvertTo-Json -Depth 8 | Set-Content -Path $jsonPath -Encoding UTF8
$script:LogLines | Set-Content -Path $logPath -Encoding UTF8

# Markdown 速览
$md = New-Object System.Collections.ArrayList
[void]$md.Add("# 演示环境自动验收报告")
[void]$md.Add("")
[void]$md.Add("- 时间：$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')")
[void]$md.Add("- 代码版本：``$($config.GitCommit)``")
[void]$md.Add("- 后端：``$($config.ApiBase)``（env=$($config.AppEnv)）")
[void]$md.Add("- 数据：``$($config.ResearchDb)``")
[void]$md.Add("- 结果：PASS=$passCount / FAIL=$failCount / SKIP=$skipCount（退出码 $finalExit）")
[void]$md.Add("")
[void]$md.Add("| 环境 | 检查项 | 结果 | 详情 |")
[void]$md.Add("| --- | --- | --- | --- |")
foreach ($item in $results) {
    $detail = ([string]$item.detail) -replace "\|", "/" -replace "`r?`n", " "
    [void]$md.Add("| $($item.environment) | $($item.name) | $($item.status) | $detail |")
}
$md | Set-Content -Path $mdPath -Encoding UTF8
Write-Host "        速览：$mdPath"

if ($failCount -gt 0) { exit 1 }
exit 0
