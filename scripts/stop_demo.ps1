# 一键停止《反诈方舟》演示后端（Windows）
# 安全原则：只停止本脚本（start_demo.ps1）记录过、且命令行匹配 uvicorn api:app 的进程；
#           不结束其他 Python 程序；不删除数据与日志。
# 用法：powershell -NoProfile -ExecutionPolicy Bypass -File scripts/stop_demo.ps1 [-Port 8000]
param([int]$Port = 8000)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "demo_common.ps1")

try { $config = Get-DemoConfig -Port $Port } catch {
    Write-DemoLine "FAIL" "读取演示配置失败：$($_.Exception.Message)"
    exit 3
}

$pidInfo = Get-DemoPidInfo -Config $config
if (-not $pidInfo) {
    $owner = Get-PortOwnerProcess -Port $config.BackendPort
    if ($owner) {
        Write-DemoLine "FAIL" "端口 $($config.BackendPort) 被进程 PID=$($owner.Pid)（$($owner.Name)）占用，但没有本脚本的 PID 记录。"
        Write-Host "        为防误杀，stop_demo 不会结束该进程；请由用户确认后自行处理。"
        exit 2
    }
    Write-DemoLine "WARN" "未发现运行中的演示后端（端口 $($config.BackendPort) 空闲）。"
    exit 0
}

$targetPid = [int]$pidInfo.pid
$process = Get-Process -Id $targetPid -ErrorAction SilentlyContinue
if (-not $process) {
    Write-DemoLine "WARN" "PID 记录对应进程已不存在（PID=$targetPid），清理 PID 记录。"
    Remove-DemoPidInfo -Config $config
    exit 0
}

if (-not (Test-DemoBackendCommandLine -ProcessId $targetPid -Port $config.BackendPort)) {
    Write-DemoLine "FAIL" "PID=$targetPid 的命令行与演示后端不匹配（可能 PID 被系统复用），为防误杀不执行停止。"
    Write-Host "        记录文件：$($config.PidFile)"
    Write-Host "        如确认该进程可结束，请人工处理；脚本不会强制终止。"
    exit 2
}

Write-Host "正在停止演示后端（PID=$targetPid，端口=$($config.BackendPort)）..."
$listenerPid = if ($pidInfo.listenerPid) { [int]$pidInfo.listenerPid } else { 0 }
Stop-DemoProcessTree -ProcessId $targetPid -Port $config.BackendPort -ListenerPid $listenerPid

$deadline = (Get-Date).AddSeconds(10)
while ((Get-Date) -lt $deadline) {
    $still = Get-Process -Id $targetPid -ErrorAction SilentlyContinue
    $owner = Get-PortOwnerProcess -Port $config.BackendPort
    if (-not $still -and -not $owner) { break }
    Start-Sleep -Milliseconds 300
}

$ownerAfter = Get-PortOwnerProcess -Port $config.BackendPort
$processAfter = Get-Process -Id $targetPid -ErrorAction SilentlyContinue
if ($processAfter -or $ownerAfter) {
    Write-DemoLine "FAIL" "停止未完成：进程或端口仍被占用（PID=$targetPid，端口=$($config.BackendPort)）。"
    exit 1
}

Remove-DemoPidInfo -Config $config
$dataDirShown = if ($pidInfo.dataDir) { [string]$pidInfo.dataDir } else { $config.DataDir }
Write-DemoLine "OK" "演示后端已停止。数据与日志保留：$dataDirShown；日志：$($config.LogDir)"
exit 0
