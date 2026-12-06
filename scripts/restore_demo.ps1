# 演示数据恢复（Windows）
# 安全流程：检查后端已停止 → 自动备份当前数据 → 校验备份完整性 → 恢复 → 恢复后完整性/行数检查
# 约束：只恢复演示数据库；不修改 C 组表结构、UUID 规则、同意语义与事件字段。
# 用法：
#   powershell -File scripts/stop_demo.ps1
#   powershell -File scripts/restore_demo.ps1 -BackupPath runtime\demo\backups\20261207-XXXXXX-manual
param(
    [Parameter(Mandatory = $true)]
    [string]$BackupPath,
    [int]$Port = 8000,
    [string]$TargetDb = ""
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "demo_common.ps1")

try { $config = Get-DemoConfig -Port $Port } catch {
    Write-DemoLine "FAIL" "读取演示配置失败：$($_.Exception.Message)"
    exit 3
}

# 1) 解析备份路径
$resolvedBackup = Resolve-DemoPath $config.RepoRoot $BackupPath
$sourceDb = $resolvedBackup
$manifest = $null
if (Test-Path $resolvedBackup -PathType Container) {
    $sourceDb = Join-Path $resolvedBackup "research.sqlite3"
    $manifestPath = Join-Path $resolvedBackup "manifest.json"
    if (Test-Path $manifestPath) {
        try { $manifest = Get-Content $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json } catch { }
    }
}
if (-not (Test-Path $sourceDb)) {
    Write-DemoLine "FAIL" "备份数据库不存在：$sourceDb"
    exit 2
}

# 2) 必须处于停止状态，避免恢复时数据库被写入
$owner = Get-PortOwnerProcess -Port $config.BackendPort
$health = Get-DemoHealth -Port $config.BackendPort -TimeoutSec 2
if ($owner -or $health) {
    Write-DemoLine "FAIL" "后端仍在运行（端口 $($config.BackendPort) 被占用/健康检查有响应），恢复前必须先停止："
    Write-Host "        powershell -File scripts/stop_demo.ps1 -Port $($config.BackendPort)"
    exit 2
}

# 3) 确定恢复目标数据库（优先清单记录的源路径，保证恢复到原环境）
$target = $TargetDb
if (-not $target -and $manifest -and $manifest.sourceDb) { $target = [string]$manifest.sourceDb }
if (-not $target) { $target = $config.ResearchDb }
$target = Resolve-DemoPath $config.RepoRoot $target

Write-Host "================================================================"
Write-Host " 演示数据恢复"
Write-Host " 备份：$sourceDb"
Write-Host " 目标：$target"
Write-Host "================================================================"

# 4) 恢复前自动备份当前数据（若当前数据库存在）
if (Test-Path $target) {
    Write-Host "步骤 1/4：自动备份当前数据（pre-restore）..."
    $backupScript = Join-Path $PSScriptRoot "backup_demo.ps1"
    & $backupScript -Port $Port -Label "pre-restore" -Keep 10 -DbPath $target | Out-Host
    if ($LASTEXITCODE -ne 0) {
        Write-DemoLine "FAIL" "恢复前备份失败（退出码 $LASTEXITCODE），已中止恢复。"
        exit 1
    }
} else {
    Write-Host "步骤 1/4：目标数据库不存在，无需 pre-restore 备份。"
}

# 5) 校验备份 + 恢复
Write-Host "步骤 2/4：校验备份完整性..."
$inspectBackupJson = & $config.VenvPy $config.DbTool inspect --db $sourceDb 2>&1 | Out-String
$inspectBackup = $null
try { $inspectBackup = $inspectBackupJson | ConvertFrom-Json } catch { }
if (-not $inspectBackup -or $inspectBackup.integrity -ne "ok") {
    Write-DemoLine "FAIL" "备份校验失败：$inspectBackupJson"
    exit 1
}
Write-DemoLine "OK" "备份校验通过：integrity=ok；行数=$(($inspectBackup.row_counts.PSObject.Properties | ForEach-Object { "$($_.Name)=$($_.Value)" }) -join ', ')"

Write-Host "步骤 3/4：恢复到目标数据库..."
$restoreJson = & $config.VenvPy $config.DbTool restore --src $sourceDb --dst $target 2>&1 | Out-String
$restoreInfo = $null
try { $restoreInfo = $restoreJson | ConvertFrom-Json } catch { }
if (-not $restoreInfo -or -not $restoreInfo.ok) {
    Write-DemoLine "FAIL" "恢复失败：$restoreJson"
    exit 1
}

# 6) 恢复后检查
Write-Host "步骤 4/4：恢复后完整性检查..."
Write-DemoLine "OK" "恢复完成：integrity=$($restoreInfo.integrity)"
Write-Host "        目标：$target"
Write-Host "        大小：$([math]::Round($restoreInfo.size_bytes/1KB,1)) KB"
if ($restoreInfo.row_counts) {
    $counts = ($restoreInfo.row_counts.PSObject.Properties | ForEach-Object { "$($_.Name)=$($_.Value)" }) -join ", "
    Write-Host "        行数：$counts"
}
if ($manifest -and $manifest.rowCounts) {
    $expected = ($manifest.rowCounts.PSObject.Properties | ForEach-Object { "$($_.Name)=$($_.Value)" }) -join ", "
    Write-Host "        备份清单行数：$expected"
}
Write-Host ""
Write-Host "下一步：启动后端并检查数据："
Write-Host "  powershell -File scripts/start_demo.ps1 -Port $($config.BackendPort)"
Write-Host "  powershell -File scripts/check_demo.ps1 -Port $($config.BackendPort)"
exit 0
