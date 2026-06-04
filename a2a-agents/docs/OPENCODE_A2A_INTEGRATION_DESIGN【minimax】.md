# OpenCode × A2A 集成设计文档

> **项目**：A2A Multi-Agent System
> **版本**：v1.0
> **日期**：2026-06-02
> **状态**：设计阶段（待评审）
> **作者**：架构评审
> **关联文档**：[A2A自动编排升级设计文档](./A2A自动编排升级设计文档.md) | [PROJECT_SUMMARY.md](../PROJECT_SUMMARY.md) | [PROGRESS_REPORT.md](../PROGRESS_REPORT.md)

---

## 一、问题背景

### 1.1 现状痛点

| 痛点 | 表现 | 后果 |
|------|------|------|
| **Agent 智能化不足** | GLM/DeepSeek Agent 的 System Prompt + 12 个手写工具调用规则，是"伪技能" | 工具调用靠 LLM 自解释遵循，命中率低，调试困难 |
| **能力栈薄** | 仅 12 个自研工具，缺 IDE 级能力（多文件编辑、LSP、命令面板、权限审批、Git 集成） | 复杂编程任务无法高质量完成 |
| **TUI/CLI 缺失** | 当前只有 Flask Web UI（端口 7860） | 无法在终端工作流中使用，Power User 体验差 |
| **Skills 复用性差** | Matt Pocock 14 个 skills 只在 Claude Agent 中通过 `skill_loader.py` 静态注入 System Prompt | 其他 Agent 无法使用，编排层也无法感知 |
| **工具权限/审批缺失** | 所有工具调用 0 审批直接执行 | 高风险操作（写文件、跑命令）无安全护栏 |
| **会话/上下文自管** | 自研 `SessionManager` / `LRUCache` | 上下文管理能力弱，无断点续传、无状态查询 |

### 1.2 设计目标

> **把每个 LLM "装进" opencode，让 opencode 提供技能栈与终端界面，再用 A2A 协议把三个 opencode 节点编排起来。**

具体拆解为 5 个子目标：

1. **OpenCode 化**：三个 LLM（GLM / DeepSeek / MiniMax）都跑在 opencode 之上，享受 opencode 完整能力栈
2. **A2A 互通**：每个 opencode 实例通过 `opencode-a2a` 适配器暴露为标准 A2A Server，AgentCard 完备
3. **零破坏升级**：现有 Orchestrator / Web UI / Flask 编排逻辑保持不变，只替换底座
4. **终端优先**：opencode 自带 TUI 可独立使用；Web UI 作为另一入口
5. **解耦可扩展**：未来新增第四/五个 LLM Agent 只需复制一个 yaml 配置，不改任何代码

---

## 二、关键技术调研结论

### 2.1 opencode（终端 AI 编程 Agent）

| 维度 | 信息 |
|------|------|
| 仓库 | https://github.com/anomalyco/opencode（anomalyco / SST 团队） |
| 协议 | Apache-2.0 + MIT（双协议） |
| 形态 | Go 编写的 TUI/CLI，支持 TUI / Desktop / IDE 扩展 |
| LLM 支持 | Anthropic / OpenAI / Google Gemini / AWS Bedrock / Groq / Azure / OpenRouter 等 75+ provider |
| 核心能力 | 多步规划、MCP 工具执行、流式输出、命令面板、权限审批、Git 集成、上下文管理 |
| 服务模式 | `opencode serve` 暴露 HTTP/SSE API（默认 4096 端口） |
| 配置 | provider key、模型、权限模式（Always Ask / Accept Edits / Plan Mode / Bypass） |

### 2.2 opencode-a2a（A2A 适配层）

