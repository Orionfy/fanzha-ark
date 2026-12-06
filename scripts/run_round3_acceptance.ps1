# 第三轮联合验收复跑脚本（Windows PowerShell）
# 用途：在 integration/midterm-abc 检出目录下，依次复跑 B/C 组技术验收与公网验收，
#       全部证据归档到 docs/evidence/round3/，供中期检查材料引用。
# 前置条件：本机 8000（公网后端）、8001（联合验收后端）、5500（静态前端）已运行，隧道地址有效。
# 用法：powershell -NoProfile -ExecutionPolicy Bypass -File scripts/run_round3_acceptance.ps1
$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root "theater-module\anti-fraud-game\.venv\Scripts\python.exe"
$out = Join-Path $root "docs\evidence\round3"
$shots = Join-Path $root "docs\screenshots\round3"
New-Item -ItemType Directory -Force -Path $out | Out-Null
New-Item -ItemType Directory -Force -Path $shots | Out-Null
$env:PYTHONIOENCODING = "utf-8"
$env:EVIDENCE_DIR = $out

$publicUrl = "https://decide-representative-sussex-finding.trycloudflare.com"
if (Test-Path (Join-Path $root "runtime\public_url.txt")) {
    $publicUrl = (Get-Content (Join-Path $root "runtime\public_url.txt") -Raw).Trim()
}

Write-Host "==================== 第三轮联合验收复跑 ===================="
Write-Host "代码版本：$(git -C $root rev-parse --short HEAD)（integration/midterm-abc）"
Write-Host "公网地址：$publicUrl"
Write-Host "证据目录：$out"
Write-Host ""

Write-Host "---- 1/7 后端回归测试（pytest）----"
Push-Location (Join-Path $root "theater-module\anti-fraud-game")
& $py -m pytest tests -v 2>&1 | Out-File -FilePath (Join-Path $out "pytest_output.txt") -Encoding utf8
Write-Host "pytest exit=$LASTEXITCODE"
Pop-Location

Write-Host "---- 2/7 前端单测（A 组 + C 组）----"
$node = (Get-Command node -ErrorAction SilentlyContinue).Source
if (-not $node) { $node = "C:\Users\12839\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe" }
Push-Location $root
& $node --test tests\ark-progress.test.cjs 2>&1 | Out-File -FilePath (Join-Path $out "frontend_unit_tests.txt") -Encoding utf8
& $node --test tests\research-client.test.cjs 2>&1 | Out-File -FilePath (Join-Path $out "frontend_unit_tests.txt") -Encoding utf8 -Append
Write-Host "node tests done"
Pop-Location

Write-Host "---- 3/7 知识库 × C 组数据链路（SQLite + 重启，28 项）----"
& $py (Join-Path $root "scripts\knowledge_data_integration_check.py") 2>&1 | Select-Object -Last 6

Write-Host "---- 4/7 联合 UI（本机集成后端 8001）----"
& $py (Join-Path $root "scripts\joint_ui_check.py") --api-base "http://127.0.0.1:8001" `
    --screenshots "docs/screenshots/round3" --report "docs/evidence/round3/joint_ui_check_local.md" `
    --report-json "docs/evidence/round3/joint_ui_check_local.json" 2>&1 | Select-Object -Last 6

Write-Host "---- 5/7 公网 HTTPS / 生产模式 / CORS（14 项）----"
& $py (Join-Path $root "scripts\verify_public.py") --base-url $publicUrl `
    --output (Join-Path $out "public_https_verification.md") `
    --output-json (Join-Path $out "public_https_verification.json") 2>&1 | Select-Object -Last 6

Write-Host "---- 6/7 公网四模块端到端（78 项）----"
& $py (Join-Path $root "scripts\e2e_full_flow.py") --base-url $publicUrl `
    --output (Join-Path $out "e2e_public.md") --output-json (Join-Path $out "e2e_public.json") 2>&1 | Select-Object -Last 8

Write-Host "---- 7/7 联合 UI（公网 API，前端重连）----"
& $py (Join-Path $root "scripts\joint_ui_check.py") --api-base $publicUrl `
    --screenshots "docs/screenshots/round3" --report "docs/evidence/round3/public_frontend_check.md" `
    --report-json "docs/evidence/round3/public_frontend_check.json" 2>&1 | Select-Object -Last 6

Write-Host ""
Write-Host "==================== round3 acceptance finished ===================="
Write-Host "evidence dir: $out"
Get-ChildItem $out | Select-Object Name,Length | Format-Table -AutoSize
