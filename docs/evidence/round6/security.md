# P3 生产安全检查报告（隔离实例 + 仓库只读扫描）

- 时间：2026-12-07T02:24:53+08:00
- 目标：`http://127.0.0.1:8050`（production 模式；仅本地防御性检查，未对公网做攻击性测试）
- 结果：**28 PASS / 0 FAIL**

| 检查项 | 结果 | 详情 |
| --- | --- | --- |
| 生产模式关闭 /docs | PASS | HTTP 404 |
| 生产模式关闭 /redoc | PASS | HTTP 404 |
| 生产模式关闭 /openapi.json | PASS | HTTP 404 |
| 健康接口报告 production | PASS | env=production |
| CORS 放行 GitHub Pages | PASS | ACAO=https://orionfy.github.io |
| CORS 拒绝未知来源 | PASS | ACAO=None |
| 安全响应头 x-content-type-options | PASS | actual=nosniff |
| 安全响应头 x-frame-options | PASS | actual=DENY |
| 安全响应头 referrer-policy（no-referrer 或 strict-origin） | PASS | actual=no-referrer |
| 错误响应不暴露服务器路径/堆栈 | PASS | leaks=无 |
| 导出接口无令牌被拒绝 | PASS | HTTP 503: {"detail":"导出未配置"} |
| 导出接口错误令牌被拒绝 | PASS | HTTP 503: {"detail":"导出未配置"} |
| 导出接口不会返回任意数据 | PASS | 只有正确令牌才应 200 |
| 研究档案缺少匿名标识被拒绝 | PASS | HTTP 422: {"detail":[{"loc":["header","x-anonymous-id"],"msg":"Field required","type":"missing"}],"request_id":"15ae61c3-b693-42bb |
| 研究档案非法匿名标识被拒绝 | PASS | HTTP 400: {"detail":"需要随机 UUID v4 标识"} |
| 随机 UUID 无法读取他人真实记录（未同意时为空档案） | PASS | HTTP 200, training_count=0 |
| 未同意用户事件写入被拒绝或无记录 | PASS | HTTP 403: {"detail":"训练事件仅由服务器记录；自查请使用版本化测评接口"} |
| 仓库跟踪文件中未发现硬编码密钥/令牌 | PASS | findings=无 |
| 数据库/备份文件未被 Git 跟踪（不会发布到 Pages） | PASS | tracked=无 |
| runtime 演示数据目录已被 .gitignore 忽略 | PASS | check-ignore exit=0 |
| 访问日志不记录匿名 UUID/请求体 | PASS | uuid_in_log=False |
| 日志不包含导出令牌/Authorization 头 | PASS | 日志中未出现 Authorization/Bearer |
| Dockerfile 使用非 root 用户 | PASS | USER app 存在 |
| Dockerfile 无内置密钥且使用持久卷目录 | PASS | 持久卷路径存在 |
| Compose 仅绑定回环端口并挂载数据卷 | PASS | 绑定与卷存在 |
| Compose 未使用 privileged/host 网络 | PASS | 无特权配置 |
| 开发静态服务可能暴露 runtime 数据（仅本地风险，需注意不公网暴露目录） | PASS | 本地演示目录存在数据文件；GitHub Pages 仅发布 Git 跟踪文件 |
| 限流对同 IP 高频请求生效（受限端点出现 429） | PASS | 429 数量=560，200 数量=140，其他=0 |