| 维度 | 信息 |
|------|------|
| 包名 | `opencode-a2a`（PyPI：`pip install opencode-a2a`） |
| 协议 | A2A v1.0（HTTP+JSON + JSON-RPC + SSE） |
| 角色 | 一个进程同时承担 A2A Server（入站）和 A2A Client（出站 / `a2a_call` 工具） |
| AgentCard | `/` 默认接口 + `/extendedAgentCard` 鉴权扩展卡 |
| 鉴权 | `A2A_STATIC_AUTH_CREDENTIALS`（Bearer / Basic） |
| 会话连续性 | `metadata.shared.session.id` |
| 模型选择 | `metadata.shared.model`（请求级覆盖） |
| 工作空间 | `OPENCODE_WORKSPACE_ROOT` + `metadata.opencode.directory`（`A2A_ALLOW_DIRECTORY_OVERRIDE` 控制） |
| 限制 | 状态存储 SQLite/内存；BYO 进程监管（systemd / Docker / k8s） |

### 2.3 MiniMax 模型占位说明

> ⚠️ **需用户确认**：当前文档将"MiniMax Agent"占位为 `MiniMax-M3` 模型。
> 实际接入时需要用户提供：
> 1. MiniMax API Base URL（国内/海外可能不同）
> 2. 具体模型 ID（如 `MiniMax-Text-01` / `MiniMax-M3`）
> 3. 鉴权方式（Bearer / X-API-Key）
>
> 此项不影响整体架构。

---

## 三、目标架构

### 3.1 全景图

```
┌─────────────────────────────────────────────────────────────────────┐
│                         用户层                                       │
│                                                                     │
│   ┌─────────────┐  ┌──────────────┐  ┌────────────────────────┐    │
│   │  Flask Web  │  │  opencode    │  │  任意 A2A 客户端       │    │
│   │  UI         │  │  TUI         │  │  (Inspector/curl)      │    │
│   │  :7860      │  │  终端直连    │  │                        │    │
│   └──────┬──────┘  └──────┬───────┘  └────────────┬───────────┘    │
│          │ A2A/JSON    │ 直接 HTTP               │ A2A/JSON       │
├──────────┼─────────────┼──────────────────────────┼────────────────┤
│          ▼             ▼                          ▼                │
│ ┌────────────────────────────────────────────────────────────────┐ │
│ │              编排引擎层 Orchestrator (保持不变)                  │ │
│ │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │ │
│ │  │AgentRegistry │  │TaskAnalyzer  │  │WorkflowEngine│         │ │
│ │  │SkillMatcher  │  │NegotiationBus│  │              │         │ │
│ │  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘         │ │
│ │         └─────────────────┼─────────────────┘                  │ │
│ │                           ▼ A2A v1.0                           │ │
│ └───────────────────────────┼────────────────────────────────────┘ │
│                             ▼                                      │
│ ┌────────────────────────────────────────────────────────────────┐ │
│ │              opencode-a2a 适配层 (新增)                         │ │
│ │  ┌──────────────────┐ ┌──────────────────┐ ┌─────────────────┐│ │
│ │  │ oc-a2a-glm       │ │ oc-a2a-deepseek  │ │ oc-a2a-minimax  ││ │
│ │  │ :11001           │ │ :11002           │ │ :11003          ││ │
│ │  │ AgentCard ✓      │ │ AgentCard ✓      │ │ AgentCard ✓     ││ │
│ │  │ Bearer 鉴权      │ │ Bearer 鉴权      │ │ Bearer 鉴权     ││ │
│ │  └────────┬─────────┘ └────────┬─────────┘ └────────┬────────┘│ │
│ └───────────┼─────────────────────┼────────────────────┼────────┘ │
│             │ HTTP/SSE            │                    │          │
│ ┌───────────▼─────────────────────▼────────────────────▼────────┐ │
│ │              opencode serve 运行时层 (新增)                      │ │
│ │  ┌──────────────────┐ ┌──────────────────┐ ┌─────────────────┐│ │
│ │  │ opencode (GLM)   │ │ opencode(DeepSeek│ │ opencode(MiniMax││ │
│ │  │ :4096            │ │ :4097            │ │ :4098           ││ │
│ │  │ GLM-5.1 provider │ │ DeepSeek provider│ │ MiniMax provider││ │
│ │  │ 工作区: /proj    │ │ 工作区: /proj    │ │ 工作区: /proj   ││ │
│ │  │ 权限: Accept     │ │ 权限: Bypass     │ │ 权限: Plan      ││ │
│ │  └──────────────────┘ └──────────────────┘ └─────────────────┘│ │
│ │                                                                │
│ │      ↘ MCP 工具生态 (filesystem / git / fetch / shell)         │ │
│ └────────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────┘
```

