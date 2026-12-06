# 演示数据备份（Windows）
# 备份内容：C 组研究数据库（SQLite）+ 备份清单（版本、大小、SHA256、表行数、完整性）
# 安全性：使用 SQLite 在线备份 API，服务运行中也能得到一致快照；不涉及任何导出令牌/密钥。
# 用法：
#   powershell -File scripts/backup_demo.ps1
#   powershell -File scripts/backup_demo.ps1 -Label before-demo -Keep 5
param(
    [int]$Port = 8000,
    [string]$OutDir = "",
    [string]$Label = "manual",
    [int]$Keep = 0,
    [string]$DbPath = ""
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "demo_common.ps1")

try { $config = Get-DemoConfig -Port $Port } catch {
    Write-DemoLine "FAIL" "读取演示配置失败：$($_.Exception.Message)"
    exit 3
}
$backupRoot = if ($OutDir) { Resolve-DemoPath $config.RepoRoot $OutDir } else { $config.BackupDir }
$keepCount = if ($Keep -gt 0) { $Keep } else { $config.KeepBackups }
New-Item -ItemType Directory -Force -Path $backupRoot | Out-Null

# 以实际运行实例的数据库路径为准：显式 -DbPath > PID 记录 > 配置默认路径
$pidInfo = Get-DemoPidInfo -Config $config
$sourceDb = if ($DbPath) { Resolve-DemoPath $config.RepoRoot $DbPath }
             elseif ($pidInfo -and $pidInfo.researchDb) { [string]$pidInfo.researchDb }
             else { $config.ResearchDb }
if (-not (Test-Path $sourceDb)) {
    Write-DemoLine "FAIL" "研究数据库不存在，无法备份：$sourceDb"
    Write-Host "        提示：请先启动后端并完成一次知情同意/知识库答题，或检查 runtime/demo/env.psd1 配置。"
    exit 2
}

$timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$safeLabel = ($Label -replace "[^A-Za-z0-9_-]", "-")
$targetDir = Join-Path $backupRoot "$timestamp-$safeLabel"
New-Item -ItemType Directory -Force -Path $targetDir | Out-Null
$targetDb = Join-Path $targetDir "research.sqlite3"

Write-Host "================================================================"
Write-Host " 演示数据备份"
Write-Host " 源数据库：$sourceDb"
Write-Host " 备份目录：$targetDir"
Write-Host "================================================================"

# 1) SQLite 在线备份
$backupJson = & $config.VenvPy $config.DbTool backup --src $sourceDb --dst $targetDb 2>&1 | Out-String
$backupInfo = $null
try { $backupInfo = $backupJson | ConvertFrom-Json } catch { }
if (-not $backupInfo -or -not $backupInfo.ok) {
    Write-DemoLine "FAIL" "备份失败：$backupJson"
    exit 1
}

# 2) 备份清单（不含任何密钥/令牌）
$branch = ""
try { $branch = (& git -C $config.RepoRoot rev-parse --abbrev-ref HEAD 2>$null) } catch { }
$manifest = [ordered]@{
    createdAt    = (Get-Date).ToString("o")
    label        = $safeLabel
    gitCommit    = $config.GitCommit
    gitBranch    = $branch
    sourceDb     = $sourceDb
    backupDb     = $targetDb
    sizeBytes    = (Get-Item $targetDb).Length
    sha256       = (Get-FileHash $targetDb -Algorithm SHA256).Hash
    integrity    = $backupInfo.integrity
    tables       = $backupInfo.tables
    rowCounts    = $backupInfo.row_counts
    appEnv       = if ($pidInfo) { $pidInfo.appEnv } else { $config.AppEnv }
    researchMode = if ($pidInfo) { $pidInfo.researchMode } else { $config.ResearchMode }
    backupMethod = "sqlite3 online backup API (consistent snapshot)"
    note         = "仅备份演示/开发研究数据库；formal 正式数据不在本脚本默认范围，禁止把开发数据当正式数据"
}
$manifestPath = Join-Path $targetDir "manifest.json"
$manifest | ConvertTo-Json -Depth 8 | Set-Content -Path $manifestPath -Encoding UTF8

Write-DemoLine "OK" "备份完成：$targetDb"
Write-Host "        大小：$([math]::Round($manifest.sizeBytes/1KB,1)) KB；SHA256：$($manifest.sha256.Substring(0,16))..."
Write-Host "        integrity=$($manifest.integrity)"
Write-Host "        清单：$manifestPath"

# 3) 轮转保留
$dirs = @(Get-ChildItem $backupRoot -Directory | Sort-Object Name -Descending)
if ($dirs.Count -gt $keepCount) {
    $remove = $dirs | Select-Object -Skip $keepCount
    foreach ($dir in $remove) {
        Remove-Item $dir.FullName -Recurse -Force -ErrorAction SilentlyContinue
    }
    Write-Host "        已清理旧备份 $($remove.Count) 份（保留最近 $keepCount 份）"
}

Write-Host ""
Write-Host "恢复命令：powershell -File scripts/restore_demo.ps1 -BackupPath `"$targetDir`""
exit 0
