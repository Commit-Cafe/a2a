# OpenCode × A2A 集成设计 — 架构评审报告

> **评审对象**：[OPENCODE_A2A_INTEGRATION_DESIGN.md](./OPENCODE_A2A_INTEGRATION_DESIGN.md)
> **评审日期**：2026-06-02
> **评审方法**：基于 graphify-out 知识图谱（610 nodes / 1269 edges / 52 communities）+ 全量代码审查
> **评审结论**：**有条件通过** — 战略方向正确，战术执行需补充若干关键环节

---

## 一、总体评价

设计文档结构完整、层次清晰，覆盖了从问题背景到迁移路径的完整闭环。对现状痛点的诊断与代码实际情况吻合：

| 文档痛点 | 代码验证 | 结论 |
|----------|---------|------|
| Agent 智能化不足，工具调用靠 LLM 自解释 | `glm_agent/agent_executor.py` 的 `SYSTEM_PROMPT` 含 12 条手写规则 | ✅ 准确 |
| 能力栈薄，仅 12 个自研工具 | `tools.py` 确认 12 个工具，graphify-out 社区 "Agent Tools" cohesion 仅 0.15 | ✅ 准确 |
| 工具权限/审批缺失 | `tools.py` 的 `run_command` 无审批流程，白名单命令直接执行 | ✅ 准确 |
| 会话管理能力弱 | `session_manager.py` 是纯内存 dict + 超时清理线程 | ✅ 准确 |
| Skills 复用性差 | `skill_loader.py` 只做 YAML frontmatter 解析，注入 System Prompt | ✅ 准确 |

graphify-out 的 God Nodes 排名也佐证了这一点：`AgentRegistry`（38 edges）、`WorkflowEngine`（28 edges）、`SessionManager`（24 edges）高度耦合，是架构重构的核心目标。

---

## 二、与现有代码的一致性校验

### 2.1 一致性确认

| 检查项 | 文档描述 | 实际代码 | 结论 |
|--------|---------|---------|------|
| Agent 端口 | 10000/10001/10002 → 11001/11002/11003 | `engine.py` 硬编码 `DEFAULT_AGENT_URLS = [10000, 10001, 10002]` | ✅ |
| 3 个 Agent | Claude/GLM/DeepSeek → GLM/DeepSeek/MiniMax | `app.py` 中 `VALID_AGENTS = ("claude", "glm", "deepseek")` | ✅ |
| 工具数量 | "12 个自研工具" | `tools.py` 确认 12 个 | ✅ |
| SessionManager | "自研 LRUCache" | 纯内存 dict + 后台清理线程 | ✅ |
| 无鉴权 | "所有工具调用 0 审批" | `agent_caller.py` 和 `agent_registry.py` 的 `httpx` 调用均无 Auth header | ✅ |

### 2.2 不一致 / 遗漏

| 检查项 | 文档描述 | 实际代码 | 差异 |
|--------|---------|---------|------|
| "修改文件"清单 | 列出 app.py / config.py / agent_registry.py / engine.py | **遗漏** `agent_caller.py`（不支持 Auth header） | ⚠️ |
| "修改文件"清单 | 未提及 | **遗漏** `programming_workflow.py`（硬编码 Claude+GLM 协作字段） | ⚠️ |
| "修改文件"清单 | 未提及 | **遗漏** `scenarios.py`（graphify-out 检测到 Scenario Manager 社区，10 nodes） | ⚠️ |
| "修改文件"清单 | 未提及 | **遗漏** `hosts/host_client.py`（graphify-out 检测到 Host Client 社区，cohesion 0.53） | ⚠️ |
| "废弃文件" | 未提及 | `chat.py` 同步更新 agent 列表 | ⚠️ |
| "零破坏升级" | "Orchestrator / Web UI 保持不变" | 实际需改 6+ 文件，且有 Auth 侵入性修改 | ⚠️ 描述过于理想 |

---

## 三、关键问题与风险分析

### 3.1 🔴 opencode 的 Windows 兼容性（严重度：高）

**现状**：
- 项目使用 `启动器.bat`（Windows 批处理），开发环境为 Windows
- opencode 是 Go 编写的 TUI/CLI，**官方推荐 WSL**，Windows 原生支持为实验性质
- 项目已有 DevContainer 配置（graphify-out 检测到 DevContainer Config 社区），说明团队对 WSL/Linux 环境有经验

