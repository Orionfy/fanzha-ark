# PR #7 / #8 / #9 兼容性分析（B 组技术验证）

- 分析时间：2026-12-07（12月8日交接材料）
- 基线：集成分支 `integration/midterm-abc` @ `334adbb`；`main c31d21d`；`api-config.js` 统一地址（当前隧道）
- 方法：真实 `git` 拉取 PR head；用 merge-base 计算 PR 实际变更（避免分支基于旧主线导致的“伪差异”）；在临时 worktree 做**不提交、不推送**的合并模拟；关键路径用真实浏览器/测试验证。B 组未合并任何 PR。

## 1. PR 基本信息（GitHub API 实测）

| PR | head 分支/commit | base | 变更文件数 | GitHub mergeable |
| --- | --- | --- | --- | --- |
| #7 | `release/pages-api-config-rc1` @ `c40f3bc` | `main c31d21d` | 9 | clean |
| #8 | `feature/c-group-data` @ `6db034f` | `integration/midterm-abc @ 334adbb` | 5 | clean |
| #9 | `a/self-check-feedback-only-1207` @ `d1af1ee` | `integration/midterm-abc @ 334adbb` | 4 | clean |
| #6（B） | `b-group/backend-deploy` @ `334adbb` | `main c31d21d` | — | clean |

> 注意：直接 `git diff integration..PR#8` 会显示大量删除，原因是 PR #8 分支基于较早的 C 分支（merge-base `46f95b3`）；按 merge-base 计算，PR #8 真实变更为 5 个文件、+184/−78，与 GitHub 页面一致。

## 2. 合并模拟（临时 worktree，未提交推送）

| 模拟 | 结果 | 冲突文件 |
| --- | --- | --- |
| `integration 334adbb` + PR #9 | **无冲突** | 无 |
| `integration 334adbb` + PR #8 | **无冲突** | 无 |
| `integration 334adbb` + PR #9 + PR #8（候选合并树） | **无冲突** | 无 |

PR #9 变更文件：`index.html`、`shared/ark-midterm.js`、`shared/ark-progress.js`、`tests/ark-progress.test.cjs`。
PR #8 变更文件：`C_GROUP_DATA.md`、`tests/browser_research_smoke.py`、`tests/fixtures/synthetic-research-example.csv`、`theater-module/anti-fraud-game/research.py`、`tests/test_research.py`。
两者文件集合**互不重叠**，且都不涉及 B 组的 `api-config.js`/模块 `api.js`，因此与 PR #7 的前端接线文件也不重叠。

## 3. 关键兼容性验证（真实执行）

| 检查项 | 结果 | 证据 |
| --- | --- | --- |
| A 组 6 道情境题保持不变 | 6 题；与基线问题块逐字一致（`question block identical: True`） | 本轮执行输出；A 组 PR#9 仅改保存/展示逻辑 |
| A 组即时反馈 | 浏览器答完 6 题显示“答对 6 / 6 题” | `candidate_browser_check.md` |
| A 组自测不写本地档案 | localStorage 无 `assessment` 记录 | 同上 |
| A 组自测不提交服务端 | 无 `/api/research/assessment` 网络请求 | 同上 |
| 本地练习档案与服务端研究档案分离 | 首页档案只显示本地练习；服务端档案经知识库链路单独读取 | 同上 |
| A 组前端测试 | 6 项通过（`ark-progress` 5 + `research-client` 1） | 本轮执行；PR#9 合并树 |
| C 组后端测试 | 5 项通过（`tests/test_research.py`，PR#8 合并树） | 本轮执行 |
| 知识库答题 + 知情同意 + 服务端研究记录 | 浏览器完成 5 题、同意生效、服务端 `knowledge started=1 completed=1`；刷新 UUID 稳定 | `candidate_browser_check.md` |
| C 组 PR#8 语义：assessment 不进研究档案 | `POST /api/research/assessment` → `recorded=false`；`profile.latest_assessment=None`、`training_count=0` | 候选后端 8060 实测；`candidate_browser_check.md` |
| 四模块统一 API 配置 | 四模块页面均加载 `api-config.js`；真实请求指向候选 API（无回环） | `candidate_browser_check.md` |
| 候选树浏览器总结果 | **21/21 PASS** | `candidate_browser_check.json/.md` |

候选树说明：`integration 334adbb + PR#9 + PR#8` 的本地试验合并树（`tmp/candidate1208`，**仅本地、未推送、未合并**）；后端用独立数据库 `runtime/handover1208/candidate.sqlite3` 在 8060 启动，静态前端 5600；正式演示实例（8000）未参与写入。

## 4. PR #7 与集成/其他 PR 的关系与建议

- PR #7 的目标是 `main`：给正式 Pages 接入统一 API 配置（9 文件）。与 PR #8/#9 的文件集合**无重叠**，单独合并互不冲突；
- 但 PR #7 的 9 个文件与**集成分支已有版本**重叠（集成分支已包含统一配置且额外含 C 研究客户端/脚本顺序），因此：
  - **方案 A（12月9日前只修正式 Pages）**：评审合并 PR #7 到 main（需负责人授权），与 #8/#9 不冲突；Pages 更新后按 PR #7 描述复验；
  - **方案 B（以集成分支发布）**：先合并 PR #8/#9 到集成分支（B 组可配合重启后端验证），再以集成分支为发布候选；此时 **PR #7 应视作已被集成分支覆盖，不应再次合并**（否则 9 文件冲突，应以集成分支版本为准）；
- 任何合并/发布均需项目负责人授权；B 组本轮不合并、不强推。

## 5. 依赖与风险提示

1. PR #8 修改了后端 `research.py`（assessment 不写入、profile/export 排除 assessment）。**当前运行后端（334adbb）尚未包含此改动**；若 12月9日采用 PR #8 语义验收，B 组需在 C 组/负责人确认后按合并后的集成分支重启后端并复验；
2. PR #9 已不向服务端提交 assessment，因此当前运行后端即使仍保留旧 assessment 逻辑，也不会被 A 组自测触发写入（浏览器验证无该请求）；
3. 正式研究采集继续关闭（`ark-research-mode=development`，导出令牌未配置 → 503 属预期）；
4. 临时隧道地址可能变化；变化时只改 `api-config.js` 并通知 A/C 组，不改变 C 数据协议。
