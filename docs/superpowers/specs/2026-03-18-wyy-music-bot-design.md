# 网易云点歌 QQ 机器人 — 设计文档

## 概述

一个 QQ 机器人插件，用户在 QQ 对话中输入 `#点歌 <关键词>`，机器人搜索网易云音乐中歌曲名最接近关键词的歌曲，以 QQ 富文本音乐卡片的形式回复。

## 使用场景

用歌曲名代替文字消息。想表达"我爱你"，输入 `#点歌 我爱你`，机器人回复一张《我爱你》的音乐卡片。支持群聊和私聊。

## 架构

```
用户在QQ对话中发送:  #点歌 我爱你
         │
         ▼
┌─────────────────┐     OneBot v11      ┌──────────────────┐
│   协议端         │ ◄──────────────────► │    NoneBot2      │
│  (NapCat 等)     │    WebSocket         │                  │
│  处理QQ协议      │                     │  ┌──────────────┐│
└─────────────────┘                     │  │ 点歌插件      ││
                                        │  │              ││
                                        │  │ 1.解析关键词  ││
                                        │  │ 2.搜索网易云  ││
                                        │  │ 3.模糊匹配    ││
                                        │  │ 4.发音乐卡片  ││
                                        │  └──────────────┘│
                                        └──────────────────┘
                                               │
                                               ▼
                                     网易云音乐搜索API
                                  (music.163.com/api/search)
```

### 组件

| 组件 | 职责 |
|------|------|
| QQ 协议端 | 负责 QQ 登录和收发消息（推荐 NapCat，备选 Lagrange.Core） |
| NoneBot2 | 消息事件处理框架，通过 OneBot v11 适配器连接协议端 |
| 点歌插件 | 核心业务逻辑：解析命令、搜索歌曲、模糊匹配、发送音乐卡片 |

### 协议端选择

| 框架 | 优点 | 缺点 | WSL 可用 |
|------|------|------|----------|
| **NapCat** | 活跃维护，Docker 支持，社区大 | 需要 NTQQ（可通过 Docker 无头运行） | Docker 模式可用 |
| Lagrange.Core | 纯协议实现，轻量无 GUI | 已归档停止维护，协议可能过期 | 原生可用 |

**推荐 NapCat**：活跃维护，协议更新及时。Lagrange.Core 已于 2025 年 10 月归档，存在协议失效风险。

> **风险说明**：所有第三方 QQ 协议端都依赖逆向工程，腾讯协议变更可能导致失效。建议关注协议端社区动态，及时更新。

### 数据流

1. 用户在 QQ 对话中发送 `#点歌 我爱你`
2. 协议端收到消息，通过 WebSocket 转发给 NoneBot2
3. NoneBot2 匹配到点歌插件的命令处理器
4. 插件提取关键词 `我爱你`
5. 插件调用网易云音乐搜索 API（POST 请求），获取候选歌曲列表（前 20 条）
6. 使用模糊匹配算法（`difflib.SequenceMatcher`）对歌曲名排序，选出最相似的
7. 构造 OneBot 自定义音乐消息段（提供 url、audio、title、content、image）
8. NoneBot2 通过 OneBot 协议发送给协议端
9. 协议端将音乐卡片发送到 QQ 对话中

## 触发与交互

- **命令格式**：`#点歌 <关键词>`
- **NoneBot2 注册方式**：`.env` 配置 `COMMAND_START=["#"]`，插件使用 `on_command("点歌")`
- **作用域**：群聊 + 私聊
- **冷却**：同一用户 5 秒内只能触发一次，避免刷屏和 API 滥用
- **成功**：回复音乐卡片
- **失败**：回复文字提示（见错误处理）

## 搜索与匹配

### 网易云音乐 API

- **端点**：`https://music.163.com/api/search/get`
- **方法**：POST
- **Content-Type**：`application/x-www-form-urlencoded`
- **必须的请求头**：`Referer: https://music.163.com`
- **请求体**：`s=关键词&type=1&limit=20&offset=0`
- **超时**：10 秒

> **注意**：这是非官方逆向 API，无稳定性保证，可能随时变更。

**响应结构示例**：

```json
{
  "result": {
    "songs": [
      {
        "id": 12345,
        "name": "我爱你",
        "artists": [{"name": "陈百强"}],
        "album": {
          "name": "一生何求",
          "picUrl": "https://p1.music.126.net/xxx.jpg"
        }
      }
    ],
    "songCount": 100
  },
  "code": 200
}
```

