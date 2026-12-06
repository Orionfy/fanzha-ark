# 反诈方舟演示环境公共函数（被 start/stop/check/backup/restore/acceptance 脚本点源加载）
# 目标：统一路径/配置/进程识别/健康检查/HTTP 调用，避免各脚本重复实现。
# 兼容：Windows PowerShell 5.1；UTF-8 with BOM（否则 5.1 可能误读中文）。

$script:DemoRepoRoot = Split-Path -Parent $PSScriptRoot
$script:DemoAppDir = Join-Path $script:DemoRepoRoot "theater-module\anti-fraud-game"
$script:DemoVenvPy = Join-Path $script:DemoAppDir ".venv\Scripts\python.exe"
$script:DemoDbTool = Join-Path $script:DemoRepoRoot "scripts\demo_db_tool.py"

function Write-DemoLine {
    param([string]$Level, [string]$Message)
    $color = switch ($Level) {
        "OK"    { "Green" }
        "FAIL"  { "Red" }
        "WARN"  { "Yellow" }
        "SKIP"  { "DarkGray" }
        default { "Gray" }
    }
    $tag = switch ($Level) { "OK" { "[OK]  " } "FAIL" { "[FAIL]" } "WARN" { "[WARN]" } "SKIP" { "[SKIP]" } default { "[INFO]" } }
    Write-Host "$tag $Message" -ForegroundColor $color
}

function Resolve-DemoPath {
    param([string]$Base, [string]$Path)
    if ([string]::IsNullOrWhiteSpace($Path)) { return $Base }
    if ([System.IO.Path]::IsPathRooted($Path)) { return [System.IO.Path]::GetFullPath($Path) }
    return [System.IO.Path]::GetFullPath((Join-Path $Base $Path))
}

function Get-DemoConfig {
    param([int]$Port = 0, [string]$DataDir = "", [string]$ListenHost = "")
    $config = @{
        BackendPort       = 8000
        BackendHost       = "127.0.0.1"
        AppEnv            = "production"
        TrustProxyHeaders = 1
        DataDir           = "runtime\demo\data"
        ResearchDbFile    = "research.sqlite3"
        ResearchMode      = "development"
        SeedFromLegacy    = 1
        LogDir            = "runtime\demo\logs"
        PidDir            = "runtime\demo\pids"
        BackupDir         = "runtime\demo\backups"
        KeepBackups       = 10
        FrontendPort      = 5500
        FrontendUrl       = "http://127.0.0.1:5500"
        HealthTimeoutSec  = 45
        HealthIntervalMs  = 500
        CorsOrigins       = "https://orionfy.github.io,http://localhost:5500,http://127.0.0.1:5500"
    }
    $overrideFile = Join-Path $script:DemoRepoRoot "runtime\demo\env.psd1"
    if (Test-Path $overrideFile) {
        try {
            $override = Import-PowerShellDataFile -Path $overrideFile
            foreach ($key in $override.Keys) { $config[$key] = $override[$key] }
        } catch {
            throw "读取演示配置失败（$overrideFile）：$($_.Exception.Message)"
        }
    }
    if ($Port -gt 0) { $config.BackendPort = $Port }
    if ($ListenHost) { $config.BackendHost = $ListenHost }
    if ($DataDir) { $config.DataDir = $DataDir }

    $repo = $script:DemoRepoRoot
    $dataDirAbs = Resolve-DemoPath $repo $config.DataDir
    $researchDb = Resolve-DemoPath $dataDirAbs $config.ResearchDbFile
    $logDir = Resolve-DemoPath $repo $config.LogDir
    $pidDir = Resolve-DemoPath $repo $config.PidDir
    $backupDir = Resolve-DemoPath $repo $config.BackupDir
    $portSuffix = [string]$config.BackendPort
    $pidFile = Join-Path $pidDir ("backend-$portSuffix.json")
    $backendLog = Join-Path $logDir ("backend-$portSuffix.log")
    $backendErr = Join-Path $logDir ("backend-$portSuffix.err.log")

    $gitCommit = ""
    try { $gitCommit = (& git -C $repo rev-parse --short HEAD 2>$null) } catch { }
    if (-not $gitCommit) { $gitCommit = "unknown" }

    return [pscustomobject]@{
        RepoRoot          = $repo
        AppDir            = $script:DemoAppDir
        VenvPy            = $script:DemoVenvPy
        DbTool            = $script:DemoDbTool
        BackendPort       = [int]$config.BackendPort
        BackendHost       = [string]$config.BackendHost
        AppEnv            = [string]$config.AppEnv
        TrustProxyHeaders = [int]$config.TrustProxyHeaders
        DataDir           = $dataDirAbs
        ResearchDb        = $researchDb
        ResearchMode      = [string]$config.ResearchMode
        SeedFromLegacy    = [int]$config.SeedFromLegacy
        LogDir            = $logDir
        PidDir            = $pidDir
        BackupDir         = $backupDir
        KeepBackups       = [int]$config.KeepBackups
        FrontendPort      = [int]$config.FrontendPort
        FrontendUrl       = [string]$config.FrontendUrl
        HealthTimeoutSec  = [int]$config.HealthTimeoutSec
        HealthIntervalMs  = [int]$config.HealthIntervalMs
        CorsOrigins       = [string]$config.CorsOrigins
        PidFile           = $pidFile
        BackendLog        = $backendLog
        BackendErrLog     = $backendErr
        GitCommit         = $gitCommit
        ApiBase           = "http://127.0.0.1:$($config.BackendPort)"
    }
}

