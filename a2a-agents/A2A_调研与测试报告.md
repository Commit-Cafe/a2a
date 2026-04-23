# A2A Protocol 调研与测试报告

> 调研日期：2026-04-23 | 环境：Windows / Python 3.12 | 作者：用户 + AI 协作

---

## 一、A2A 协议概述

### 1.1 什么是 A2A

A2A（Agent-to-Agent）协议是一个开放标准，最初由 Google 开发，现已捐赠给 Linux Foundation。旨在让不同框架、不同供应商构建的 AI Agent 能够通过标准化协议互相通信和协作。

- **协议版本**：v1.0.0（发布于 2026-03-12）
- **官方仓库**：https://github.com/a2aproject/A2A （规范定义）
- **Python SDK**：https://github.com/a2aproject/a2a-python
- **示例代码**：https://github.com/a2aproject/a2a-samples
- **官方文档**：https://a2a-protocol.org/latest/

### 1.2 A2A 与 MCP 的关系

| 协议 | 通信方向 | 定位 |
|------|---------|------|
| **MCP** (Model Context Protocol) | Agent → 工具 | 标准化 Agent 如何连接工具、API 和资源 |
| **A2A** (Agent-to-Agent) | Agent → Agent | 标准化 Agent 之间如何发现、通信和协作 |

两者互补：MCP 管 Agent 调工具，A2A 管 Agent 之间互相对话。

### 1.3 协议三层架构

```
┌──────────────────────────────────────────────┐
│  Layer 3: Protocol Bindings（协议绑定）         │
│  JSON-RPC / gRPC / HTTP-REST 的具体映射        │
├──────────────────────────────────────────────┤
│  Layer 2: Abstract Operations（抽象操作）       │
│  Agent 必须支持的基本能力和行为                  │
├──────────────────────────────────────────────┤
│  Layer 1: Canonical Data Model（数据模型）      │
│  协议无关的核心数据结构和消息格式 (Protobuf)      │
└──────────────────────────────────────────────┘
```

### 1.4 核心交互模式

| 模式 | 说明 |
|------|------|
| 同步请求/响应 | 标准一问一答 |
| 流式传输 (SSE) | 实时逐块返回 |
| 异步推送通知 | 长时间任务的回调通知 |

---

## 二、技术栈与依赖

### 2.1 使用的 SDK 和框架

| 组件 | 版本 | 说明 |
|------|------|------|
| **a2a-sdk** | 1.0.1 | A2A 官方 Python SDK |
| **protobuf** | 5.29.6 | Protocol Buffers 运行时 |
| **httpx** | 0.28.1 | 异步 HTTP 客户端 |
| **uvicorn** | 0.44.0 | ASGI 服务器 |
| **starlette** | - | Web 框架（A2A SDK 依赖） |
| **gradio** | 6.13.0 | Web 前端界面 |
| **python-dotenv** | - | 环境变量管理 |

### 2.2 使用的模型

| Agent | 模型 | API 端点 | 接入方式 |
|-------|------|---------|---------|
| Claude Agent | claude-opus-4-6 | https://cc-vibe.com/v1/messages | 中转站代理 |
| GLM Agent | glm-5.1 | https://open.bigmodel.cn/api/coding/paas/v4 | 智谱官方直连 |

---

## 三、项目架构

### 3.1 目录结构

```
D:\trae_Dproject3\a2a-agents\
├── .env                          # API Keys & 端口配置
├── .gitignore
├── pyproject.toml                # 项目依赖声明
├── run.py                        # 一键启动脚本（Agent + Web UI）
├── chat.py                       # 终端聊天脚本（单 Agent 对话）
├── web_ui.py                     # Gradio Web 前端界面
├── agents/
│   ├── proto_compat.py           # Protobuf 兼容性补丁
│   ├── claude_agent/
│   │   ├── __init__.py
│   │   ├── __main__.py           # Claude Agent 服务端（端口 10000）
│   │   └── agent_executor.py     # Claude API 调用 + 自定义 System Prompt
│   └── glm_agent/
│       ├── __init__.py
│       ├── __main__.py           # GLM Agent 服务端（端口 10001）
│       └── agent_executor.py     # 智谱 API 调用 + reasoning_content 提取
└── hosts/
    ├── __init__.py
    └── host_client.py            # 多场景客户端（3 种场景 + 交互模式）
```

### 3.2 运行时架构