**风险**：
- opencode `serve` 模式在 Windows 原生 PowerShell 下可能不稳定
- 文件系统路径差异（Windows `D:\` vs WSL `/mnt/d/`）可能导致工作区配置混乱
- Go TUI 库（bubbletea）在 Windows Terminal 下的渲染兼容性未知

**建议方案**：

```
方案 A（推荐）：WSL 隔离方案
├── Windows 侧：Flask Web UI (7860) + Orchestrator (Python)
├── WSL 侧：3 × opencode serve (4096/4097/4098) + 3 × oc-a2a (11001/11002/11003)
└── 通信：通过 127.0.0.1 桥接（WSL2 支持 localhost 转发）

方案 B（备选）：Windows 原生方案
├── 先做 PoC 验证 opencode 在 Windows 下能正常 serve
├── 如果失败，回退方案 A
└── 额外工作：路径统一处理（Path → POSIX）
```

**行动项**：
- [ ] 在阶段 0 中验证 opencode 在 Windows PowerShell 下 `opencode serve --port 4096` 是否正常
- [ ] 如失败，验证 WSL2 环境下的 localhost 转发是否通畅

### 3.2 🔴 opencode-a2a 的成熟度风险（严重度：高）

**现状**：
- opencode-a2a PyPI 版本为 0.3.0 alpha
- 状态存储仅 SQLite/内存，无外部存储选项
- 进程监管需 BYO（systemd/Docker），Windows 上需自行写 PowerShell 脚本
- 与现有 `a2a-sdk>=1.0.0` 可能存在版本冲突

**风险**：
- alpha 软件的 API 可能在后续版本中 breaking change
- `opencode-a2a` 依赖的 `a2a-sdk` 版本可能与项目当前的 `a2a-sdk>=1.0.0` 不兼容
- SSE → JSON-RPC 转换链路在长时间任务（>60s）下可能丢事件

**建议方案**：

```
方案 A（推荐）：双 venv 隔离
├── 现有 Python 环境（venv-main）：Flask + Orchestrator + a2a-sdk 1.0.0
├── opencode-a2a 环境（venv-bridge）：opencode-a2a + 其依赖的 a2a-sdk 版本
└── 两个 venv 通过 HTTP 通信，互不影响

方案 B（备选）：自研轻量适配层
├── 不使用 opencode-a2a
├── 参考现有 agent_executor.py 模式，写一个 opencode-http-bridge
│   ├── 接收 A2A 请求（JSON-RPC）
│   ├── 转换为 opencode serve 的 HTTP/SSE 请求
│   └── 将 opencode 响应转换回 A2A 格式
└── 优点：完全可控；缺点：需自研和维护
```

**行动项**：
- [ ] 在阶段 0 中创建隔离 venv，安装 opencode-a2a，验证 `import` 无冲突
- [ ] 验证 opencode-a2a 的 SSE ping + reconnect 机制在 >60s 任务下是否稳定

### 3.3 🟡 "零破坏升级"前提条件不成立（严重度：中）

**具体代码冲突点**：

**冲突 1：AgentCaller 不支持 Auth header**

```python
# agent_caller.py - AgentCaller.__init__
# 当前：只有 base_url, timeout, max_retries
# 需要：增加 headers 参数
def __init__(self, base_url: str, timeout: float = 300.0, max_retries: int = 3, retry_delay: float = 2.0):
    # 缺少 headers 参数
```

**冲突 2：AgentRegistry 健康检查不传 Auth**

```python
# agent_registry.py - _check_one()
async def _check_one(self, url: str) -> bool:
    async with httpx.AsyncClient(timeout=5.0) as client:
        resp = await client.get(f"{url}/.well-known/agent-card.json")
        # 没有 Authorization header → 如果 oc-a2a 开启 Bearer 鉴权，这里会 401
