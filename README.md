# TimeTraceServer

[![CI](https://github.com/sowidy/TimeTraceServer/actions/workflows/ci.yml/badge.svg)](https://github.com/sowidy/TimeTraceServer/actions/workflows/ci.yml)

TimeTrace 的服务端：FastAPI + MySQL 自托管服务，接收客户端上传的应用 / 网站使用数据，
汇总后按订阅发送每日 / 每周报告邮件。

它是 TimeTrace 三个独立仓库之一：

- **服务端**（本仓库，`sowidy/TimeTraceServer`）—— 接收数据、查数据、发报告邮件。
- **客户端**（[`sowidy/TimeTrace`](https://github.com/sowidy/TimeTrace)）——
  Windows 桌面程序，采集本机使用时长，打包成 `TimeTrace.exe`。
- **安卓端**（[`sowidy/AppTimeTrace`](https://github.com/sowidy/AppTimeTrace)）——
  Android 应用，同样向服务端上传使用数据。

## 快速开始

```bash
pip install -r server/requirements.txt
cd server
uvicorn app:app --host 0.0.0.0 --port 8000
```

建库、配置 `.env`、开放端口、反向代理等完整步骤见
[server/README.md](server/README.md#部署) 与
[server/deploy/README.md](server/deploy/README.md)。

## 目录结构

```
TimeTraceServer/
├── server/    FastAPI 服务端（部署时以 server/ 为根）→ server/README.md
└── tests/     服务端单元测试
```

`server/` 是一棵导入树的根，包内一律用「以 `server/` 为起点」的绝对导入，
不写相对导入（`from db import users`）。
写错了不会报错，只会静默坏掉，所以 `server/README.md` 里单独讲了这件事。

`tests/` 里的引导代码（`tests/__init__.py`）把 `server/` 加进
`sys.path`，所以测试代码能直接导入服务端模块。邮件图表 / 时间线测试在
`server/tests/` 里，从 `server/` 目录内运行。

## 测试

```bash
.venv/Scripts/python.exe -m unittest discover -s tests -t . -v
cd server && ../.venv/Scripts/python.exe -m unittest discover -s tests -v
.venv/Scripts/python.exe -m compileall -q server tests
```

> 用仓库根目录那个 `.venv` 里的 Python。

## 隐私与认证

数据存在你自建的 MySQL 里，不会转给第三方。网站与时间线接口使用设备 Bearer 凭据；
旧版基础接口仍使用设备 ID 作为访问凭据，因此设备 ID 和令牌都不应分享。
`DELETE /api/v1/device-data/{user_key}`（设备 Bearer 令牌校验）可删除一台设备
的全部数据。发件走的是你自己配置的 SMTP 账号，不经任何第三方分析服务。
细节见 [server/README.md](server/README.md)。

## License

本项目新增贡献使用 [MIT License](LICENSE)。上游来源、原始版权和第三方依赖许可见
[NOTICE](NOTICE)、[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) 和 [licenses/](licenses/)。
`DABIAN-afk/usagetime` 的 README 声明 MIT，但完整上游许可记录仍待补齐。
