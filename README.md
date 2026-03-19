# 网易云点歌 QQ Bot

NoneBot2 插件，在 QQ 私聊中发送 `#歌名` 即可收到音乐卡片。优先搜索网易云音乐，搜不到自动 fallback 到 QQ 音乐。

## 功能

- 网易云音乐优先搜索，QQ 音乐 fallback
- 模糊匹配歌曲名（`difflib.SequenceMatcher`），找不到精确匹配时返回最接近的结果
- 自定义音乐卡片（`type=custom`），由 QQ 原生渲染
- 仅响应私聊（好友消息 + bot 自发消息）
- 每用户 5 秒冷却，防刷屏

## 架构

```
用户发送: #我爱你
       │
       ▼
┌──────────────┐   OneBot v11 WS   ┌──────────────────┐
│  NapCat      │ ◄────────────────► │    NoneBot2      │
│  (QQ 协议端)  │                    │                  │
└──────────────┘                    │  plugins/        │
                                    │  └─ music_search │
                                    └──────────────────┘
                                           │
                                    ┌──────┴──────┐
                                    ▼             ▼
                              网易云音乐API   QQ音乐API
```

## 项目结构

```
bot.py                          # NoneBot2 入口
plugins/music_search/
├── __init__.py                 # 命令处理器 + 冷却 + 自发消息支持
├── config.py                   # 常量配置（API URL、阈值、超时）
├── searcher.py                 # 双源搜索 + 模糊匹配（无 NoneBot2 依赖）
└── card.py                     # 构建自定义音乐卡片（无 NoneBot2 依赖）
tests/
├── test_searcher.py            # 搜索和匹配测试
├── test_card.py                # 卡片构建测试
└── test_plugin.py              # 插件逻辑测试
```

## 快速开始

### 前置条件

- Python 3.10+
- Docker（运行 NapCat）
- 一个 QQ 号作为 bot

### 1. 部署 NapCat

```bash
docker run -d --name napcat \
  -p 3001:3001 -p 6099:6099 \
  mlikiowa/napcat-docker:latest
```

> 国内拉不了 Docker Hub 的话用 DaoCloud 镜像：`m.daocloud.io/docker.io/mlikiowa/napcat-docker:latest`

登录 NapCat WebUI（`http://127.0.0.1:6099/webui`）完成 QQ 扫码登录。

NapCat 配置中需开启：
- `reportSelfMessage: true`（上报 bot 自发消息）
- WebSocket 监听端口 3001

### 2. 安装依赖

```bash
python -m venv .venv
source .venv/bin/activate       # fish: source .venv/bin/activate.fish
pip install -e ".[dev]"
```

### 3. 配置环境

```bash
cp .env.example .env
```

编辑 `.env`，确认 WebSocket 地址指向 NapCat：

```env
DRIVER=~fastapi+~websockets
HOST=127.0.0.1
PORT=8080
COMMAND_START=["#"]
ONEBOT_WS_URLS=["ws://127.0.0.1:3001"]
```

### 4. 启动

```bash
python bot.py
```

用另一个 QQ 号给 bot 私聊发 `#我爱你`，即可收到音乐卡片。

## 测试

```bash
python -m pytest tests/ -v                                    # 运行所有测试
python -m pytest tests/ --cov=plugins --cov-report=term-missing  # 查看覆盖率
```

## 配置项

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `SEARCH_LIMIT` | 20 | 每次搜索返回的候选歌曲数 |
| `MATCH_THRESHOLD` | 0.4 | 模糊匹配阈值（低于此值视为无精确匹配） |
| `COOLDOWN_SECONDS` | 5 | 每用户冷却时间（秒） |
| `REQUEST_TIMEOUT` | 10 | API 请求超时（秒） |

配置位于 `plugins/music_search/config.py`。

## 注意事项

- NapCat 和桌面 QQ 不能同时登录，测试时用手机 QQ 或另一个号
- 网易云和 QQ 音乐使用的是非官方 API，可能随时变更
- 第三方 QQ 协议端存在被封号风险，建议使用小号

## 技术栈

- [NoneBot2](https://nonebot.dev/) + [OneBot v11 适配器](https://github.com/nonebot/adapter-onebot)
- [NapCat](https://github.com/NapNeko/NapCatQQ) — QQ 协议端
- [httpx](https://www.python-httpx.org/) — 异步 HTTP 客户端
- [pytest](https://docs.pytest.org/) + [respx](https://lundberg.github.io/respx/) — 测试

## License

MIT