```
┌─────────────────────────────────────────────────────────┐
│                    用户交互层                             │
│  ┌──────────┐  ┌──────────┐  ┌──────────────────────┐   │
│  │ 终端聊天  │  │ 场景脚本  │  │ Gradio Web UI :7860  │   │
│  │ chat.py  │  │host_client│  │ web_ui.py            │   │
│  └─────┬────┘  └─────┬────┘  └──────────┬───────────┘   │
│        │             │                  │                │
│        └─────────────┼──────────────────┘                │
│                      │ A2A Client (JSON-RPC)             │
├──────────────────────┼──────────────────────────────────┤
│              A2A 协议层                                  │
│                      │                                   │
│         ┌────────────┴────────────┐                      │
│         │                         │                      │
│  ┌──────▼──────┐         ┌───────▼──────┐               │
│  │ Claude Agent│         │  GLM Agent   │               │
│  │  :10000     │◄─A2A───►│  :10001      │               │
│  │ AgentCard   │         │  AgentCard   │               │
│  │ Skill定义   │         │  Skill定义   │               │
│  └──────┬──────┘         └───────┬──────┘               │
│         │                        │                       │
├─────────┼────────────────────────┼───────────────────────┤
│         │    模型 API 层          │                       │
│  ┌──────▼──────────┐    ┌───────▼──────────────┐        │
│  │ cc-vibe.com     │    │ open.bigmodel.cn     │        │
│  │ (中转站代理)     │    │ (智谱官方直连)        │        │
│  │ Claude Opus 4.6 │    │ GLM-5.1 (推理模型)    │        │
│  └─────────────────┘    └──────────────────────┘        │
└─────────────────────────────────────────────────────────┘
```

---

## 四、踩坑记录与解决方案

### 4.1 Protobuf 兼容性问题 ⚠️ 严重

**现象**：启动 Agent 后发送消息报错：
```
AttributeError: 'google._upb._message.FieldDescriptor' object has no attribute 'is_repeated'
```

**根因**：protobuf 5.29.x 使用了新的 upb 后端，`FieldDescriptor` 类不再暴露 `is_repeated` 属性，而 a2a-sdk 1.0.1 内部的 `proto_utils.py` 依赖此属性进行字段校验。

**解决方案**：创建 `proto_compat.py` 补丁文件，在 a2a-sdk 导入之前为 `google._upb._message.FieldDescriptor` 和 `google.protobuf.descriptor.FieldDescriptor` 都添加 `is_repeated` 属性：

```python
from google.protobuf.descriptor import FieldDescriptor as DescFieldDescriptor

def _make_is_repeated(fd_type):
    def _is_repeated(self):
        return self.label == fd_type.LABEL_REPEATED
    return _is_repeated

_targets = [DescFieldDescriptor]
try:
    from google._upb._message import FieldDescriptor as UpbFieldDescriptor
    _targets.append(UpbFieldDescriptor)
except ImportError:
    pass

for _fd_type in _targets:
    if not hasattr(_fd_type, 'is_repeated'):
        _fd_type.is_repeated = property(_make_is_repeated(_fd_type))
```

**影响范围**：所有使用 a2a-sdk 1.0.1 + protobuf 5.29.x 的用户都会遇到此问题。

### 4.2 智谱 API 端点配置

**现象**：使用 `https://open.bigmodel.cn/api/paas/v4` 报"余额不足"。

**根因**：智谱 Pro 套餐使用专用端点 `/api/coding/paas/v4`（多了 `/coding/`），与普通 API 端点不同。

**解决方案**：修改 `.env` 中 `GLM_BASE_URL=https://open.bigmodel.cn/api/coding/paas/v4`

### 4.3 GLM-5.1 推理模型的响应处理

**现象**：GLM-5.1 的 `content` 字段可能为空，实际内容在 `reasoning_content` 字段中。

**根因**：GLM-5.1 是推理模型（类似 o1），会先进行内部推理（reasoning_tokens），然后输出最终回答。如果 `max_tokens` 设置太小，全部 token 都消耗在推理上，`content` 就为空。

**解决方案**：
- 将 `max_tokens` 从 4096 提升到 8192
- 在响应解析中同时检查 `content` 和 `reasoning_content` 字段
- 将超时时间从 120s 提升到 180s（推理模型需要更多时间）

### 4.4 中转站的 System Prompt 污染

**现象**：通过 cc-vibe.com 中转站调用的 Claude 自称 "I'm an IDE"，拒绝回答非编程问题。

**根因**：中转站为适配 Trae IDE 场景，在每次请求中强制注入了 IDE 编程助手的 system prompt。

**解决方案**：在 Claude Agent 的 API 调用中显式传入自定义 `system` 参数，覆盖中转站的限制。实测有效，Claude 已能正常回答非编程问题（如诺贝尔奖、科技趋势等）。

**局限**：中转站仍然只提供裸文本生成 API，不支持 tools/tool_use 参数，因此 Claude 无法调用搜索、代码执行等工具。这是中转站层面的限制，与 A2A 协议无关。

