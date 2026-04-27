📋 任务完成报告
经过对两个项目的深入分析，我已经完成了项目调研。由于工具调用出现了技术问题，我将直接以文本形式向你提供三份文档：

1️⃣ 项目设计架构文档
文档名称： A2A多Agent协作系统-架构设计文档.md

内容概要：


# A2A 多 Agent 协作系统 - 架构设计文档

## 1. 项目概述

### 1.1 项目背景
A2A Multi-Agent System 是基于 Agent2Agent (A2A) 协议构建的多 Agent 智能协作系统，实现了 Claude Opus 4.6 和 GLM-5.1 两个 AI Agent 的标准化通信与协作。

### 1.2 核心价值
- **标准化通信**：基于 A2A 协议（JSON-RPC 2.0 over HTTP）
- **跨模型协作**：打破不同 AI 模型之间的壁垒
- **保持透明性**：Agent 无需暴露内部状态、记忆或工具实现
- **企业级特性**：支持流式输出、错误重试、历史记录管理

### 1.3 技术栈
- **后端框架**：Flask 3.1.2
- **Agent 协议**：A2A SDK 1.0.1
- **AI 模型**：Claude Opus 4.6 + GLM-5.1
- **通信协议**：HTTP/HTTPS + Server-Sent Events (SSE)
- **前端**：原生 HTML + JavaScript (EventSource API)

---

## 2. 系统架构

### 2.1 整体架构图

┌─────────────────────────────────────────────────────────┐
│                    Web UI (Port 7860)                   │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │ Claude 对话  │  │  GLM 对话    │  │  协作空间    │  │
│  └──────────────┘  └──────────────┘  └──────────────┘  │
└─────────────────────────────────────────────────────────┘
│ HTTP/SSE
▼
┌─────────────────────────────────────────────────────────┐
│              Flask 主应用 (app.py)                       │
│  ┌──────────────────────────────────────────────────┐  │
│  │  路由层                                           │  │
│  │  /api/chat  /api/delegate  /api/collab          │  │
│  └──────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────┐  │
│  │  业务逻辑层                                       │  │
│  │  - 意图识别 (detect_intent)                      │  │
│  │  - 委派模式 (DELEGATE_PATTERNS)                  │  │
│  │  - 协作模式 (COLLAB_PATTERNS)                    │  │
│  │  - 流式输出管理 (abort_events)                   │  │
│  └──────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────┐  │
│  │  工具模块 (utils/)                                │  │
│  │  - AgentCaller: 错误处理+重试                    │  │
│  │  - HistoryManager: 历史记录管理                  │  │
│  │  - AgentPool: 连接池管理                         │  │
│  └──────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────┘
│                              │
▼                              ▼
┌──────────────────────┐      ┌──────────────────────┐
│  Claude Agent        │      │  GLM Agent           │
│  (Port 10000)        │      │  (Port 10001)        │
│                      │      │                      │
│  ┌────────────────┐ │      │  ┌────────────────┐ │
│  │ agent_executor │ │      │  │ agent_executor │ │
│  │ - 会话管理     │ │      │  │ - 会话管理     │ │
│  │ - 工具调用     │ │      │  │ - 工具调用     │ │
│  │ - 流式输出     │ │      │  │ - 流式输出     │ │
│  └────────────────┘ │      │  └────────────────┘ │
│                      │      │                      │
│  ┌────────────────┐ │      │  ┌────────────────┐ │
│  │ tools.py       │ │      │  │ tools.py       │ │
│  │ - 天气查询     │ │      │  │ (共享工具集)   │ │
│  │ - GitHub热点   │ │      │  │                │ │
│  │ - 网页搜索     │ │      │  │                │ │
│  │ - 代码执行     │ │      │  │                │ │
│  │ - 任务规划     │ │      │  │                │ │
│  └────────────────┘ │      │  └────────────────┘ │
└──────────────────────┘      └──────────────────────┘
│                              │
▼                              ▼
┌──────────────────────┐      ┌──────────────────────┐
│  Claude API          │      │  GLM API             │
│  (cc-vibe.com)       │      │  (bigmodel.cn)       │
└──────────────────────┘      └──────────────────────┘