### 3.2 端口规划

| 角色 | 端口 | 协议 | 备注 |
|------|------|------|------|
| Flask Web UI | 7860 | HTTP | 保留 |
| **oc-a2a-glm** | **11001** | A2A v1.0 | 替换旧 10001 |
| **oc-a2a-deepseek** | **11002** | A2A v1.0 | 替换旧 10002 |
| **oc-a2a-minimax** | **11003** | A2A v1.0 | **新增** |
| opencode (GLM) | 4096 | HTTP/SSE | 内部端口，仅适配器访问 |
| opencode (DeepSeek) | 4097 | HTTP/SSE | 同上 |
| opencode (MiniMax) | 4098 | HTTP/SSE | 同上 |
| Orchestrator | - | A2A Client | 不占端口，作为 Client 调用 oc-a2a-* |

> 💡 端口选择说明：原 `claude_agent` 用 10000，本设计将 **Claude Agent 降级或并入 MiniMax 槽位**（取决于用户意图），暂定不引入第四个槽位。如未来需独立 Claude Agent，使用 11000。

### 3.3 三个 Agent 的角色定位

| Agent | Provider | 特长 | opencode 权限模式 | 主要技能 |
|-------|----------|------|-------------------|---------|
| **oc-a2a-glm** | GLM-5.1 | 中文理解、内容生成、知识问答、生态适配 | `Accept Edits`（接受编辑，命令需确认） | 中文文档、需求分析、PRD 撰写、技术选型答疑 |
| **oc-a2a-deepseek** | DeepSeek-V3 / R1 | 代码编写、逻辑推理、数学 | `Bypass Permissions`（自动批准，沙箱由 opencode 保障） | 代码实现、TDD、单元测试、Code Review |
| **oc-a2a-minimax** | MiniMax-M3（待定） | 高级分析、架构设计、英文写作 | `Plan Mode`（先出方案再执行） | 架构设计、风险评估、需求拆解、跨语言文档 |

> ⚠️ **关于 Claude Agent**：当前系统有 Claude Agent，本设计中**未单独保留**。
> 原因：(a) 用户明确说"做 glm+deepseek+minimax 三个"；(b) GLM-5.1 性能已对齐 Claude Opus 4.6（官方宣传）。
> 如未来需要，可将 MiniMax 槽位改为 Claude，或新增第四槽位 11000。

---

## 四、关键设计决策

### 4.1 决策矩阵

| 决策点 | 选项 | 选择 | 理由 |
|--------|------|------|------|
| opencode 启动方式 | 全局安装 vs venv | **uv tool 隔离** | 三个实例可用不同 opencode 版本；不污染系统 Python |
| Provider 配置 | 单 provider 多实例 | ✅ | 简化配置，避免共享 opencode 服务时上下文串扰 |
| 鉴权 | 开放 vs Bearer Token | **Bearer Token** | 防止 localhost 端口被误调用，符合最小权限原则 |
| 工作区 | 各自独立 vs 共享 | **共享** | 三个 Agent 需协作编辑同一项目代码，隔离则失去协作意义 |
| 工具来源 | 自研 tools.py vs MCP | **MCP 为主 + 自研兜底** | opencode 原生支持 MCP；自研 12 工具可平迁为 MCP server |
| Skills 体系 | 抛弃 Matt Pocock vs 保留 | **保留为 opencode custom commands** | Matt Pocock skills 是元方法论（如何拆解需求 / TDD），与 opencode 工具互补 |
| Agent Card 暴露 | 仅基础 vs 含扩展 | **基础 + 扩展** | Orchestrator 只需基础卡；扩展卡便于调试和未来 HUB 接入 |
| 数据持久化 | 内存 vs SQLite | **SQLite** | 任务状态、push notification 配置需持久化，重启不丢失 |
| 进程监管 | 手动 vs 脚本 | **PowerShell 脚本** | 与现有 `start-*.bat` 风格一致；后续可升级为 docker-compose |

