# 反诈方舟演示环境配置模板（复制为 runtime/demo/env.psd1 后按需修改；该文件不入库）
# 说明：scripts/demo_common.ps1 会先加载本模板默认值，再加载 runtime/demo/env.psd1 覆盖。
@{
    # 后端监听
    BackendPort      = 8000
    BackendHost      = "127.0.0.1"
    AppEnv           = "production"     # production = 关闭 /docs 与 /api/games
    TrustProxyHeaders = 1               # 经隧道/反代时按真实客户端 IP 限流

    # 数据与日志（相对仓库根目录，也可写绝对路径）
    DataDir          = "runtime\demo\data"
    ResearchDbFile   = "research.sqlite3"
    ResearchMode     = "development"    # 演示/开发数据；formal 需合规确认，本脚本不启用
    SeedFromLegacy   = 1                # 首次启动时若演示库不存在，可从 runtime\public_research.sqlite3 复制历史演示数据

    # 运行目录
    LogDir           = "runtime\demo\logs"
    PidDir           = "runtime\demo\pids"
    BackupDir        = "runtime\demo\backups"
    KeepBackups      = 10

    # 前端静态服务（仅 check 脚本提示使用，不自动启动）
    FrontendPort     = 5500
    FrontendUrl      = "http://127.0.0.1:5500"

    # 健康检查
    HealthTimeoutSec = 45
    HealthIntervalMs = 500

    # CORS（演示前端来源；按实际域名调整，生产不要留通配符）
    CorsOrigins      = "https://orionfy.github.io,http://localhost:5500,http://127.0.0.1:5500"
}