```

**冲突 3：programming_workflow.py 硬编码 Claude+GLM**

```python
# programming_workflow.py - WorkflowSession
claude_analysis: str = ""      # 字段名硬编码 claude
glm_perspective: str = ""      # 字段名硬编码 glm
claude_proposal: str = ""      # 协作逻辑也是 Claude+GLM 双角色
```

**冲突 4：app.py 双路径实例化**

```python
# app.py 同时保留了 AgentPool（A2A 调用）和直接实例化的 Agent 对象
agent_pool = AgentPool()           # A2A 路径
agent_pool.register("glm", ...)    # A2A URL
glm_agent = GLMAgent(...)          # 直接实例化 → 切换后需删除
```

**建议**：
- 将"零破坏升级"改为**"渐进式迁移"**
- 补充完整的"修改文件"清单（见下方第五节）

### 3.4 🟡 三 Agent 共享工作区的并发冲突（严重度：中）

**现状**：文档提出"Orchestrator 层面做文件占用登记"，但这个方案脆弱——如果 Orchestrator 重启，登记信息丢失。

**建议方案**：

```
方案 A（推荐）：Git Worktree 隔离
├── 主工作区：D:/projects/shared-workspace (main branch)
├── GLM worktree：D:/projects/shared-workspace-glm (branch: agent/glm)
├── DeepSeek worktree：D:/projects/shared-workspace-deepseek (branch: agent/deepseek)
├── MiniMax worktree：D:/projects/shared-workspace-minimax (branch: agent/minimax)
└── 合并策略：任务完成后 git merge → main，冲突由 Orchestrator 协调解决

方案 B（备选）：文件所有权声明
├── TaskPlan 增加 file_ownership: Dict[str, List[str]] 字段
│   {"glm": ["docs/PRD.md"], "deepseek": ["src/main.py", "src/utils.py"]}
├── Orchestrator 下发任务前检查 file_ownership 无交叉
├── Agent 执行时只允许编辑声明的文件
└── 优点：实现简单；缺点：需要 LLM 自律遵守
```

### 3.5 🟡 MiniMax Provider 适配（严重度：中）

**现状**：文档中 MiniMax 为占位，但这个问题影响架构设计。

**需验证的关键问题**：
1. MiniMax API 是否兼容 OpenAI 格式（`/chat/completions` 接口）？
2. opencode 的 provider 列表是否包含 MiniMax？
3. 如果不兼容，是否需要通过 OpenRouter 桥接？

**建议**：
- 如果 MiniMax 提供 OpenAI 兼容接口 → 直接在 opencode 中配置为 OpenAI-compatible provider
- 如果不兼容 → 通过 OpenRouter 桥接，或使用 MiniMax 官方 MCP server（如有）
- **在阶段 0 中一并验证**

---

## 四、架构层面的替代方案评估

### 4.1 方案对比

| 维度 | 方案 A：全面 opencode 化（原文档） | 方案 B：保留现有架构 + 引入 MCP | 方案 C：混合方案 |
|------|------|------|------|
| 改动范围 | 大（6+ 进程、8+ 文件） | 中（2-3 文件） | 中（4-5 文件） |
| 外部依赖 | opencode + opencode-a2a | mcp Python 包 | opencode（仅 DeepSeek） |
| 风险等级 | 高（alpha 软件 + Windows 兼容） | 低（增量改进） | 中（部分依赖 opencode） |
| 收益上限 | 高（完整能力栈） | 中（MCP 生态 + 权限） | 中高 |
| 回滚难度 | 高 | 低 | 中 |
| 开发周期 | 3-4 周 | 1-2 周 | 2-3 周 |

### 4.2 方案 B 详细说明：保留现有架构 + 引入 MCP

```
核心思路：不替换 Agent 底座，而是在现有 tools.py 上增加 MCP 协议层

改造点：
1. tools.py 的 12 个工具 → 通过 MCP Server 暴露（使用 mcp Python 包）
   - 保留现有函数实现
   - 增加一个 MCP Server wrapper
   - Agent 通过 MCP Client 调用

2. 增加轻量权限审批层
   - 在 agent_caller.py 中增加 pre_check hook
   - 高风险操作（write_file, run_command）需要 Orchestrator 审批
   - 审批结果缓存到 SessionManager

3. 将 Matt Pocock skills 改为 MCP Resource
   - skill_loader.py 改为 MCP Resource Provider
   - 任何 Agent 通过 MCP 协议都能访问 skills

4. SessionManager 增强
   - 增加文件持久化（JSON/SQLite）
   - 增加断点续传支持

优点：
- 不引入 opencode 外部依赖
- 增量改进，风险可控
- 保持现有 Flask Web UI + A2A 架构不变
- MCP 生态仍然可以接入

缺点：
- 无法获得 opencode 的 TUI 能力
- 权限审批需要自研
- 没有 opencode 的原生上下文管理
```

### 4.3 方案 C 详细说明：混合方案

```
核心思路：DeepSeek Agent 走 opencode（代码能力最大化），GLM/MiniMax 保留现有架构

