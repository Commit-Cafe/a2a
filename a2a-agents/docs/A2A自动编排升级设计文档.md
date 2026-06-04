# A2A 全自动编排引擎升级设计文档

> 版本：v2.0 | 日期：2026-05-20 | 状态：设计阶段

---

## 一、现状分析

### 1.1 当前架构

```
用户 → Flask Web UI → 硬编码意图识别(正则) → 固定流程 → 返回结果
```

**具体问题：**

| 问题 | 说明 |
|------|------|
| 硬编码路由 | 正则匹配"让XX去..."，只能识别固定句式 |
| 固定协作流程 | 委派是3步固定流程，讨论是奇偶轮切换，无法动态调整 |
| 新增 Agent 成本高 | 加一个 Agent 需要改 app.py / run.py / index.html / config.py 等多个文件 |
| 无能力感知 | 编排层不知道每个 Agent 擅长什么，无法智能分配 |
| Agent 间无法自主通信 | 所有 Agent 间通信必须经过 Flask 中间层转发 |

### 1.2 A2A 协议当前使用情况

当前只用了 A2A 协议的基础通信层：
- ✅ AgentCard 发布（`/.well-known/agent-card.json`）
- ✅ JSON-RPC 消息收发
- ✅ SSE 流式输出
- ✅ Task 状态管理（WORKING → COMPLETED）

**未使用的高级能力：**
- ❌ Agent 动态发现（当前硬编码 URL）
- ❌ Agent 能力查询与匹配（当前硬编码分配）
- ❌ Task 上下文关联（contextId 跨任务关联）
- ❌ Agent 间直接通信（当前全部走中间层）
- ❌ 动态工作流编排

---

## 二、升级目标

### 2.1 核心目标

将系统从**手动硬编码编排**升级为**全自动智能编排**：

```
用户 → 自然语言 → 编排引擎 → 自动分析任务 → 动态选择 Agent → 自主协作 → 返回结果
```

### 2.2 四大编排模式

| 模式 | 说明 | 触发场景 |
|------|------|---------|
| **智能单 Agent 路由** | 根据任务内容自动选择最合适的单个 Agent | 简单问答、天气查询、代码编写 |
| **多 Agent 任务分解** | 复杂任务自动拆解为子任务，分配给不同 Agent 并行/串行执行 | "做一个项目从需求到代码" |
| **Agent 间自主协商** | Agent 之间直接通信协作，无需中间调度 | 讨论辩论、技术选型、代码审查 |
| **动态工作流** | 编排引擎根据任务类型动态组装执行流程 | 编程协作、研究报告、多步骤分析 |

### 2.3 设计原则

1. **零硬编码**：新增 Agent 只需启动服务 + 注册，编排引擎自动发现
2. **Agent 自治**：Agent 之间可以直接 A2A 通信，不强制经过编排层
3. **向后兼容**：保留现有 Web UI，用户体验平滑过渡
4. **渐进式**：可分阶段实施，每个阶段独立可用

---

## 三、整体架构设计

### 3.1 架构图

```
┌─────────────────────────────────────────────────────────────────────┐
│                           用户层                                     │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────────┐  │
│  │  Web UI      │  │  CLI / API   │  │  任意 A2A Client         │  │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────────────────┘  │
│         └──────────────────┼──────────────────┘                     │
├────────────────────────────┼────────────────────────────────────────┤
│                   编排引擎层 (Orchestrator)                          │
│         ┌──────────────────▼──────────────────┐                     │
│         │         Orchestrator Engine          │                     │
│         │  ┌────────────────────────────────┐  │                     │
│         │  │ 1. TaskAnalyzer   任务分析器    │  │                     │
│         │  │ 2. AgentRegistry  Agent注册表   │  │                     │
│         │  │  │   ├─ SkillMatcher 能力匹配   │  │                     │
│         │  │  │   └─ HealthMonitor 健康监控  │  │                     │
│         │  │ 3. WorkflowEngine  工作流引擎   │  │                     │
│         │  │  │   ├─ Planner      规划器    │  │                     │
│         │  │  │   ├─ Executor     执行器    │  │                     │
│         │  │  │   └─ Monitor      监控器    │  │                     │
│         │  │ 4. NegotiationBus  协商总线    │  │                     │
│         │  └────────────────────────────────┘  │                     │
│         └──────────────┬──────────────────────┘                     │
│                        │ A2A Protocol (JSON-RPC)                    │
├────────────────────────┼────────────────────────────────────────────┤
│                   Agent 层                                          │
│         ┌──────────────┼──────────────────┐                        │
│         │              │                  │                        │
│  ┌──────▼──────┐ ┌─────▼──────┐ ┌────────▼────────┐               │
│  │ Claude Agent│ │ GLM Agent  │ │ DeepSeek Agent  │  ...可扩展    │
│  │  :10000     │ │  :10001    │ │  :10002         │               │
│  │ AgentCard   │ │ AgentCard  │ │ AgentCard       │               │
│  │ A2A Client  │ │ A2A Client │ │ A2A Client      │               │
│  └─────────────┘ └────────────┘ └─────────────────┘               │
│                                                                    │
│         Agent 之间可直接 A2A 通信（自主协商模式）                    │
└────────────────────────────────────────────────────────────────────┘
```

