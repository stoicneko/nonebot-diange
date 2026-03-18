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
│  Lagrange.Core  │ ◄──────────────────► │    NoneBot2      │
│  (协议端)        │    WebSocket         │                  │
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
| Lagrange.Core | QQ 协议端，负责登录和收发消息 |
| NoneBot2 | 消息事件处理框架，通过 OneBot v11 适配器连接 Lagrange |
| 点歌插件 | 核心业务逻辑：解析命令、搜索歌曲、模糊匹配、发送音乐卡片 |

### 数据流

1. 用户在 QQ 对话中发送 `#点歌 我爱你`
2. Lagrange.Core 收到消息，通过 WebSocket 转发给 NoneBot2
3. NoneBot2 匹配到点歌插件的命令处理器
4. 插件提取关键词 `我爱你`
5. 插件调用网易云音乐搜索 API，获取候选歌曲列表（前 20 条）
6. 使用模糊匹配算法（`difflib.SequenceMatcher`）对歌曲名排序，选出最相似的
7. 构造 OneBot 音乐消息段 `MessageSegment.music("163", song_id)`
8. NoneBot2 通过 OneBot 协议发送给 Lagrange
9. Lagrange 将音乐卡片发送到 QQ 对话中

## 触发与交互

- **命令格式**：`#点歌 <关键词>`
- **作用域**：群聊 + 私聊
- **成功**：回复音乐卡片
- **失败**：回复文字 "没有找到匹配的歌曲"

## 搜索与匹配

### 网易云音乐 API

- **端点**：`https://music.163.com/api/search/get`
- **参数**：`s=关键词&type=1&limit=20`
- **返回**：歌曲列表，包含 id、name、artists 等字段

### 模糊匹配算法

使用 Python 标准库 `difflib.SequenceMatcher`：

1. 对每首歌的名称与关键词计算相似度 `ratio()`
2. 按相似度降序排列
3. 取相似度最高的歌曲
4. 如果最高相似度低于阈值（0.3），视为无匹配结果

选择 `difflib` 而非第三方库（如 fuzzywuzzy）的理由：标准库零依赖，对中文短文本的匹配效果足够。

## 技术栈

| 组件 | 技术 |
|------|------|
| QQ 协议端 | Lagrange.Core（WSL 兼容，无需 GUI） |
| 机器人框架 | NoneBot2 + nonebot-adapter-onebot |
| 插件语言 | Python 3.10+ |
| HTTP 请求 | httpx（NoneBot2 已内置依赖） |
| 模糊匹配 | difflib（Python 标准库） |
| 包管理 | pip + venv |

## 项目结构

```
wyy/
├── bot.py                  # NoneBot2 入口
├── .env                    # NoneBot2 环境配置
├── pyproject.toml          # 项目依赖
└── plugins/
    └── music_search/
        ├── __init__.py     # 插件入口，注册命令处理器
        ├── searcher.py     # 网易云搜索 + 模糊匹配
        └── config.py       # 插件配置（触发词、匹配阈值等）
```

## 配置

`.env` 文件：

```env
DRIVER=~fastapi+~websockets
HOST=127.0.0.1
PORT=8080
ONEBOT_WS_URLS=["ws://127.0.0.1:8081/onebot/v11/ws"]
```

`plugins/music_search/config.py`：

```python
COMMAND_PREFIX = "#点歌"
SEARCH_LIMIT = 20
MATCH_THRESHOLD = 0.3
```

## 部署依赖

1. **.NET Runtime** — Lagrange.Core 运行所需
2. **Python 3.10+** — NoneBot2 运行所需
3. **Lagrange.Core** — 需单独下载并配置 QQ 登录

## 错误处理

| 场景 | 行为 |
|------|------|
| 网易云 API 请求失败 | 回复 "搜索失败，请稍后重试" |
| 无匹配结果（相似度低于阈值） | 回复 "没有找到匹配的歌曲" |
| 关键词为空 | 回复 "请输入歌曲关键词，例如：#点歌 我爱你" |

## 测试策略

- **单元测试**：模糊匹配逻辑（给定歌曲列表和关键词，验证排序结果正确）
- **单元测试**：网易云 API 响应解析（mock HTTP 响应，验证字段提取正确）
- **集成测试**：命令解析 + 搜索 + 匹配的完整流程（mock API 响应）
- **覆盖率目标**：80%+
