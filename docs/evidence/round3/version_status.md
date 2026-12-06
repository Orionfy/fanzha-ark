# 第三轮版本状态核查报告（真实 git + GitHub API）

- 核查时间：2026-12-06T21:58:55+08:00
- 当前检出：`integration/midterm-abc` @ `05e61ac`
- 工作区：有未提交修改

## 分支版本

| ref | commit | 提交信息 | 提交时间 |
| --- | --- | --- | --- |
| main | `c31d21d` | Release approved Ark V11 frontend | 2026-12-06 13:38:59 +0800 |
| b-group/backend-deploy | `eead9f9` | docs: 补记第二轮最终 Git/PR 状态（与集成分支一致） | 2026-12-06 14:21:30 +0800 |
| integration/midterm-abc | `05e61ac` | Merge remote-tracking branch 'origin/b-group/backend-deploy' into integration/midterm-abc | 2026-12-06 14:21:37 +0800 |
| origin/main | `c31d21d` | Release approved Ark V11 frontend | 2026-12-06 13:38:59 +0800 |
| origin/b-group/backend-deploy | `eead9f9` | docs: 补记第二轮最终 Git/PR 状态（与集成分支一致） | 2026-12-06 14:21:30 +0800 |
| origin/integration/midterm-abc | `05e61ac` | Merge remote-tracking branch 'origin/b-group/backend-deploy' into integration/midterm-abc | 2026-12-06 14:21:37 +0800 |
| origin/dot/ark-midterm-a | `bbf0e53` | style: streamline homepage and prioritize training entry | 2026-12-05 20:24:14 +0800 |
| origin/feature/c-group-data | `46f95b3` | feat: complete consent-gated research data and validation | 2026-12-06 10:07:30 +0800 |

## 与 main 的差异

| 对比 | 提交数 | 变更 |
| --- | --- | --- |
| main_to_integration | 29 | 101 files changed, 20532 insertions(+), 508 deletions(-) |
| main_to_b_branch | 14 | 90 files changed, 19144 insertions(+), 58 deletions(-) |
| main_to_A_branch | 3 | 18 files changed, 348 insertions(+), 839 deletions(-) |
| main_to_C_branch | 1 | 36 files changed, 1417 insertions(+), 975 deletions(-) |
| integration_contains_A_tip | — | True |
| integration_contains_C_tip | — | True |
| integration_contains_main_tip | — | True |
| main_contains_B_branch | — | False |
| local_main_behind_origin | — | 0 |

## Pull Request

| PR | 状态 | 提交/文件 | head → base | 可合并 | URL |
| --- | --- | --- | --- | --- | --- |
| PR#5 | Draft | 3/18 | `bbf0e53e` → `ec85032b` | False (dirty) | https://github.com/Orionfy/fanzha-ark/pull/5 |
| PR#6 | open | 14/90 | `eead9f9c` → `c31d21d2` | True (clean) | https://github.com/Orionfy/fanzha-ark/pull/6 |
| C 组分支 PR | 无 | — | `origin/feature/c-group-data` | — | — |

## 结论（自动生成，供负责人决策）

- main **未包含** B 组分支/集成分支改动，等待评审合并。
- 集成分支包含 main：True；包含 A 组最新分支：True；包含 C 组数据分支：True。
- 未执行任何合并、变基或强制推送操作。