### 3.2 关键变化

| 维度 | 当前 | 升级后 |
|------|------|--------|
| Agent 发现 | 硬编码 URL + 端口 | AgentRegistry 动态注册 + AgentCard 能力查询 |
| 任务路由 | 正则匹配意图 | TaskAnalyzer LLM 智能分析 |
| 协作模式 | 固定 3 种（对话/委派/讨论） | 动态 4 种 + 可组合 |
| Agent 间通信 | 必须经过 Flask 中间层 | Agent 可直接 A2A 通信 |
| 新增 Agent | 改 5+ 文件 | 启动服务 + 自动注册 |

---

## 四、核心模块详细设计

### 4.1 AgentRegistry — Agent 注册表

**职责**：管理所有可用 Agent 的注册、发现、健康检查

```python
class AgentRegistry:
    """
    Agent 注册中心
    - 启动时扫描配置的 Agent URL 列表
    - 自动获取每个 Agent 的 AgentCard
    - 定期健康检查
    - 支持动态注册/注销
    """

    async def register(self, url: str) -> AgentInfo
    async def unregister(self, agent_id: str) -> bool
    async def discover_all(self) -> List[AgentInfo]
    async def get_by_skill(self, skill_tags: List[str]) -> List[AgentInfo]
    async def get_by_capability(self, capability: str) -> List[AgentInfo]
    async def health_check(self) -> Dict[str, bool]
```

**AgentInfo 数据结构：**

```python
@dataclass
class AgentInfo:
    agent_id: str           # 唯一标识
    name: str               # 显示名称
    url: str                # A2A 服务地址
    description: str        # 能力描述
    skills: List[AgentSkill] # 技能列表（来自 AgentCard）
    capabilities: Dict      # 能力（streaming, pushNotifications 等）
    tags: List[str]         # 标签（coding, chinese, reasoning 等）
    status: str             # available / busy / unavailable
    last_health_check: float
```

**AgentCard 增强**：在每个 Agent 的 `__main__.py` 中，扩展 AgentCard 的 skills 和 tags，使其更精确地描述能力：

| Agent | skills | tags | 擅长 |
|-------|--------|------|------|
| Claude | 高级分析、推理、架构设计、总结 | reasoning, architecture, english, summary | 复杂推理、英文任务、架构设计 |
| GLM | 中文理解、内容生成、知识问答 | chinese, generation, knowledge, qa | 中文任务、内容创作、知识查询 |
| DeepSeek | 代码编写、逻辑推理、数学分析 | coding, reasoning, math, technical | 代码任务、数学问题、技术分析 |

### 4.2 TaskAnalyzer — 任务分析器

**职责**：理解用户意图，输出结构化任务描述

```python
class TaskAnalyzer:
    """
    使用 LLM 分析用户输入，输出结构化任务描述
    不使用正则，而是让 LLM 理解语义
    """

    async def analyze(self, user_message: str, available_agents: List[AgentInfo]) -> TaskPlan:
        """
        分析用户消息，返回 TaskPlan：
        - task_type: chat / delegate / decompose / collab / workflow
        - complexity: simple / medium / complex
        - required_skills: ["coding", "chinese", ...]
        - suggested_agents: [AgentInfo, ...]
        - sub_tasks: [SubTask, ...]  # 仅 decompose/workflow 类型
        - execution_strategy: sequential / parallel / discuss / workflow
        """
```

**TaskPlan 数据结构：**