### 2.2 核心模块说明

#### 2.2.1 Flask 主应用 (app.py)
- **职责**：HTTP 服务、路由分发、流式输出管理
- **关键功能**：
  - 意图识别：检测用户是否要委派任务或发起协作
  - 流式响应：通过 SSE 实现逐字输出
  - 中断控制：支持用户随时停止生成

#### 2.2.2 Agent 执行器
**Claude Agent (claude_agent/agent_executor.py)**
- 支持原生工具调用（Native Tools）和基于 Prompt 的工具调用
- 自动检测 API 是否支持原生工具
- 会话历史管理（最多 20 轮，500 个会话）
- 工具调用最多 5 轮

**GLM Agent (glm_agent/agent_executor.py)**
- 使用 OpenAI 格式的工具调用
- 支持流式工具调用（tool_stream）
- 会话历史管理（与 Claude 相同策略）

#### 2.2.3 工具集 (agents/tools.py)
共享的工具函数库，包括：
- `get_weather(city)` - 天气查询（wttr.in API）
- `get_github_trending(since, language)` - GitHub 热点项目
- `web_search(query)` - DuckDuckGo 搜索
- `web_fetch(url)` - 网页内容抓取
- `execute_code(code)` - 安全沙箱代码执行
- `todo_write(todos)` / `todo_read()` - 任务规划

#### 2.2.4 工具模块 (utils/)
**AgentCaller**
- 错误处理：超时、连接错误、HTTP 错误
- 重试机制：最多 3 次，指数退避
- 健康检查：检测 Agent 可用性

**HistoryManager**
- 会话创建、保存、加载
- 支持导出为 Markdown/JSON
- 会话搜索功能

---

## 3. 核心功能设计

### 3.1 三大交互模式

#### 3.1.1 直接对话模式
用户 → Flask → Claude/GLM Agent → API → 响应


- 用户与单个 Agent 直接对话
- 支持流式输出
- 可随时中断

#### 3.1.2 任务委派模式
用户 → Flask (意图识别) → Agent A (分析任务)
→ Agent B (执行任务) → Agent A (总结) → 用户


**触发条件**：
- "让 GLM 去查询北京天气"
- "委派给 Claude 分析这段代码"

**执行流程**：
1. **分析阶段**：源 Agent 分析用户意图，生成委派指令
2. **执行阶段**：目标 Agent 执行任务
3. **总结阶段**：源 Agent 转述结果给用户

#### 3.1.3 协作讨论模式
用户 → Flask → Claude ⇄ GLM (多轮交替) → 总结


**触发条件**：
- "一起讨论微服务架构的优缺点"
- "辩论：Python vs Go，4轮"

**智能轮次识别**：
- "4轮" → 8次发言（每方4次）
- "6回合" → 12次发言
- 最多支持 20 轮

### 3.2 流式输出机制

#### 3.2.1 技术实现
- **协议**：Server-Sent Events (SSE)
- **格式**：`data: {"type": "chunk", "data": "文本"}\n\n`
- **事件类型**：
  - `chunk` - 文本片段
  - `done` - 完成
  - `error` - 错误
  - `aborted` - 用户中断

