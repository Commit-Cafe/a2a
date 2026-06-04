# 变更日志（CHANGELOG）

> 本文件按时间倒序记录 A2A Agents 项目的重大变更。
> 与 `git log` 不同的是：本文件只记录**架构级、影响运行行为的变更**。

---

## [Unreleased] — 阶段 0: opencode 集成 PoC

### 计划
- 安装/验证 `opencode` + `opencode-a2a` 在 Windows 下的可用性
- 单 Agent (GLM) 走 opencode 的端到端验证
- 完成 5 个验证点（启动 / 集成 / Provider / Agent Card / 工具调用）后才进入阶段 1

### 不变内容
- 阶段 -1 重构结果完全保留
- 端口仍为 10001-10003
- 3 槽位（GLM / DeepSeek / MiniMax）不变

### 实际完成（2026-06-02）

#### 环境
- ✅ opencode 1.2.24-exmachina.1 已装（npm 全局 `opencode-ai`）
- ✅ opencode-a2a 1.1.1 通过 `uv tool install` 安装（45 个包，a2a-sdk 1.0.2）
- ✅ 3 个 Provider 全部登录：MiniMax Token Plan / Z.AI Coding Plan / DeepSeek
- ✅ Provider 可见：`zai-coding-plan/glm-5.1`、`deepseek/deepseek-v4-pro`、`minimax/MiniMax-M3`

#### 5 验证点结果
| 验证点 | 结果 | 详情 |
|---|---|---|
| 1. opencode Windows 启动 | ✅ 通过 | `opencode server listening on http://127.0.0.1:4096` |
| 2. opencode-a2a 安装无冲突 | ✅ 通过 | `uv tool install` 一键成功 |
| 3. Provider 配置 | ✅ 通过（间接） | models 列表中可见 `zai-coding-plan/glm-5.1` 等 3 个目标模型 |
| 4. Agent Card 可访问 | ✅ 通过 | `GET /.well-known/agent-card.json` → 200 OK，v1.0 协议，Bearer 鉴权，4 extensions，2 skills |
| 5. 工具调用 / 真实对话 | ❌ 部分失败 | JSON-RPC `SendMessage` 返回 -32602 Invalid parameters；`message/send` 返回 -32601 Method not found（supportedMethods 列表显示服务端只接受 `SendMessage` v0.3 风格） |

#### 根因分析（待解决）
opencode-a2a 1.1.1 README 声明"v1.0 only"，但实际 JSON-RPC 端点：
- method 名仍为 v0.3 风格：`SendMessage`（不是 `message/send`）
- 但 payload schema 是 v1.0 风格（parts 用 `kind` 字段、role 用 `"user"`）
- 文档未公开 v1.0 payload 的完整 schema，需要查 `opencode-a2a` 源码或 doc

#### 备选验证方案
- 安装 a2a-sdk 1.0.2 到本项目 Python 环境，用 SDK 的 `create_client` + `send_message` 调用 opencode-a2a 11001
- SDK 客户端内置 v1.0 schema 正确性，应能解决 -32602

#### 仍未做
- 阶段 1 基础设施（infra/opencode/*.yaml、env-*.env）
- 阶段 2 PoC（端到端）
- 阶段 3 全量切换（端口 + Token）
- 阶段 4 工具迁移
- 阶段 5 清理

#### 风险提示
- 当前 `opencode serve` (port 4096) 和 `opencode-a2a serve` (port 11001) 仍在运行
- 关闭：`powershell -ExecutionPolicy Bypass -File infra\stop-all.ps1`（会自动停止），或手动 Get-Process 清理

---

## [2026-06-02] — 阶段 -1: 代码卫生

### 变更（17 个文件）
- **新增**：`agents/agent_config.py`（单一数据源）、`agents/minimax_agent/`（第 3 槽位）、`infra/*.ps1`（4 个 PowerShell 脚本）、`tests/test_agent_config.py`（19 个单元测试）
- **重构**：`app.py`、`agents/orchestrator/*`（4 个文件）、`utils/agent_caller.py`、`utils/scenarios.py`、`hosts/host_client.py`、`chat.py`、`agents/programming_workflow.py`、`templates/index.html`、`config.py`、`.env.example`、`pyproject.toml`、`requirements.txt`

### 新增 Agent
- MiniMax（M3）：高级分析、架构设计、英文写作
- 端口 10003，端口切换 11003 留到阶段 3

### 移除 Agent
- **Claude（用户决策完全移除）**：`claude_agent/` 目录保留为可执行代码，但不再被 `app.py` 引用
- 端口 10000（Claude）不再使用

### Bug 修复
- `agents/orchestrator/negotiation_bus.py` 缺失 `import threading` 导致的 `NameError`
- `agents/orchestrator/engine.py` 缺失 `import threading`

### 关键 API
- 新增 `GET /api/agent-meta` 路由（前端动态化）
- 新增 `POST /api/agents/toggle` 鉴权（仅允许 `VALID_AGENTS` 内的 agent_id）

### 测试
- 19/19 单元测试通过
- 14 个核心文件 `py_compile` 通过

### 回滚点
- 阶段 -1 完成时无 tag（已识别为风险，阶段 0 开始时创建 `pre-stage-0-poc`）

---

## [历史]

参见 `git log` 与 docs/ 目录下的设计文档：
- `docs/OPENCODE_A2A_INTEGRATION_DESIGN【minimax】.md` — 原始 opencode 集成设计
- `docs/OPENCODE_A2A_INTEGRATION_DESIGN【glm】.md` — 评审与风险评估
- `docs/OPENCODE_A2A_INTEGRATION_DESIGN【deepseek】.md` — 实施深化
- `docs/A2A自动编排升级设计文档.md` — A2A 编排系统设计
- `PROGRESS_REPORT.md` / `SECURITY_FIXES_REPORT.md` / `PROJECT_SUMMARY.md`