```python
@dataclass
class TaskPlan:
    plan_id: str
    task_type: str           # chat / delegate / decompose / collab / workflow
    complexity: str          # simple / medium / complex
    user_message: str
    required_skills: List[str]
    suggested_agents: List[str]  # agent_id 列表
    sub_tasks: List[SubTask]
    execution_strategy: str  # sequential / parallel / discuss / workflow
    confidence: float        # 分析置信度

@dataclass
class SubTask:
    task_id: str
    description: str
    assigned_agent: str      # agent_id，可为空（由引擎决定）
    depends_on: List[str]    # 依赖的子任务 ID
    priority: int
```

**Prompt 设计**（TaskAnalyzer 内部使用的 LLM Prompt）：

```
你是一个任务分析器。根据用户输入，分析任务类型并推荐合适的 Agent。

可用 Agent：
- Claude: 擅长高级分析、推理、架构设计、英文任务
- GLM: 擅长中文理解、内容生成、知识问答
- DeepSeek: 擅长代码编写、逻辑推理、数学分析、技术问题

请分析用户输入，返回 JSON：
{
  "task_type": "chat|delegate|decompose|collab|workflow",
  "complexity": "simple|medium|complex",
  "required_skills": ["coding", "reasoning", ...],
  "suggested_agents": ["claude", ...],
  "sub_tasks": [{"description": "...", "assigned_agent": "deepseek", "depends_on": []}],
  "execution_strategy": "sequential|parallel|discuss|workflow",
  "confidence": 0.9
}
```

### 4.3 WorkflowEngine — 工作流引擎

**职责**：根据 TaskPlan 动态执行工作流

```python
class WorkflowEngine:
    """
    动态工作流引擎
    - 根据 TaskPlan 创建执行图 (DAG)
    - 管理子任务的并行/串行执行
    - 处理 Agent 间依赖关系
    - 收集和合并结果
    """

    async def execute(self, plan: TaskPlan, on_progress: Callable) -> WorkflowResult:
        """
        执行工作流：
        1. 根据 execution_strategy 选择执行模式
        2. sequential: 串行执行 sub_tasks
        3. parallel: 无依赖的 sub_tasks 并行执行
        4. discuss: Agent 间多轮讨论
        5. workflow: 4阶段编程协作流
        """

    async def _execute_sequential(self, tasks: List[SubTask]) -> List[TaskResult]
    async def _execute_parallel(self, tasks: List[SubTask]) -> List[TaskResult]
    async def _execute_discussion(self, agents: List[str], topic: str, rounds: int) -> DiscussionResult
    async def _execute_workflow(self, plan: TaskPlan) -> WorkflowResult
```

**四种执行模式：**

#### 模式1：智能单 Agent 路由（chat）

```
用户消息 → TaskAnalyzer → 选择最优 Agent → 直接调用 → 返回
```

适用于：简单问答、天气查询、代码编写等单一任务。

#### 模式2：多 Agent 任务分解（decompose）

```
用户消息 → TaskAnalyzer → 拆解为子任务 → DAG 执行图 → 并行/串行执行 → 合并结果
```

示例：用户说"做一个贪吃蛇游戏"
```
子任务1(DeepSeek): 编写游戏核心逻辑代码
子任务2(GLM): 编写游戏说明文档
子任务1 → 子任务3(Claude): 审查代码质量
子任务2 + 子任务3 → 最终汇总
```

#### 模式3：Agent 间自主协商（collab）

```
用户话题 → 选择参与 Agent → Agent 之间直接 A2A 通信 → 多轮讨论 → 总结
```

关键变化：Agent 之间不再经过 Flask 中间层，而是直接通过 A2A 协议互相发消息。

实现方式：给每个 Agent 的 agent_executor 增加一个 A2A Client 能力：
```python
class ClaudeAgent:
    # 新增：Agent 内置 A2A Client，可直接调用其他 Agent
    async def delegate_to(self, target_agent_url: str, task: str) -> str:
        """直接通过 A2A 协议调用另一个 Agent"""
        async with httpx.AsyncClient() as client:
            resolver = A2ACardResolver(httpx_client=client, base_url=target_agent_url)
            card = await resolver.get_agent_card()
            a2a_client = await create_client(agent=card, client_config=...)
            # 发送消息并获取结果
            ...
```

#### 模式4：动态工作流（workflow）

```
用户需求 → TaskAnalyzer → 生成阶段计划 → 阶段1 → 阶段2 → ... → 最终交付
```

保留现有编程协作工作流的 4 阶段结构，但：
- 阶段内的 Agent 选择由 SkillMatcher 动态决定
- 阶段数量和内容根据任务复杂度动态调整
- 迭代审查环节可动态引入更多 Agent

### 4.4 NegotiationBus — 协商总线

**职责**：管理 Agent 间的直接通信通道