### 4.2 工作区共享设计

三个 Agent 共享同一工作区，依赖 opencode 的目录隔离能力：

```yaml
# oc-a2a-glm 配置
OPENCODE_WORKSPACE_ROOT: D:/projects/shared-workspace
A2A_ALLOW_DIRECTORY_OVERRIDE: true
```

**风险与对策**：
- 风险：同一文件被两个 Agent 同时编辑 → 冲突
- 对策：opencode 内部文件锁 + 业务层 Orchestrator 任务分配时保证"同一文件同一时刻只被一个 Agent 编辑"
- 后续：可升级为 git worktree 隔离

### 4.3 工具迁移策略

| 原自研工具 | 迁移方案 | 优先级 |
|----------|---------|--------|
| `read_file` / `write_file` / `list_directory` | 替换为 **MCP filesystem server** | P0 |
| `run_command` | 替换为 **opencode 内置 bash 工具**（带白名单） | P0 |
| `web_fetch` / `web_search` | 替换为 **MCP fetch / DDG server** | P1 |
| `execute_code` | 替换为 **opencode 内置 Python 工具** | P1 |
| `analyze_code` | 替换为 **MCP lsp/static-analysis server** | P2 |
| `get_weather` / `get_github_trending` | 替换为 **自建轻量 MCP server** | P2 |
| `todo_write` / `todo_read` | 沿用 opencode 内置 todo 系统 | P1 |

迁移后，`agents/tools.py` 可大幅瘦身或**完全废弃**。

### 4.4 鉴权与安全

```yaml
# 每个 oc-a2a 独立的 Bearer Token
A2A_STATIC_AUTH_CREDENTIALS: |
  [{"scheme":"bearer","token":"<GLM_TOKEN>","principal":"glm-agent"},
   {"scheme":"bearer","token":"<DEEPSEEK_TOKEN>","principal":"deepseek-agent"}]
```

**Orchestrator 侧**需在 `AgentPool.register()` 时携带 token：

```python
agent_pool.register(
    "glm",
    "http://127.0.0.1:11001",
    headers={"Authorization": f"Bearer {os.getenv('GLM_A2A_TOKEN')}"}
)
```

### 4.5 会话与上下文

| 维度 | 设计 |
|------|------|
| opencode 会话 ID | 通过 `metadata.shared.session.id` 透传，跨请求保持 |
| Orchestrator 上下文 | 维持现有 `SessionManager` 作为"业务会话"，与 opencode"运行时会话"双向绑定 |
| 断点续传 | opencode 原生支持，Orchestrator 通过 `tasks/get` 查询 |
| 流式断线 | opencode-a2a 支持 SSE ping + 自动重连 |

---

## 五、文件结构变更

### 5.1 新增文件

