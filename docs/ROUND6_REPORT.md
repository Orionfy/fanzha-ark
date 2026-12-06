# 第六轮：生产可靠性、安全性与并发专项报告

- 时间：2026-12-07 02:19–02:40（UTC+8）
- 基线核实：RC1 标签 `rc1-midterm-20261207` → `fda81df`；B 组分支 `c06f089`；集成分支 `1ae32da`；Pages 候选 `c40f3bc`；main `c31d21d`（未改动）
- 测试分支：`test/round6-reliability`（从集成分支创建，所有测试使用独立数据库与合成 UUID）
- 约束：未对公网演示数据做破坏性测试；未合并 main；未改 A 组前端/C 组数据协议；未启用正式研究采集；未伪造真实用户数据

## 1. 真实复现的问题清单（均有修复前后证据）

| ID | 问题 | 复现方式（修复前实测） | 影响 | 修复 | 回归 |
| --- | --- | --- | --- | --- | --- |
| R6-1 | 非法环境变量被**静默忽略**，进程正常启动并使用默认值 | `RATE_LIMIT_PER_MINUTE=not-a-number` 启动 → 退出码 0，实际值 600 | 生产配置拼写错误/错误值无法被发现，行为与预期不符 | `config._int/_bool` 对非法值/越界值抛出带变量名的 `ValueError`（启动失败） | `tests/test_config_validation.py` 4 项；P4 错误配置项 |
| R6-2 | 数据库不可用时 **liveness 仍报 200**，无就绪检查 | 将研究库替换为同名目录 → `/api/health` 200；研究接口 500 | 监控/容器探针误判服务正常，数据层故障不可发现 | 新增 `GET /api/health/ready`（200 ready / 503 degraded，不泄漏路径）；`check_demo.ps1` 纳入就绪检查 | `tests/test_health_ready.py` 3 项；P4 SQLite 不可用项 |
| R6-3 | SQLite 写锁时研究接口等待约 5.5s 后返回 **通用 500** | 独立连接 `BEGIN IMMEDIATE` 持锁 → 写入等待 5.56s 后 500 | 客户端无法区分“依赖暂时忙”和“服务器 bug”，无重试提示 | middleware 将 `sqlite3.OperationalError`（locked/busy/unable to open）映射为 **503 + Retry-After: 5**，且不泄漏堆栈 | `tests/test_health_ready.py` 锁测试；P4 数据库写锁项 |

问题证据：`docs/evidence/round6/fault_baseline.json`（修复前）、`fault_injection.json`（修复后）。

## 2. 并发与负载测试（P1）

- 目标：本地隔离实例 `127.0.0.1:8050`（独立 SQLite、合成 UUID；每虚拟客户端独立 `X-Forwarded-For` 规避限流误判）
- 并发级别：1/5/10/20；连续稳定性：10 并发 × 15s
- 结果：**服务端错误 0，环境错误 0**；健康/四模块/档案读取 P95 ≤ 46ms；知识库提交（研究写入）P50 40→474ms、P95 56→1078ms（写请求随并发线性等待）
- 补充写入专项：30/50 并发各 30/50 次提交，**全部 200，无 database is locked**
- 连续 15s：**1347 请求全部成功，P95 200ms，P99 290ms，约 89.5 rps**
- 根因说明：SQLite 单写者 + `BEGIN IMMEDIATE` 串行化导致写请求排队，但未出现锁错误/数据竞争；未为“提高通过率”修改业务逻辑
- 证据：`docs/evidence/round6/concurrency.json` / `concurrency.md`

| 测试 | 并发 | 请求 | 成功 | 5xx | P95 |
| --- | --- | --- | --- | --- | --- |
| health | 1/5/10/20 | 160 | 160 | 0 | 18–28ms |
| content_read | 1/5/10/20 | 240 | 240 | 0 | 25–30ms |
| knowledge_submit_research_write | 1/5/10/20 | 160 | 160 | 0 | 56→1078ms |
| profile_read | 1/5/10/20 | 160 | 160 | 0 | 29–45ms |
| mixed_sqlite_read_write | 1/5/10/20 | 160 | 160 | 0 | 53–377ms |
| sustained_10_concurrency | 10×15s | 1347 | 1347 | 0 | 200ms |

## 3. 数据一致性专项（P2）

**23/23 PASS**（证据：`data_consistency.json` / `.md`）：
同一用户连续 3 次训练计数/事件/run_id 唯一；10 用户并发各 2 次训练互不串扰；拒绝同意可正常答题但**不产生研究记录**；撤回同意后记录被删除、档案清零；档案读取与事件写入并发无失败且计数准确；运行中在线备份 integrity=ok 且行数与运行库一致；停止→恢复备份→启动后数据与快照一致、integrity=ok、未混入拒绝用户数据。
未改变 C 组数据协议、同意语义与事件字段。