```python
class NegotiationBus:
    """
    Agent 间协商通信总线
    - 建立 Agent 间的 A2A 通信通道
    - 管理多轮对话上下文
    - 支持广播和点对点消息
    """

    async def start_negotiation(self, agents: List[str], topic: str, config: NegotiationConfig) -> str
    async def send_message(self, from_agent: str, to_agent: str, message: str) -> str
    async def broadcast(self, from_agent: str, message: str) -> Dict[str, str]
    async def get_negotiation_result(self, session_id: str) -> NegotiationResult
```

---

## 五、API 接口设计

### 5.1 统一入口（替代现有的 /api/chat, /api/delegate, /api/collab）

```
POST /api/orchestrate
```

**请求体：**
```json
{
  "message": "帮我做一个贪吃蛇游戏",
  "session_id": "xxx",
  "req_id": "xxx",
  "options": {
    "max_rounds": 5,
    "preferred_agent": null,
    "mode": "auto"
  }
}
```

**响应（SSE 流式）：**
```
data: {"phase": "analyzing", "message": "正在分析任务..."}
data: {"phase": "plan", "plan": {...}}
data: {"phase": "routing", "agent": "deepseek", "message": "选择 DeepSeek 执行代码编写"}
data: {"phase": "executing", "sub_task": "编写游戏核心逻辑", "agent": "deepseek", "status": "running"}
data: {"phase": "chunk", "agent": "deepseek", "data": "..."}
data: {"phase": "sub_task_done", "sub_task": "编写游戏核心逻辑", "result": "..."}
data: {"phase": "completed", "summary": {...}}
```

### 5.2 Agent 管理 API

```
GET  /api/agents                    # 列出所有已注册 Agent
POST /api/agents/register           # 注册新 Agent
DELETE /api/agents/{agent_id}       # 注销 Agent
GET  /api/agents/{agent_id}/status  # Agent 状态
GET  /api/agents/{agent_id}/card    # 获取 AgentCard
```

### 5.3 保留兼容 API

```
POST /api/chat       # 保留，内部转发到 /api/orchestrate
POST /api/delegate   # 保留，内部转发到 /api/orchestrate
POST /api/collab     # 保留，内部转发到 /api/orchestrate
```

---

## 六、文件结构变化

### 6.1 新增文件

```
agents/
  orchestrator/
    __init__.py
    engine.py              # OrchestratorEngine 主引擎
    task_analyzer.py       # TaskAnalyzer 任务分析器
    agent_registry.py      # AgentRegistry Agent注册表
    skill_matcher.py       # SkillMatcher 能力匹配器
    workflow_engine.py     # WorkflowEngine 工作流引擎
    negotiation_bus.py     # NegotiationBus 协商总线
    models.py              # 数据模型（TaskPlan, SubTask, AgentInfo 等）
    prompts.py             # TaskAnalyzer 使用的 Prompt 模板
```

### 6.2 修改文件

```
app.py                    # 大幅简化：移除硬编码路由逻辑，改为调用编排引擎
agents/claude_agent/
  agent_executor.py       # 新增 A2A Client 能力（可调用其他 Agent）
  __main__.py             # 增强 AgentCard 的 skills 和 tags
agents/glm_agent/
  agent_executor.py       # 同上
  __main__.py             # 同上
agents/deepseek_agent/
  agent_executor.py       # 同上
  __main__.py             # 同上
config.py                 # 新增编排引擎配置项
run.py                    # 新增编排引擎初始化步骤
templates/index.html      # Web UI 适配新 API（统一入口）
```

### 6.3 可删除文件

```
# 编程工作流的硬编码逻辑将被 workflow_engine.py 替代
agents/programming_workflow.py  # 保留参考，逐步迁移
```

---

## 七、实施阶段

### Phase 1：Agent 注册与发现（基础层）

**目标**：实现 AgentRegistry，替代硬编码 URL

- [ ] 创建 `orchestrator/agent_registry.py`
- [ ] 创建 `orchestrator/models.py`
- [ ] 增强 3 个 Agent 的 AgentCard（skills, tags）
- [ ] 启动时自动发现所有 Agent
- [ ] 定期健康检查
- [ ] 提供 `/api/agents` 管理 API

**验收**：启动服务后，编排引擎自动发现 3 个 Agent，`/api/agents` 返回完整信息

### Phase 2：智能任务分析（分析层）

**目标**：实现 TaskAnalyzer，替代正则匹配