```
a2a-agents/
├── infra/                          # ← 新增：基础设施目录
│   ├── opencode/
│   │   ├── config-glm.yaml         # opencode (GLM) provider 配置
│   │   ├── config-deepseek.yaml    # opencode (DeepSeek) provider 配置
│   │   └── config-minimax.yaml     # opencode (MiniMax) provider 配置
│   ├── opencode-a2a/
│   │   ├── env-glm.env             # oc-a2a-glm 启动环境变量
│   │   ├── env-deepseek.env
│   │   └── env-minimax.env
│   ├── commands/                   # opencode custom commands（移植 Matt Pocock skills）
│   │   ├── tdd.md
│   │   ├── to-prd.md
│   │   ├── to-issues.md
│   │   └── ...
│   ├── mcp-servers/                # 自研轻量 MCP server（兜底自研工具）
│   │   ├── weather.py
│   │   └── github-trending.py
│   ├── start-all.ps1               # 一键启动所有服务
│   ├── stop-all.ps1
│   ├── status.ps1                  # 健康检查
│   └── logs/                       # 日志目录
└── docs/
    └── OPENCODE_A2A_INTEGRATION_DESIGN.md   # ← 本文档
```

### 5.2 修改文件

| 文件 | 变更 |
|------|------|
| `app.py` | `_agent_enabled` 改为只含 glm/deepseek/minimax；`AgentPool` 注入 Bearer token |
| `config.py` | 新增 `GLM_A2A_TOKEN` / `DEEPSEEK_A2A_TOKEN` / `MINIMAX_A2A_TOKEN` / `OPENCODE_*` |
| `.env.example` | 补充 opencode / oc-a2a 模板 |
| `agents/orchestrator/agent_registry.py` | A2A 请求携带 Bearer token；支持请求级模型覆盖 |
| `agents/orchestrator/engine.py` | 端口配置改 11001-11003 |
| `requirements.txt` | 新增 `opencode-a2a` / `mcp` 依赖 |

### 5.3 废弃文件（迁移完成后）

| 文件 | 处置 |
|------|------|
| `agents/claude_agent/` | 整个目录归档 `archive/claude_agent_v0.3.0/` |
| `agents/glm_agent/` | 整个目录归档 |
| `agents/deepseek_agent/` | 整个目录归档 |
| `agents/tools.py` | 删除（或保留为兼容层） |
| `agents/skill_loader.py` | 重写为 opencode custom commands 加载器 |
| `agents/session_manager.py` | 简化为 opencode session 代理 |
| `agents/programming_workflow.py` | 重新适配 opencode（5 阶段映射到 opencode 任务链） |
| `chat.py` | 同步更新支持 minimax agent |

> 归档而非立即删除：方便回滚对比；下个大版本再清理。

---

## 六、迁移路径（5 阶段）

### 阶段 1：基础设施准备（**P0，本周**）

```bash
# 1. 安装 opencode（推荐 WSL 或 PowerShell 直接安装）
irm https://opencode.ai/install.ps1 | iex

# 2. 安装 opencode-a2a
pip install opencode-a2a

# 3. 验证 opencode
opencode --version
opencode-a2a --version
```

**交付物**：
- `infra/` 目录骨架
- `infra/start-all.ps1` 占位脚本（仅打印版本信息）
- `.env.example` 补充

### 阶段 2：单 Agent PoC（**P0，验证可行性**）

**目标**：用 oc-a2a-glm 替换现有 glm_agent，验证端到端流程。

```bash
# 1. 配置 opencode provider
opencode auth login   # 选择 GLM，配置 API key
opencode models       # 验证模型列表

# 2. 启动 opencode
opencode serve --port 4096

# 3. 启动 oc-a2a 适配器
A2A_PORT=11001 \
OPENCODE_BASE_URL=http://127.0.0.1:4096 \
A2A_STATIC_AUTH_CREDENTIALS='[{"scheme":"bearer","token":"dev-glm","principal":"glm"}]' \
opencode-a2a serve

# 4. 验证 Agent Card
curl http://127.0.0.1:11001/.well-known/agent-card.json
```

**关键验证点**：
- [ ] Agent Card 正确返回（skill 列表、capabilities、endpoint）
- [ ] 流式输出工作（SSE）
- [ ] 工具调用工作（MCP filesystem）
- [ ] Orchestrator 能发现并调用
- [ ] Web UI 仍能正常工作（不切换，先观察）