改造点：
1. DeepSeek Agent → opencode + oc-a2a
   - 端口：opencode:4097, oc-a2a-deepseek:11002
   - 权限模式：Bypass（代码 Agent 需要高效执行）
   - 获得 MCP 生态 + 原生工具栈

2. GLM Agent → 保留现有架构 + MCP
   - 端口：保持 10001
   - tools.py 工具通过 MCP 暴露
   - 中文理解/内容生成不需要 opencode 的高级能力

3. MiniMax Agent → 新建，参考 GLM 架构
   - 端口：10003
   - OpenAI-compatible provider 配置

4. Orchestrator → 修改 AgentPool 支持混合模式
   - DeepSeek 走 A2A + Bearer (11002)
   - GLM/MiniMax 走 A2A 无鉴权 (10001/10003)

优点：
- 风险分散：只有 DeepSeek 一个 Agent 依赖 opencode
- 深度验证：通过一个 Agent 全面评估 opencode
- 渐进迁移：验证成功后再扩展到其他 Agent

缺点：
- 架构不统一，维护两套模式
- Orchestrator 需要支持两种调用方式
```

### 4.4 推荐方案

> **推荐方案 C（混合方案）** 作为阶段 0-2 的执行策略。
>
> 理由：
> 1. 将风险控制在单个 Agent 范围内
> 2. 能充分验证 opencode 的价值
> 3. 验证成功后可平滑升级为方案 A（全面 opencode 化）
> 4. 验证失败可回退为方案 B（纯 MCP 改造）
>
> **决策点**：阶段 2 结束后（DeepSeek + opencode 端到端验证通过），决定是否扩展到 GLM/MiniMax。

---

## 五、补充的"修改文件"清单

在原文档基础上补充以下文件：

| 文件 | 原文档 | 补充说明 | 变更类型 |
|------|--------|---------|---------|
| `utils/agent_caller.py` | ❌ 未列出 | `AgentCaller.__init__` 增加 `headers` 参数；`_call_*` 方法传递 Auth header | 修改 |
| `agents/programming_workflow.py` | ❌ 未列出 | `WorkflowSession` 字段从 `claude_analysis/glm_perspective` 改为通用 agent 名称；协作逻辑从 Claude+GLM 双角色改为可配置多角色 | 重写 |
| `hosts/host_client.py` | ❌ 未列出 | `interactive_mode()` 和场景函数中的 agent 名称更新 | 修改 |
| `utils/scenarios.py` | ❌ 未列出 | graphify-out 显示 Scenario Manager 社区有 10 nodes，场景管理器中的 Claude → MiniMax 替换 | 修改 |
| `chat.py` | 原文档提到但无具体改动 | `chat_with_agent()` 的 agent 列表和 URL 更新 | 修改 |
| `agents/orchestrator/negotiation_bus.py` | ❌ 未列出 | 协商参与者的默认列表可能硬编码了 claude/glm | 检查 |
| `agents/orchestrator/prompts.py` | ❌ 未列出 | 编排 prompt 中可能引用了 Claude 相关描述 | 检查 |

---

## 六、迁移路径优化建议

### 6.1 增加"阶段 0：技术验证"（1 天）

原文档的阶段 1 直接进入"基础设施准备"，但缺少对核心技术假设的验证。

```
阶段 0：技术验证（1天，5 个验证点）
──────────────────────────────────────
[ ] 验证点 1：Windows/WSL 环境下 opencode serve 启动成功
    - PowerShell: opencode serve --port 4096
    - 预期：HTTP 4096 端口响应 /health

[ ] 验证点 2：opencode-a2a 安装无依赖冲突
    - pip install opencode-a2a（在隔离 venv 中）
    - python -c "import opencode_a2a" 无报错
    - 与现有 a2a-sdk>=1.0.0 无版本冲突

[ ] 验证点 3：GLM Provider 通过 opencode 调用成功
    - opencode auth login（选择 OpenAI-compatible，配置 GLM base URL + key）
    - opencode chat "你好" → 返回 GLM 响应

[ ] 验证点 4：opencode-a2a Agent Card 可访问
    - opencode-a2a serve（连接到 opencode serve）
    - curl http://127.0.0.1:11001/.well-known/agent-card.json → 200

[ ] 验证点 5：MCP 工具调用工作
    - opencode 配置 MCP filesystem server
    - 通过 opencode-a2a 发送"读取文件"任务 → 成功返回文件内容