- [ ] 创建 `orchestrator/task_analyzer.py`
- [ ] 创建 `orchestrator/prompts.py`
- [ ] 创建 `orchestrator/skill_matcher.py`
- [ ] 实现 LLM 驱动的任务分析
- [ ] 实现能力匹配算法

**验收**：输入任意自然语言，TaskAnalyzer 正确输出 TaskPlan

### Phase 3：工作流引擎（执行层）

**目标**：实现 WorkflowEngine 的四种执行模式

- [ ] 创建 `orchestrator/workflow_engine.py`
- [ ] 实现智能单 Agent 路由
- [ ] 实现多 Agent 任务分解（DAG 执行）
- [ ] 实现动态工作流
- [ ] 统一 SSE 流式输出格式

**验收**：通过 `/api/orchestrate` 统一入口，系统自动选择合适的执行模式

### Phase 4：Agent 间自主协商（通信层）

**目标**：Agent 之间可以直接 A2A 通信

- [ ] 创建 `orchestrator/negotiation_bus.py`
- [ ] 给 3 个 Agent 增加 A2A Client 能力
- [ ] 实现多轮自主讨论
- [ ] 实现结果自动汇总

**验收**：两个 Agent 可以不经过编排层，直接对话讨论

### Phase 5：Web UI 适配 & 清理

**目标**：前端适配 + 代码清理

- [ ] Web UI 适配 `/api/orchestrate` 统一入口
- [ ] 保留旧 API 向后兼容
- [ ] 清理旧的硬编码逻辑
- [ ] 更新文档

**验收**：Web UI 正常工作，所有功能通过编排引擎执行

---

## 八、关键技术决策

### 8.1 TaskAnalyzer 使用哪个 LLM？

**方案**：使用 Claude API 进行任务分析（推理能力最强）

**理由**：任务分析是编排引擎的核心，需要准确理解语义。Claude 的推理能力最适合这个场景。

**降级策略**：如果 Claude 不可用，降级到 GLM 或 DeepSeek。

### 8.2 Agent 间直接通信如何实现？

**方案**：在 Agent 的 agent_executor 中内置 A2A Client

每个 Agent 既能作为 A2A Server 接收请求，也能作为 A2A Client 发起请求。这完全符合 A2A 协议的 Client/Server 双角色设计（参考 A2A 规范中的 "A2A Client (Client Agent)" 概念）。

### 8.3 任务分解的粒度如何控制？

**方案**：由 TaskAnalyzer 的 LLM 输出决定，设置最大子任务数（默认 8）和最大深度（默认 3 层）

### 8.4 如何处理编排引擎本身的性能？

**方案**：
- TaskAnalyzer 结果缓存（相同/相似问题复用）
- AgentInfo 缓存（AgentCard 缓存 5 分钟）
- 异步并行执行子任务
- SSE 心跳保持连接

---

## 九、风险与应对

| 风险 | 影响 | 应对 |
|------|------|------|
| TaskAnalyzer 分析不准确 | 任务路由错误 | 设置置信度阈值，低于阈值时询问用户确认 |
| Agent 响应超时 | 工作流阻塞 | 超时自动降级到其他 Agent |
| 循环依赖 | 任务分解死锁 | DAG 检测循环，拒绝执行 |
| LLM 调用成本增加 | 编排引擎本身需要 LLM 调用 | 缓存分析结果，复用历史 Plan |
| 改动范围大 | 可能引入新 bug | 分 5 个阶段渐进式实施，每阶段独立测试 |

---

## 十、参考资料

- [A2A 协议规范](https://github.com/a2aproject/a2a) — Agent Card、Task 生命周期、SSE 流式
- [A2A Key Concepts](file:///D:/trae_Dproject3/a2a-project/A2A/docs/topics/key-concepts.md) — 核心概念
- [A2A Agent Discovery](file:///D:/trae_Dproject3/a2a-project/A2A/docs/topics/agent-discovery.md) — Agent 发现策略
- [A2A Life of a Task](file:///D:/trae_Dproject3/a2a-project/A2A/docs/topics/life-of-a-task.md) — Task 状态机
- [A2A Extensions](file:///D:/trae_Dproject3/a2a-project/A2A/docs/topics/extensions.md) — 扩展机制
- [a2a-samples Quickstart](https://github.com/a2aproject/a2a-samples/blob/main/notebooks/a2a_quickstart.ipynb) — 官方示例（编排模式参考）
- [AWS Orchestrator Agent](https://github.com/kumarivk/aws-orchestrator-agent) — LangGraph + A2A 编排参考