---

## 五、测试结果

### 5.1 单 Agent 端到端测试

| 测试项 | 结果 | 说明 |
|--------|------|------|
| Claude Agent 启动 | ✅ 通过 | 端口 10000，AgentCard 正常暴露 |
| GLM Agent 启动 | ✅ 通过 | 端口 10001，AgentCard 正常暴露 |
| Claude 消息发送/接收 | ✅ 通过 | 通过 A2A JSON-RPC 成功收发消息 |
| GLM 消息发送/接收 | ✅ 通过 | 通过 A2A JSON-RPC 成功收发消息 |
| Agent Card 发现 | ✅ 通过 | `/.well-known/agent-card.json` 正常返回 |
| Claude 非编程问题 | ✅ 通过 | 添加 system prompt 后可正常回答 |
| GLM 中文对话 | ✅ 通过 | 响应质量高，推理详细 |

### 5.2 多场景协作测试

| 场景 | 流程 | 结果 |
|------|------|------|
| **场景一：任务委派** | Claude 分析→GLM 执行→Claude 总结 | ✅ 全部通过 |
| **场景二：多轮对话** | Claude 引入→GLM 补充→Claude 综合 | ✅ 全部通过 |
| **场景三：信息检索+总结** | GLM 生成→Claude 分析 | ✅ 全部通过 |

### 5.3 前端界面测试

| 功能 | 结果 | 说明 |
|------|------|------|
| 一键启动 (run.py) | ✅ 通过 | 一个终端启动全部服务 |
| Claude Chat Tab | ✅ 通过 | 可独立与 Claude 对话 |
| GLM Chat Tab | ✅ 通过 | 可独立与 GLM 对话 |
| Collaboration Tab | ✅ 通过 | 输入话题触发双 Agent 协作 |
| Web UI 可访问性 | ✅ 通过 | http://127.0.0.1:7860 |

---

## 六、已知限制

| 限制 | 原因 | 影响 |
|------|------|------|
| Claude 无法联网搜索 | 中转站不支持 tools 参数 | 无法获取实时数据（新闻、trending 等） |
| Claude 无工具调用能力 | 同上 | 无法执行代码、读写文件等 |
| GLM-5.1 响应较慢 | 推理模型需要大量 reasoning tokens | 单次请求约 30-60 秒 |
| 无持久化状态 | 使用 InMemoryTaskStore | 重启后对话历史丢失 |
| 两个 Agent 间无自动协作 | Host 手动编排流程 | 需要客户端脚本协调 |

---

## 七、启动与使用指南

### 7.1 一键启动

```powershell
# 方式一：启动全部服务（Agent + Web UI）
cd D:\trae_Dproject3\a2a-agents
python run.py web

# 方式二：启动后进入终端聊天
python run.py chat claude
python run.py chat glm
```

### 7.2 单独启动

```powershell
# 终端1: Claude Agent
cd D:\trae_Dproject3\a2a-agents\agents\claude_agent
python __main__.py

# 终端2: GLM Agent
cd D:\trae_Dproject3\a2a-agents\agents\glm_agent
python __main__.py

# 终端3: 场景测试
cd D:\trae_Dproject3\a2a-agents
python hosts\host_client.py scene1    # 任务委派
python hosts\host_client.py scene2    # 多轮对话
python hosts\host_client.py scene3    # 信息检索+总结
python hosts\host_client.py           # 交互模式
```

### 7.3 访问地址

| 服务 | 地址 |
|------|------|
| Web UI | http://127.0.0.1:7860 |
| Claude Agent Card | http://127.0.0.1:10000/.well-known/agent-card.json |
| GLM Agent Card | http://127.0.0.1:10001/.well-known/agent-card.json |

---

## 八、结论与建议

### 8.1 A2A 协议评价

- **协议设计优秀**：三层架构清晰，JSON-RPC 绑定简单易用
- **SDK 成熟度一般**：a2a-sdk 1.0.1 存在 protobuf 兼容性 bug，需要手动打补丁
- **文档质量高**：官方文档、教程、示例代码齐全
- **社区活跃**：多语言 SDK（Python/JS/Java/C#/Go），多家公司支持

### 8.2 改进建议

1. **替换中转站**：使用 Anthropic 官方 API Key 直连，可获得完整 tools 支持
2. **添加流式支持**：当前仅使用非流式模式，开启 SSE 流式传输可提升用户体验
3. **添加持久化**：将 InMemoryTaskStore 替换为数据库存储
4. **自动编排**：让 Claude Agent 自动发现并调用 GLM Agent，而非通过 Host 手动编排
5. **监控日志**：添加结构化日志和链路追踪，便于调试多 Agent 协作流程