function Initialize-DemoDirs {
    param($Config)
    foreach ($dir in @($Config.DataDir, $Config.LogDir, $Config.PidDir, $Config.BackupDir)) {
        New-Item -ItemType Directory -Force -Path $dir | Out-Null
    }
}

function Get-DemoHealth {
    param([int]$Port, [int]$TimeoutSec = 3)
    try {
        return Invoke-RestMethod -Uri "http://127.0.0.1:$Port/api/health" -TimeoutSec $TimeoutSec -ErrorAction Stop
    } catch {
        return $null
    }
}

function Wait-DemoHealth {
    param([int]$Port, [int]$TimeoutSec = 45, [int]$IntervalMs = 500)
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        $health = Get-DemoHealth -Port $Port -TimeoutSec 2
        if ($health -and $health.status -eq "ok") { return $health }
        Start-Sleep -Milliseconds $IntervalMs
    }
    return $null
}

function Get-PortOwnerProcess {
    param([int]$Port)
    try {
        $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction Stop | Select-Object -First 1
        if (-not $conn) { return $null }
        $proc = Get-CimInstance Win32_Process -Filter "ProcessId=$($conn.OwningProcess)" -ErrorAction SilentlyContinue
        return [pscustomobject]@{
            Pid         = [int]$conn.OwningProcess
            Name        = if ($proc) { $proc.Name } else { "unknown" }
            CommandLine = if ($proc) { $proc.CommandLine } else { "" }
        }
    } catch {
        return $null
    }
}

function Test-DemoBackendCommandLine {
    param([int]$ProcessId, [int]$Port)
    try {
        $proc = Get-CimInstance Win32_Process -Filter "ProcessId=$ProcessId" -ErrorAction Stop
        if (-not $proc -or -not $proc.CommandLine) { return $false }
        $cmd = $proc.CommandLine
        return ($cmd -match "uvicorn" -and $cmd -match "api:app" -and $cmd -match ("--port\s+" + $Port + "(\s|$)"))
    } catch {
        return $false
    }
}

function Get-DemoPidInfo {
    param($Config)
    if (-not (Test-Path $Config.PidFile)) { return $null }
    try {
        return Get-Content $Config.PidFile -Raw -Encoding UTF8 | ConvertFrom-Json
    } catch {
        return $null
    }
}

function Save-DemoPidInfo {
    param($Config, $Info)
    $Info | ConvertTo-Json -Depth 6 | Set-Content -Path $Config.PidFile -Encoding UTF8
}

function Remove-DemoPidInfo {
    param($Config)
    if (Test-Path $Config.PidFile) { Remove-Item $Config.PidFile -Force -ErrorAction SilentlyContinue }
}

function Get-ProcessDescendantPids {
    param([int]$RootPid)
    $all = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Select-Object ProcessId, ParentProcessId)
    $result = New-Object System.Collections.ArrayList
    $queue = New-Object System.Collections.Queue
    $queue.Enqueue($RootPid)
    $seen = @{}
    while ($queue.Count -gt 0) {
        $current = [int]$queue.Dequeue()
        if ($seen.ContainsKey($current)) { continue }
        $seen[$current] = $true
        foreach ($proc in $all) {
            if ([int]$proc.ParentProcessId -eq $current) {
                [void]$result.Add([int]$proc.ProcessId)
                $queue.Enqueue([int]$proc.ProcessId)
            }
        }
    }
    return @($result)
}