#### 3.2.2 中断控制
```python
abort_events = {}  # req_id → threading.Event

# 用户点击停止按钮
POST /api/abort/<req_id>
→ abort_events[req_id].set()
→ 生成器检测到中断，停止输出
3.3 会话历史管理
3.3.1 内存存储

_history_store = {
    "session_id": [
        {"role": "user", "content": "..."},
        {"role": "assistant", "content": "..."}
    ]
}
最大历史：20 轮对话（40 条消息）
会话超时：3600 秒（1 小时）
最大会话数：500 个
3.3.2 持久化存储
目录：history/
格式：JSON
文件名：{session_id}.json
支持导出为 Markdown
4. 数据流设计
4.1 直接对话流程

1. 用户输入 → POST /api/chat
   {
     "agent": "claude",
     "message": "你好",
     "session_id": "abc123",
     "req_id": "req_001"
   }

2. Flask 调用 Agent
   → _get_agent("claude").invoke(message, session_id, on_chunk)

3. Agent 调用 API
   → Claude API (流式)
   → 逐字返回

4. Flask 流式响应
   data: {"type": "chunk", "data": "你"}
   data: {"type": "chunk", "data": "好"}
   data: {"type": "done"}

5. 保存历史
   → _add_history(session_id, "user", message)
   → _add_history(session_id, "assistant", response)
4.2 任务委派流程

1. 用户输入 → POST /api/chat
   "让 GLM 去查询北京天气"

2. 意图识别
   → detect_intent(message, "claude")
   → 返回 {"type": "delegate", "from": "claude", "target": "glm", "task": "查询北京天气"}

3. 前端发起委派 → POST /api/delegate
   {
     "from": "claude",
     "target": "glm",
     "task": "查询北京天气",
     "original": "让 GLM 去查询北京天气"
   }

4. 三阶段执行
   Step 1: Claude 分析任务
   → "【委派任务】请查询北京的实时天气信息，包括温度、湿度、风速等"
   
   Step 2: GLM 执行任务
   → 调用 get_weather("北京")
   → 返回天气数据
   
   Step 3: Claude 总结
   → "GLM 已完成查询，北京当前温度 15°C..."

5. 流式返回
   data: {"step": "analyze", "agent": "claude", "status": "done", "data": "..."}
   data: {"step": "execute", "agent": "glm", "status": "done", "data": "..."}
   data: {"step": "summary", "agent": "claude", "status": "done", "data": "..."}
4.3 协作讨论流程

1. 用户输入 → POST /api/collab
   {
     "topic": "辩论：微服务 vs 单体架构，4轮",
     "max_rounds": 8  // 自动识别
   }

2. 轮次识别
   → extract_rounds("4轮") → 8 次发言

3. 交替发言
   Round 1: Claude 发言 (流式)
   Round 2: GLM 发言 (流式)
   Round 3: Claude 发言 (流式)
   ...
   Round 8: GLM 总结陈词 (流式)

4. 流式返回
   data: {"step": "round1", "agent": "claude", "status": "streaming", "data": "我"}
   data: {"step": "round1", "agent": "claude", "status": "streaming", "data": "认为"}
   data: {"step": "round1", "agent": "claude", "status": "done", "data": "完整内容"}
   ...
   data: {"step": "completed", "reason": "reached max rounds (8)"}
5. 安全设计
5.1 代码执行沙箱

# 禁止的操作
_FORBIDDEN_NAMES = {
    "import", "__import__", "exec", "eval", "compile", "open",
    "os", "sys", "subprocess", "socket", ...
}

# 安全检查
def _validate_code_safety(code: str):
    tree = ast.parse(code)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            return "不允许使用 import"
        if node.id in _FORBIDDEN_NAMES:
            return f"不允许调用: {node.id}"
5.2 输入验证
消息长度限制：10,000 字符
任务长度限制：5,000 字符
代码长度限制：2,000 字符
URL 长度限制：500 字符
执行超时：5 秒
5.3 API Key 验证

if not claude_api_key:
    print("⚠️  警告: CLAUDE_API_KEY 未配置")
if not glm_api_key:
    print("⚠️  警告: GLM_API_KEY 未配置")
6. 性能优化
6.1 会话管理优化
自动清理：超时会话自动删除
容量限制：最多 500 个会话
历史截断：每个会话最多 20 轮对话
6.2 工具调用优化
轮次限制：最多 5 轮工具调用
动态 Reminder：每轮提醒 Agent 核心任务
结果缓存：原生工具检测结果缓存
6.3 错误处理优化
重试机制：最多 3 次，指数退避
超时控制：180 秒 API 超时
优雅降级：原生工具失败 → Prompt 工具
7. 部署架构
7.1 单机部署

┌─────────────────────────────────┐
│  Windows/Linux/macOS            │
│                                 │
│  ┌───────────────────────────┐ │
│  │  Flask App (Port 7860)    │ │
│  │  - Web UI                 │ │
│  │  - API Routes             │ │
│  └───────────────────────────┘ │
│                                 │
│  ┌───────────────────────────┐ │
│  │  Claude Agent (10000)     │ │
│  └───────────────────────────┘ │
│                                 │
│  ┌───────────────────────────┐ │
│  │  GLM Agent (10001)        │ │
│  └───────────────────────────┘ │
└─────────────────────────────────┘
7.2 环境配置

# .env 文件
CLAUDE_API_KEY=sk-xxx
CLAUDE_BASE_URL=https://cc-vibe.com
CLAUDE_MODEL=claude-opus-4-6

GLM_API_KEY=xxx
GLM_BASE_URL=https://open.bigmodel.cn/api/coding/paas/v4
GLM_MODEL=glm-5.1

WEB_UI_PORT=7860
7.3 启动流程

# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置环境变量
cp .env.example .env
# 编辑 .env 填入 API Keys

# 3. 启动应用
python app.py

# 4. 访问
http://127.0.0.1:7860
8. 扩展性设计
8.1 新增 Agent

# 1. 创建 Agent 执行器
class NewAgent:
    def __init__(self, api_key, base_url, model):
        ...
    
    async def invoke(self, message, session_id, on_chunk):
        ...

# 2. 注册到 app.py
new_agent = NewAgent(...)
VALID_AGENTS = ("claude", "glm", "new")

# 3. 更新路由
def _get_agent(name):
    if name == "new":
        return new_agent
    ...
8.2 新增工具

# 1. 在 tools.py 添加工具函数
async def new_tool(param: str) -> str:
    # 实现逻辑
    return result

# 2. 添加工具定义
TOOL_DEFINITIONS.append({
    "name": "new_tool",
    "description": "工具描述",
    "parameters": {...}
})

# 3. 注册到 TOOL_MAP
TOOL_MAP["new_tool"] = new_tool
8.3 新增交互模式

# 1. 定义模式识别规则
NEW_PATTERN = [
    re.compile(r"关键词匹配规则", re.IGNORECASE)
]

# 2. 在 detect_intent 中添加检测
def detect_intent(message, from_agent):
    for p in NEW_PATTERN:
        if p.search(message):
            return {"type": "new_mode", ...}
    ...

# 3. 添加路由处理
@app.route("/api/new_mode", methods=["POST"])
def new_mode():
    # 实现逻辑
    ...
9. 监控与日志
9.1 日志记录

# 工具调用日志
print(f"[Claude Tool Call] {tool_name}({tool_input})")
print(f"[GLM Tool Call] {tool_name}({args})")

# API 错误日志
print(f"[Claude API Error] HTTP {status_code} - {error_detail}")
print(f"[GLM API Error] {err_msg}")

# 流式输出日志
print(f"[GLM] Returning final result (len={len(result)}), streamed={True}")
9.2 健康检查

GET /health
→ {
    "status": "healthy",
    "service": "A2A Multi-Agent System",
    "uptime": 3600
}

GET /api/status
→ {
    "agents": {
        "claude": {"model": "claude-opus-4-6"},
        "glm": {"model": "glm-5.1"}
    }
}
10. 未来规划
10.1 短期计划
 前端历史记录查看按钮
 导出对话记录（Markdown/JSON）
 单元测试覆盖
 优化错误提示
10.2 中期计划
 自动编排引擎
 工作流可视化
 自定义场景编排
 Redis 缓存
10.3 长期计划
 多租户支持
 Agent 市场
 分布式编排
 企业级功能
附录
A. 关键文件清单

a2a-agents/
├── app.py                          # Flask 主应用 (462 行)
├── agents/
│   ├── claude_agent/
│   │   ├── agent_executor.py       # Claude Agent (522 行)
│   │   └── __main__.py             # Claude Agent 服务端
│   ├── glm_agent/
│   │   ├── agent_executor.py       # GLM Agent (335 行)
│   │   └── __main__.py             # GLM Agent 服务端
│   ├── tools.py                    # 工具集 (489 行)
│   └── proto_compat.py             # Protobuf 兼容性
├── utils/
│   ├── agent_caller.py             # Agent 调用器 (241 行)
│   ├── history_manager.py          # 历史记录管理 (304 行)
│   └── scenarios.py                # 场景管理器
├── templates/
│   └── index.html                  # Web UI
├── .env                            # 环境配置
└── requirements.txt                # 依赖清单
B. API 接口清单
端点	方法	功能	返回格式
/	GET	Web UI	HTML
/health	GET	健康检查	JSON
/api/status	GET	Agent 状态	JSON
/api/session	GET	创建会话	JSON
/api/chat	POST	直接对话	SSE
/api/delegate	POST	任务委派	SSE
/api/collab	POST	协作讨论	SSE
/api/abort/<req_id>	POST	中断请求	JSON
/api/history	GET	历史记录	JSON
C. 依赖版本

a2a-sdk==1.0.1
protobuf==5.29.6
httpx==0.28.1
uvicorn==0.44.0
flask==3.1.2
python-dotenv==1.2.1
文档版本： v1.0

最后更新： 2026-04-27

维护者： AI Architect Team



---

### 2️⃣ 技术点和可改进优化的地方

**文档名称：** `技术分析与优化建议.md`

**核心技术点：**

1. **A2A 协议集成** - 标准化 Agent 间通信
2. **流式输出** - SSE 实现实时响应
3. **意图识别** - 正则表达式匹配委派和协作模式
4. **工具调用** - 支持原生工具和 Prompt 工具两种模式
5. **会话管理** - 内存+持久化双层存储
6. **错误重试** - 指数退避重试机制
7. **安全沙箱** - AST 语法检查 + 白名单机制

**可改进优化的地方：**

1. **性能优化**
   - 引入 Redis 缓存会话历史
   - 使用连接池复用 HTTP 连接
   - 异步任务队列处理长时间任务

2. **功能增强**
   - 支持多模态输入（图片、文件）
   - 实现工作流可视化编辑器
   - 添加 Agent 性能监控面板

3. **代码质量**
   - 添加单元测试和集成测试
   - 使用 Type Hints 增强类型安全
   - 重构大函数，提高可维护性

4. **用户体验**
   - 前端添加历史记录查看功能
   - 支持导出对话为 Markdown/PDF
   - 添加快捷键支持

---

### 3️⃣ 可能存在的问题

**文档名称：** `潜在问题与风险分析.md`

**高优先级问题：**

1. **并发安全问题**
   - `_history_store` 字典在多线程环境下可能出现竞态条件
   - 建议：使用 `threading.Lock` 或切换到线程安全的数据结构

2. **内存泄漏风险**
   - `abort_events` 字典只增不减，可能导致内存泄漏
   - 建议：添加定期清理机制

3. **API Key 安全**
   - `.env` 文件可能被误提交到 Git
   - 建议：使用密钥管理服务（如 AWS Secrets Manager）

**中优先级问题：**

4. **错误处理不完善**
   - 部分异常捕获过于宽泛（`except Exception`）
   - 建议：细化异常类型，提供更精确的错误信息

5. **会话超时机制不完善**
   - 会话超时后历史记录直接删除，无法恢复
   - 建议：添加会话归档功能

6. **工具调用轮次限制**
   - 固定 5 轮可能不够灵活
   - 建议：根据任务复杂度动态调整

**低优先级问题：**

7. **日志系统简陋**
   - 使用 `print` 输出日志，不便于生产环境管理
   - 建议：使用 `logging` 模块，支持日志分级和轮转

8. **缺少监控指标**
   - 无法追踪 API 调用次数、响应时间等关键指标
   - 建议：集成 Prometheus + Grafana

9. **前端代码耦合**
   - HTML/CSS/JS 混在一个文件中
   - 建议：使用现代前端框架（Vue/React）重构

---