通过标准：5/5 绿灯 → 进入阶段 1
        3-4/5 → 评估具体失败项，决定是否继续
        <3/5 → 放弃方案 A，改用方案 B（保留现有架构 + MCP）
```

### 6.2 调整阶段 2 为更小的粒度

```
阶段 2 拆分为 3 个子阶段：

阶段 2a：opencode + oc-a2a 启动验证（半天）
├── 启动 opencode serve (GLM provider)
├── 启动 oc-a2a-glm (11001)
├── curl 验证 Agent Card
└── 通过标准：Agent Card 返回正确 JSON

阶段 2b：工具调用验证（半天）
├── 通过 curl/Postman 发送 A2A 请求
├── 验证 MCP filesystem 工具（read_file / write_file）
├── 验证 bash 工具（run_command）
└── 通过标准：3 个工具调用成功

阶段 2c：Orchestrator 集成验证（1天）
├── 修改 AgentPool.register() 增加 headers 参数
├── 修改 AgentRegistry._check_one() 增加 Auth header
├── Flask Web UI → Orchestrator → oc-a2a-glm 端到端
└── 通过标准：Web UI 发送消息 → GLM 通过 opencode 返回响应
```

### 6.3 增加明确的回滚标准

```
回滚触发条件（任一满足即回滚）：
1. opencode 进程在 24 小时内崩溃 >3 次
2. 工具调用成功率 <90%（统计 100 次调用）
3. SSE 流式输出中断率 >10%
4. opencode-a2a 与 a2a-sdk 版本冲突无法解决
5. Windows/WSL 环境下 opencode serve 无法稳定运行 >1 小时

回滚步骤：
1. 停止 oc-a2a-* 和 opencode serve 进程
2. 恢复 app.py 中 AgentPool 的 URL 为 10000-10002
3. 重启 Flask Web UI
4. 预计回滚耗时：<10 分钟
```

---

## 七、文档遗漏项汇总

| # | 遗漏项 | 建议处理 |
|---|--------|---------|
| 1 | `agent_caller.py` 不支持 Auth header | 加入"修改文件"清单，优先级 P0 |
| 2 | `programming_workflow.py` 硬编码 Claude+GLM | 加入"修改文件"清单，优先级 P1 |
| 3 | `scenarios.py` 场景管理器未提及 | 加入"修改文件"清单，优先级 P1 |
| 4 | `host_client.py` 交互模式未提及 | 加入"修改文件"清单，优先级 P2 |
| 5 | `negotiation_bus.py` 参与者列表可能硬编码 | 需代码检查后确认 |
| 6 | `prompts.py` 编排 prompt 可能引用 Claude | 需代码检查后确认 |
| 7 | 测试策略缺失（阶段 5 才写测试） | 每个阶段增加验证用例 |
| 8 | opencode 版本锁定策略不明确 | 明确使用 `uv tool install opencode==x.y.z` |
| 9 | 6 个进程的日志聚合方案缺失 | 建议统一 JSON 格式 + PowerShell 脚本聚合 |
| 10 | 回滚方案缺少触发条件和具体步骤 | 见上方 6.3 节 |
| 11 | MiniMax Provider 兼容性未验证 | 纳入阶段 0 验证 |
| 12 | 共享工作区并发冲突对策过弱 | 建议改用 git worktree |

---

## 八、开放问题的补充意见

### 8.1 关于原文档 8.2 节"开放问题"的逐条回复

| # | 原问题 | 评审意见 |
|---|--------|---------|
| 1 | 是否保留独立 Claude Agent？ | **建议不保留**。GLM-5.1 中文能力足够，MiniMax 补充分析能力。减少一个 Agent 降低系统复杂度。如未来需要 Claude，可作为第四槽位 11000。 |
| 2 | 是否启用请求级模型覆盖？ | **建议暂不启用**。增加复杂度且使用场景不明确。可在阶段 4 后根据实际需求评估。 |
| 3 | TUI 是否做打包发布？ | **建议不做**。Power User 可直接 `opencode` 命令使用，普通用户走 Web UI。打包发布增加维护负担。 |
| 4 | 会话同步方向？ | **建议单向：Orchestrator → opencode**。双向同步复杂度高，且 opencode 的会话状态对 Orchestrator 来说是黑盒。通过 `tasks/get` 查询状态即可。 |
| 5 | MCP 自研部分优先级？ | **同意 P2 推迟**。weather / github-trending 非核心能力，可后续按需添加。 |

### 8.2 关于原文档 8.3 节"不确定事项"的补充

| 不确定事项 | 评审补充 |
|-----------|---------|
| opencode Windows 原生稳定性 | **需 PoC 验证**。建议优先试 WSL 方案 |
| MiniMax API 接入方式 | 需用户确认。建议先查 MiniMax 官方文档是否提供 OpenAI 兼容接口 |
| opencode-a2a 与 a2a-sdk 兼容性 | **高风险**。两者都依赖 protobuf，版本号不同可能导致序列化不兼容 |

---

## 九、推荐行动路线

```
Week 1
├── Day 1：阶段 0 — 技术验证（5 个验证点）
├── Day 2：评审会议 — 基于阶段 0 结果决定方案 A/B/C
└── Day 3-5：阶段 1 — 基础设施准备
    ├── 创建 infra/ 目录结构
    ├── 编写 start-all.ps1 / stop-all.ps1
    └── 配置 opencode provider（GLM 优先）