function Invoke-DemoTaskKill {
    param([int]$ProcessId, [switch]$Force, [switch]$Tree, [int]$WaitMs = 1500)
    $argList = @("/PID", [string]$ProcessId)
    if ($Tree) { $argList += "/T" }
    if ($Force) { $argList += "/F" }
    try {
        $p = Start-Process -FilePath "$env:SystemRoot\System32\taskkill.exe" -ArgumentList ($argList -join " ") `
            -WindowStyle Hidden -PassThru -Wait -ErrorAction SilentlyContinue
        return ($p -and $p.ExitCode -eq 0)
    } catch {
        return $false
    }
}

function Stop-DemoProcessTree {
    param([int]$ProcessId, [int]$Port = 0, [int]$ListenerPid = 0)
    # 目标集合：记录 PID + 其子进程 + 实际监听端口的进程（避免 venv 启动器退出后遗留子进程）
    $targets = New-Object System.Collections.ArrayList
    [void]$targets.Add($ProcessId)
    foreach ($child in (Get-ProcessDescendantPids -RootPid $ProcessId)) { [void]$targets.Add($child) }
    if ($ListenerPid -gt 0) { [void]$targets.Add($ListenerPid) }
    if ($Port -gt 0) {
        $owner = Get-PortOwnerProcess -Port $Port
        if ($owner -and $owner.CommandLine -match "uvicorn" -and $owner.CommandLine -match "api:app") {
            [void]$targets.Add([int]$owner.Pid)
        }
    }
    $targets = @($targets | Sort-Object -Unique)

    # 1) 先尝试温和关闭（仅对根进程；Windows 控制台程序通常忽略 WM_CLOSE）
    Invoke-DemoTaskKill -ProcessId $ProcessId | Out-Null
    Start-Sleep -Milliseconds 1200

    # 2) 仍未退出：强制结束所有目标进程（先子后父）
    $remaining = @($targets | Where-Object { Get-Process -Id $_ -ErrorAction SilentlyContinue })
    foreach ($targetProcessId in ($remaining | Sort-Object -Descending)) {
        Invoke-DemoTaskKill -ProcessId ([int]$targetProcessId) -Force -Tree | Out-Null
    }
    # 3) 兜底：直接 Stop-Process（仍只针对已确认属于本演示的目标 PID）
    foreach ($targetProcessId in $targets) {
        if (Get-Process -Id $targetProcessId -ErrorAction SilentlyContinue) {
            Stop-Process -Id $targetProcessId -Force -ErrorAction SilentlyContinue
        }
    }
    Start-Sleep -Milliseconds 800
}

function Get-DemoGitCommit {
    try {
        $root = $script:DemoRepoRoot
        return (& git -C $root rev-parse --short HEAD 2>$null)
    } catch { return "unknown" }
}

function Invoke-DemoHttp {
    param(
        [string]$Method = "GET",
        [string]$Url,
        $Body = $null,
        [hashtable]$Headers = @{},
        [int]$TimeoutSec = 15
    )
    try {
        $params = @{
            Uri = $Url
            Method = $Method
            Headers = $Headers
            TimeoutSec = $TimeoutSec
            ErrorAction = "Stop"
        }
        if ($null -ne $Body) {
            $params["Body"] = ($Body | ConvertTo-Json -Depth 8)
            $params["ContentType"] = "application/json; charset=utf-8"
        }
        $data = Invoke-RestMethod @params
        return [pscustomobject]@{ Ok = $true; StatusCode = 200; Data = $data; Error = "" }
    } catch {
        $status = 0
        try { $status = [int]$_.Exception.Response.StatusCode } catch { }
        $message = $_.Exception.Message
        $raw = ""
        try {
            $reader = New-Object System.IO.StreamReader($_.Exception.Response.GetResponseStream())
            $raw = $reader.ReadToEnd()
            $reader.Close()
        } catch { }
        return [pscustomobject]@{ Ok = $false; StatusCode = $status; Data = $null; Error = $message; Raw = $raw }
    }
}

function Get-EffectiveDataConfig {
    param($Config)
    $pidInfo = Get-DemoPidInfo -Config $Config
    if ($pidInfo) {
        $dataDir = if ($pidInfo.dataDir) { [string]$pidInfo.dataDir } else { $Config.DataDir }
        $researchDb = if ($pidInfo.researchDb) { [string]$pidInfo.researchDb } else { Join-Path $dataDir "research.sqlite3" }
        return [pscustomobject]@{ DataDir = $dataDir; ResearchDb = $researchDb; Source = "pid-record" }
    }
    return [pscustomobject]@{ DataDir = $Config.DataDir; ResearchDb = $Config.ResearchDb; Source = "config" }
}

function Get-DemoDbInfo {
    param($Config, [string]$DbPath = "")
    $db = if ($DbPath) { $DbPath } else { $Config.ResearchDb }
    if (-not (Test-Path $db)) {
        return [pscustomobject]@{ Ok = $false; Exists = $false; Path = $db; Error = "数据库文件不存在" }
    }
    try {
        $json = & $Config.VenvPy $Config.DbTool inspect --db $db 2>$null | Out-String
        $info = $json | ConvertFrom-Json
        return $info
    } catch {
        return [pscustomobject]@{ Ok = $false; Exists = $true; Path = $db; Error = $_.Exception.Message }
    }
}

function Get-DemoTunnelState {
    param([string]$PublicUrlFile = "")
    $runtime = Join-Path $script:DemoRepoRoot "runtime"
    if (-not $PublicUrlFile) { $PublicUrlFile = Join-Path $runtime "public_url.txt" }
    $processes = @(Get-Process cloudflared -ErrorAction SilentlyContinue)
    $url = ""
    if (Test-Path $PublicUrlFile) { $url = (Get-Content $PublicUrlFile -Raw).Trim() }
    return [pscustomobject]@{
        CloudflaredCount = $processes.Count
        PublicUrl        = $url
        PublicUrlFile    = $PublicUrlFile
    }
}

function Get-DemoLogTail {
    param([string]$Path, [int]$Lines = 15)
    if (-not (Test-Path $Path)) { return @() }
    return @(Get-Content $Path -Tail $Lines -Encoding UTF8 -ErrorAction SilentlyContinue)
}

function Initialize-DemoData {
    param($Config)
    New-Item -ItemType Directory -Force -Path $Config.DataDir | Out-Null
    if (-not (Test-Path $Config.ResearchDb)) {
        $legacy = Join-Path $script:DemoRepoRoot "runtime\public_research.sqlite3"
        if ($Config.SeedFromLegacy -eq 1 -and (Test-Path $legacy)) {
            Copy-Item -Path $legacy -Destination $Config.ResearchDb -Force
            Write-DemoLine "INFO" "首次启动：已从历史演示库复制初始研究数据 -> $($Config.ResearchDb)"
        } else {
            Write-DemoLine "INFO" "研究数据库将在后端首次访问时自动创建：$($Config.ResearchDb)"
        }
    }
}

function Test-DemoPythonEnv {
    param($Config)
    $result = [pscustomobject]@{ Ok = $false; Version = ""; VenvExists = (Test-Path $Config.VenvPy); Deps = ""; Error = "" }
    if (-not $result.VenvExists) {
        $result.Error = "未找到虚拟环境：$($Config.VenvPy)（请先运行 scripts/setup_backend.ps1）"
        return $result
    }
    try {
        $result.Version = (& $Config.VenvPy --version 2>&1) -join " "
        $depOut = & $Config.VenvPy -c "import fastapi,uvicorn,pydantic,httpx;print('fastapi='+fastapi.__version__+',uvicorn='+uvicorn.__version__+',pydantic='+pydantic.__version__)" 2>&1
        $result.Deps = ($depOut -join " ")
        $versionOk = $result.Version -match "Python 3\.(1[0-9]|[89])"
        $depsOk = $result.Deps -match "fastapi="
        $result.Ok = [bool]($versionOk -and $depsOk)
        if (-not $versionOk) { $result.Error = "Python 版本不满足要求（需 3.9+，推荐 3.10+）：$($result.Version)" }
        elseif (-not $depsOk) { $result.Error = "依赖不完整：$($result.Deps)" }
    } catch {
        $result.Error = "Python 环境检查失败：$($_.Exception.Message)"
    }
    return $result
}