## 4. 生产安全检查（P3）

**28/28 PASS**（证据：`security.json` / `.md`），覆盖：
- `/docs`、`/redoc`、`/openapi.json` 生产模式 404；`env=production`
- CORS 仅放行 `https://orionfy.github.io`，拒绝未知来源；安全响应头 nosniff / DENY / no-referrer
- 无硬编码密钥/令牌（git 跟踪文件扫描）；日志不含匿名 UUID/Authorization/Bearer
- 导出接口无令牌/错误令牌均被拒绝（503）；研究档案缺少/非法 UUID 返回 422/400；未同意用户事件写入 403
- 数据库/备份文件未被 Git 跟踪（不会发布到 Pages）；runtime 目录被 .gitignore 忽略
- Docker 非 root 用户、持久卷 `/data`、Compose 仅绑定回环、无 privileged
- 限流对受限端点生效：同 IP 700 次请求出现 429（560 次）；健康检查按设计豁免限流

**已记录的残余风险（非失败项）**：
1. 限流按代理头识别客户端 IP；生产必须保持后端只监听 127.0.0.1 且仅信任本地反代（现有部署方式满足），不要直接公网暴露后端端口；
2. 研究档案以随机 UUID 作为伪匿名访问凭据（C 组设计，无 PII）；UUID 泄露可读取该标识对应记录，需在正式采集合规说明中声明；
3. 本地开发静态服务若直接从仓库根目录公开托管，可能暴露 `runtime/` 下 SQLite；GitHub Pages 只发布 Git 跟踪文件，不受影响；演示时不要将仓库根目录整体暴露公网。

## 5. 故障注入与恢复（P4）

**10/10 RECOVERED**（证据：`fault_injection.json` / `.md`）：
后端异常退出（杀监听进程→健康不可用→重启恢复、无重复监听）；SQLite 不可用（liveness 200 / readiness 503 / 研究接口 503+Retry-After→恢复文件后 ready）；数据库写锁（503+Retry-After，5.54s，释放后 200）；端口占用（启动退出 2、占用进程存活）；错误配置（退出 1，明确指出变量名）；损坏备份（恢复拒绝、原库哈希不变）；恢复失败保护（备份不存在/运行中恢复均拒绝，后端健康不受影响）；网络中断（5 客户端中途杀进程→5 个 ConnectError，重启后恢复、integrity=ok、无重复监听）；收尾清理端口释放。
**修复前基线**（`fault_baseline.json`）：数据库不可用时 health 仍 200、研究接口 500；写锁 5.56s 后 500 → 对应 R6-2/R6-3。

## 6. 实际修复代码与回归测试

修复文件：
- `theater-module/anti-fraud-game/config.py`：非法 env 值/越界值 fail-fast（R6-1）
- `theater-module/anti-fraud-game/research.py`：`check_ready()` 就绪检查（R6-2）
- `theater-module/anti-fraud-game/api.py`：新增 `GET /api/health/ready`（R6-2）
- `theater-module/anti-fraud-game/middleware.py`：SQLite 依赖故障映射 503 + Retry-After（R6-3）
- `scripts/check_demo.ps1`：纳入就绪检查
新增测试：`tests/test_config_validation.py`（4）、`tests/test_health_ready.py`（3）
新增测试工具（可复现）：`scripts/load_concurrency_check.py`、`scripts/data_consistency_check.py`、`scripts/security_prod_check.py`、`scripts/fault_injection_check.py`

**完整回归结果**（修复后）：
- 后端 pytest：**87 passed**（原 80 + 新增 7），`docs/evidence/round6/pytest_after_fix.txt`
- 知识库 × C 组数据链路（含重启恢复）：**28/28**，`knowledge_data_integration.md`
- 第四轮运维脚本：`check_demo` 退出 0（含新增就绪检查）；统一验收 PASS=10/FAIL=0/SKIP=1
- 第四轮启动/停止/备份/恢复脚本未出现回归（P4 全部使用真实脚本执行）
- 未修改 A 组前端、C 组数据协议/表结构/UUID/同意语义/事件字段；未删除任何失败用例

## 7. 未验证与边界

1. 未在真实多机/云服务器上做并发与故障注入（本机单进程隔离实例；Windows 本机 + WSL Linux 运行验证）；
2. 未做小时级长稳/浸泡测试与真实公网网络分区测试（网络中断用本地杀进程模拟）；
3. 限流阈值按默认 600/min 验证，未验证更高 QPS 调优；
4. 正式研究采集仍未启用，测试数据全部为合成 UUID/开发数据；
5. 正式 Pages 最小修复 PR #7 与 B 组 PR #6 仍待负责人授权合并；本轮未合并 main、未强推。