### 模糊匹配算法

使用 Python 标准库 `difflib.SequenceMatcher`：

1. 对每首歌的名称与关键词计算相似度 `ratio()`
2. 按相似度降序排列
3. 取相似度最高的歌曲
4. 如果最高相似度低于阈值（0.4），视为无匹配结果

选择 `difflib` 而非第三方库（如 fuzzywuzzy）的理由：标准库零依赖，对中文短文本的匹配效果足够。

> 阈值 0.4 需通过实际搜索结果校验调优。

### 音乐卡片构造

使用 OneBot v11 的 **自定义音乐卡片** 类型，避免依赖协议端的 MusicSignServer：

```python
MessageSegment(
    type="music",
    data={
        "type": "custom",
        "url": f"https://music.163.com/song?id={song_id}",
        "audio": f"https://music.163.com/song/media/outer/url?id={song_id}.mp3",
        "title": song_name,
        "content": artist_name,
        "image": album_pic_url,
    }
)
```

字段说明：
- `url`：点击卡片跳转的链接
- `audio`：音乐播放直链
- `title`：卡片标题（歌曲名）
- `content`：卡片描述（歌手名）
- `image`：卡片封面（专辑图）

## 技术栈

| 组件 | 技术 |
|------|------|
| QQ 协议端 | NapCat（Docker 模式，WSL 兼容） |
| 机器人框架 | NoneBot2 + nonebot-adapter-onebot |
| 插件语言 | Python 3.10+ |
| HTTP 请求 | httpx.AsyncClient（NoneBot2 已内置依赖） |
| 模糊匹配 | difflib（Python 标准库） |
| 包管理 | pip + venv |

## 项目结构

```
wyy/
├── bot.py                  # NoneBot2 入口
├── .env                    # NoneBot2 环境配置（已 gitignore）
├── .env.example            # 环境配置模板
├── pyproject.toml          # 项目依赖
├── .gitignore
└── plugins/
    └── music_search/
        ├── __init__.py     # 插件入口，注册命令处理器 + 冷却
        ├── searcher.py     # 网易云搜索 + 模糊匹配
        └── config.py       # 插件配置（匹配阈值、冷却时间等）
```

## 配置

`.env.example`：

```env
DRIVER=~fastapi+~websockets
HOST=127.0.0.1
PORT=8080
COMMAND_START=["#"]
ONEBOT_WS_URLS=["ws://127.0.0.1:3001/onebot/v11/ws"]
```

`plugins/music_search/config.py`：

```python
SEARCH_LIMIT = 20
MATCH_THRESHOLD = 0.4
COOLDOWN_SECONDS = 5
REQUEST_TIMEOUT = 10
```

## 部署依赖

1. **Docker** — NapCat 运行所需（WSL 中安装 Docker Desktop 或 docker-ce）
2. **Python 3.10+** — NoneBot2 运行所需
3. **NapCat** — 通过 Docker 部署，配置 QQ 登录

## 错误处理

| 场景 | 行为 |
|------|------|
| 网易云 API 请求失败/超时 | 回复 "搜索失败，请稍后重试" |
| API 返回非 200 状态码 | 回复 "搜索失败，请稍后重试" |
| 无匹配结果（相似度低于阈值） | 回复 "没有找到匹配的歌曲" |
| 关键词为空 | 回复 "请输入歌曲关键词，例如：#点歌 我爱你" |
| 冷却中 | 忽略请求（不回复） |

## 已知限制

- 网易云 VIP 专属歌曲可能无法播放，但卡片仍会展示。暂不过滤，后续可根据 `fee` 字段优化。
- 网易云搜索 API 为非官方接口，可能随时变更。
- 第三方 QQ 协议端存在被封禁风险，建议使用小号。

## 测试策略

- **单元测试**：模糊匹配逻辑（给定歌曲列表和关键词，验证排序结果正确）
- **单元测试**：网易云 API 响应解析（mock HTTP 响应，验证字段提取正确）
- **单元测试**：音乐卡片消息构造（验证字段完整性）
- **集成测试**：命令解析 + 搜索 + 匹配的完整流程（mock API 响应）
- **覆盖率目标**：80%+