### 阶段 3：三个 Agent 全量切换（**P1，下周**）

并行启动 3 个 opencode + 3 个 oc-a2a，逐步在 `config.py` 中切换 URL。

**关键步骤**：
1. 修改 `AgentPool` 注册 URL 为 11001-11003
2. 注入 Bearer token
3. 同时保留旧 10000-10002 作为回滚备份（双写一段时间）
4. 验证三种编排模式（直接路由 / 任务分解 / 自主协商）
5. 验证编程协作工作流

### 阶段 4：工具与 Skills 迁移（**P1，下下周**）

1. 自研 12 工具 → MCP server
2. Matt Pocock 14 skills → opencode custom commands（`infra/commands/*.md`）
3. 编程协作 5 阶段 → opencode 任务链

### 阶段 5：清理与文档（**P2**）

1. 归档旧 `*_agent` 目录
2. 移除 `agents/tools.py`（如未保留兼容层）
3. 更新 README / PROJECT_SUMMARY
4. 录制演示视频 / GIF

---

## 七、TODO 规划表（提交用户确认前先看）

| # | 阶段 | 任务 | 依赖 | 物料需用户提供 |
|---|------|------|------|---------------|
| 1 | P0 | 确认本设计文档（架构、端口、决策） | - | 无 |
| 2 | P0 | 提供三个 Provider 的 API Key + Base URL + Model | - | ✅ API Key、URL、Model |
| 3 | P0 | 确认 MiniMax 使用的具体模型与端点 | - | ✅ MiniMax 接入文档/Key |
| 4 | P0 | 确认工作区根目录路径 | - | ✅ 工作区绝对路径 |
| 5 | P0 | Windows 环境安装 opencode / opencode-a2a | 物料齐 | 无 |
| 6 | P0 | 创建 infra/ 目录结构与占位脚本 | 5 | 无 |
| 7 | P0 | 配置 opencode provider（GLM 优先） | 2、5 | 无 |
| 8 | P1 | 启动 oc-a2a-glm + 验证 Agent Card | 7 | 无 |
| 9 | P1 | 修改 Orchestrator 支持 Bearer 鉴权 | - | 无 |
| 10 | P1 | 在 app.py 中切换 GLM URL 到 11001（灰度） | 8、9 | 无 |
| 11 | P1 | 重复 7-10 完成 DeepSeek 切换 | 10 | ✅ DeepSeek Key |
| 12 | P1 | 重复 7-10 完成 MiniMax 切换 | 11 | ✅ MiniMax Key |
| 13 | P1 | 验证四种编排模式端到端 | 12 | 无 |
| 14 | P1 | 自研工具迁移为 MCP server | 13 | 无 |
| 15 | P2 | Matt Pocock skills → opencode commands | 13 | 无 |
| 16 | P2 | 编程工作流适配 opencode | 14、15 | 无 |
| 17 | P2 | 归档旧 agent_executor 目录 | 16 | 无 |
| 18 | P2 | 更新 README / PROJECT_SUMMARY | 17 | 无 |
| 19 | P2 | 编写集成测试 test_opencode_integration.py | 12 | 无 |

---

## 八、风险与开放问题

### 8.1 已知风险

| 风险 | 严重度 | 缓解措施 |
|------|--------|---------|
| opencode / opencode-a2a 仍在快速迭代（PyPI 显示 0.3.0 alpha） | 高 | 锁定版本；生产前评估稳定性 |
| Windows 原生支持不如 macOS/Linux（官方推荐 WSL） | 中 | 本项目在 Windows，先用 WSL 跑 opencode；WSL 与主进程通过 127.0.0.1 通信 |
| 三 Agent 共享工作区可能产生文件锁冲突 | 中 | Orchestrator 层面做"文件占用登记"；先用 git 隔离 |
| Provider Key 在 opencode HOME 目录持久化（XDG_CONFIG_HOME） | 中 | 每个 opencode 实例用独立 HOME 目录（环境变量隔离） |
| 流式响应在 SSE → JSON-RPC 转换中可能丢事件 | 低 | opencode-a2a 已实现 SSE ping + reconnect；保留原始 SSE 备查 |
| 进程监管：3×2 = 6 个进程手动启停繁琐 | 低 | start-all.ps1 + 后续 docker-compose |