Week 2
├── Day 1-2：阶段 2a/2b — 单 Agent PoC（GLM）
├── Day 3：阶段 2c — Orchestrator 集成
├── Day 4-5：决策点 — 扩展到 DeepSeek/MiniMax 或回退
└── 决策：方案 A（全面 opencode 化）vs 方案 B（纯 MCP）

Week 3（如果选方案 A）
├── 阶段 3：三个 Agent 全量切换
├── 阶段 4 开始：工具与 Skills 迁移
└── 端到端测试

Week 3（如果选方案 B）
├── tools.py → MCP Server 改造
├── 权限审批层开发
└── 端到端测试
```

---

## 十、评审结论

| 维度 | 评分 | 说明 |
|------|------|------|
| 问题诊断 | ⭐⭐⭐⭐⭐ | 与代码实际高度一致 |
| 架构设计 | ⭐⭐⭐⭐ | 方向正确，但 Windows 兼容性考虑不足 |
| 迁移路径 | ⭐⭐⭐ | 缺少阶段 0 验证、回滚标准不够具体 |
| 风险评估 | ⭐⭐⭐ | 主要风险已识别，但严重度评估偏低 |
| 完整性 | ⭐⭐⭐ | 遗漏 6+ 个需修改的文件，场景管理器/Host Client 未覆盖 |
| 可执行性 | ⭐⭐⭐ | 阶段 2 范围偏大，建议拆细 |

> **评审结论：有条件通过。** 建议在补充阶段 0 技术验证、修正"修改文件"清单、明确回滚标准后，进入实施阶段。优先推荐方案 C（混合方案）作为起步策略。

---

## 附录：graphify-out 关键发现

以下来自 graphify-out 知识图谱分析，供参考：

### A.1 核心模块依赖关系（God Nodes Top 5）

| 排名 | Node | 边数 | 说明 |
|------|------|------|------|
| 1 | `AgentRegistry` | 38 | 最核心的抽象，几乎所有模块都依赖它 |
| 2 | `SecretStr` | 29 | API Key 安全封装，与所有 Agent 模块关联 |
| 3 | `WorkflowEngine` | 28 | 工作流引擎，与编排、任务、协商紧密耦合 |
| 4 | `AgentInfo` | 27 | Agent 注册信息模型 |
| 5 | `Result` | 25 | 统一返回类型，贯穿所有 Agent |

### A.2 关键跨社区桥接（高介数中心性）

| 桥接节点 | 连接的社区 | 介数中心性 | 迁移影响 |
|----------|-----------|-----------|---------|
| `ClaudeAgent` | Flask Web App / Programming Workflow / GLM Agent / Agent Shared / Session Manager | 0.182 | 替换为 MiniMax 后，所有相关社区都需检查 |
| `ErrorCode` | GLM Agent / Claude Agent / Agent Shared / DeepSeek Agent | 0.115 | 错误处理是跨 Agent 共享的，迁移时需统一 |
| `LRUCache` | Flask Web App / Agent Shared / Claude Agent / Programming Workflow / Orchestrator Engine | 0.109 | 缓存机制影响多个社区，替换时需谨慎 |

### A.3 需关注的知识盲区

- **68 个孤立节点**：graphify-out 检测到 68 个只有 ≤1 连接的节点，可能是未文档化的组件或遗漏的依赖关系
- **11 个薄社区被省略**：这些社区可能包含边缘但重要的功能模块

---

> **本文档为评审报告，基于 2026-06-02 的代码快照编写。如有疑问请与架构评审人员讨论。**
