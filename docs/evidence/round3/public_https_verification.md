# 公网 HTTPS 部署验收记录（B1）

- 执行时间：2026-12-06T21:52:55+08:00
- 公网地址：https://decide-representative-sussex-finding.trycloudflare.com
- 检查项：14 项，通过 14 项，失败 0 项
- 证书：TLS TLSv1.3，有效期至 Mar  3 23:00:34 2027 GMT，签发者 WE1

| 检查项 | 结果 | 证据 |
| --- | --- | --- |
| TLS 证书握手成功（开启证书校验） | ✅ 通过 | TLS TLSv1.3 / TLS_AES_256_GCM_SHA384 / 主体={'commonName': 'trycloudflare.com'} / 签发者=WE1 / 有效期至 Mar  3 23:00:34 2027 GMT |
| HTTPS 健康检查 200 | ✅ 通过 | HTTP 200 {'status': 'ok', 'service': 'fanzha-ark-api', 'version': '1.0.0', 'env': 'production', 'uptime_seconds': 27905, 'sessions': {'theater': 0, 'battle': 0, 'soup': 0}} |
| 生产模式运行（env=production） | ✅ 通过 | env=production |
| 公网 /api/scenarios 返回 9 条 | ✅ 通过 | HTTP 200，条数=9 |
| 公网 /api/battle/scenarios 返回 5 条 | ✅ 通过 | HTTP 200，条数=5 |
| 公网 /api/soup/puzzles 返回 6 条 | ✅ 通过 | HTTP 200，条数=6 |
| 公网 /api/knowledge/topics 返回 10 条 | ✅ 通过 | HTTP 200，条数=10 |
| 生产模式关闭 /docs | ✅ 通过 | HTTP 404 |
| 生产模式关闭 /redoc | ✅ 通过 | HTTP 404 |
| 生产模式关闭 /openapi.json | ✅ 通过 | HTTP 404 |
| 生产模式关闭 /api/games | ✅ 通过 | HTTP 404 |
| CORS 放行 GitHub Pages 来源 | ✅ 通过 | ACAO=https://orionfy.github.io |
| CORS 拒绝未知来源 | ✅ 通过 | ACAO=None |
| HTTP 自动跳转 HTTPS | ✅ 通过 | HTTP 301 Location=https://decide-representative-sussex-finding.trycloudflare.com/api/health |

```json
{
  "tls_version": "TLSv1.3",
  "cipher": "TLS_AES_256_GCM_SHA384",
  "subject": {
    "commonName": "trycloudflare.com"
  },
  "issuer": {
    "countryName": "US",
    "organizationName": "Google Trust Services",
    "commonName": "WE1"
  },
  "not_before": "Dec  3 22:13:51 2026 GMT",
  "not_after": "Mar  3 23:00:34 2027 GMT"
}
```