### 8.2 开放问题（需用户决策）

1. **是否保留独立 Claude Agent？** 当前设计为 3 槽位（GLM/DeepSeek/MiniMax），如需 4 槽位请告知
2. **是否启用请求级模型覆盖**（`metadata.shared.model`）？开启后可动态切换模型，关闭则更简单
3. **TUI 是否做打包发布**（.exe / .app）？还是只做本地脚本启动？
4. **是否需要把 opencode 的会话/上下文同步到 Orchestrator 的 HistoryManager**（双向）？还是单向 Orchestrator → opencode？
5. **MCP server 自研部分（weather / github-trending）**优先级：P2 可推迟，是否同意？

### 8.3 我也不是很确定的事项

- opencode 在 Windows 原生（非 WSL）下的稳定性：**官方推荐 WSL**，原生支持是实验性，我没有实测过所有 provider。
- MiniMax API 的实际接入方式（OpenAI 兼容 / 自有协议 / MCP 端点）：**需用户确认**，影响 opencode provider 配置写法。
- opencode-a2a v1.0 与现有 `a2a-sdk` 1.0.1 的协议兼容性：理论上都是 A2A v1.0，但具体实现可能有边缘 case，需 PoC 验证。

---

## 九、所需用户物料清单

启动阶段 1 前，请提供以下物料：

| 物料 | 用途 | 必填 |
|------|------|------|
| GLM API Key | opencode provider | ✅ |
| GLM Base URL | opencode provider | 已有（`https://open.bigmodel.cn/api/coding/paas/v4`） |
| GLM Model | opencode provider | 已有（`glm-5.1`） |
| DeepSeek API Key | opencode provider | ✅ |
| DeepSeek Base URL | opencode provider | 已有（`https://api.deepseek.com/v1`） |
| DeepSeek Model | opencode provider | 已有（`deepseek-chat`） |
| **MiniMax API Key** | opencode provider | ✅ |
| **MiniMax Base URL** | opencode provider | ✅ 待确认 |
| **MiniMax Model ID** | opencode provider | ✅ 待确认 |
| 共享工作区绝对路径 | `OPENCODE_WORKSPACE_ROOT` | ✅ |
| 是否启用 Claude Agent | 架构决策 | ⬜ 待决策 |
| 是否启用请求级模型切换 | 架构决策 | ⬜ 待决策 |

---

## 十、参考链接

- [opencode 官方文档](https://opencode.ai/docs)
- [opencode GitHub](https://github.com/anomalyco/opencode)
- [opencode-a2a 仓库](https://github.com/Intelligent-Internet/opencode-a2a)
- [opencode-a2a 详细指南](https://github.com/Intelligent-Internet/opencode-a2a/blob/main/docs/guide.md)
- [A2A 协议规范](https://a2a-protocol.org/latest/specification/)
- [GLM Coding Plan 集成指南](https://docs.z.ai/devpack/quick-start)
- 内部：[A2A自动编排升级设计文档](./A2A自动编排升级设计文档.md)

---

## 十一、评审签到

| 角色 | 姓名 | 评审意见 | 签字日期 |
|------|------|---------|---------|
| 架构师 |  |  |  |
| 后端 Lead |  |  |  |
| 安全 |  |  |  |
| 产品 |  |  |  |

> **本文档 v1.0，等待评审通过后进入阶段 1 实施。**
