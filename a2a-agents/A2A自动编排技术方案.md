# A2A 自动编排技术方案

> 版本：v1.0 | 日期：2026-04-23 | 作者：架构师团队

---

## 一、方案背景

### 1.1 当前架构的局限性

当前 A2A Multi-Agent 系统采用**手动编排**模式：

```
用户 → Host Client → 手动调用 Claude → 手动调用 GLM → 手动调用 Claude → 返回结果
```

**存在的问题：**

1. **缺乏灵活性**：每个协作场景都需要硬编码流程
2. **扩展性差**：新增 Agent 需要修改所有相关场景代码
3. **无法动态决策**：无法根据任务内容自动选择最优 Agent
4. **维护成本高**：协作逻辑分散在多个文件中
5. **用户体验受限**：用户无法自由提问，必须选择预设场景

### 1.2 自动编排的价值

**自动编排**能够实现：

- ✅ **智能路由**：根据任务内容自动选择合适的 Agent
- ✅ **动态协作**：Agent 之间自主发现和调用
- ✅ **灵活扩展**：新增 Agent 无需修改现有代码
- ✅ **自然交互**：用户直接提问，系统自动编排执行
- ✅ **降低维护成本**：统一的编排引擎管理所有协作逻辑

---

## 二、技术架构设计

### 2.1 整体架构

```
┌─────────────────────────────────────────────────────────────┐
│                        用户层                                │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐   │
│  │  Web UI      │  │  CLI         │  │  API Gateway     │   │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────────┘   │
│         └──────────────────┼──────────────────┘              │
├────────────────────────────┼─────────────────────────────────┤
│                   智能编排层                                  │
│         ┌──────────────────▼──────────────────┐              │
│         │   Orchestrator (编排引擎)            │              │
│         │  ┌────────────────────────────────┐ │              │
│         │  │ 1. 任务分析器 (Task Analyzer)   │ │              │
│         │  │ 2. Agent 发现器 (Discovery)     │ │              │
│         │  │ 3. 能力匹配器 (Skill Matcher)   │ │              │
│         │  │ 4. 工作流引擎 (Workflow Engine) │ │              │
│         │  │ 5. 上下文管理器 (Context Mgr)   │ │              │
│         │  └────────────────────────────────┘ │              │
│         └──────────────┬──────────────────────┘              │
│                        │ A2A Protocol                        │
├────────────────────────┼─────────────────────────────────────┤
│                   Agent 层                                    │
│         ┌──────────────┼──────────────────┐                  │
│         │              │                  │                  │
│  ┌──────▼──────┐ ┌─────▼──────┐ ┌────────▼────────┐         │
│  │ Claude Agent│ │ GLM Agent  │ │ Future Agents   │         │
│  │  :10000     │ │  :10001    │ │  :1000X         │         │
│  │ AgentCard   │ │ AgentCard  │ │ AgentCard       │         │
│  └─────────────┘ └────────────┘ └─────────────────┘         │
└─────────────────────────────────────────────────────────────┘
```

### 2.2 核心组件

#### 2.2.1 Orchestrator（编排引擎）

**职责：** 接收用户任务，自动分析、路由、编排 Agent 协作流程

**核心模块：**

```python
class Orchestrator:
    def __init__(self):
        self.task_analyzer = TaskAnalyzer()          # 任务分析
        self.agent_discovery = AgentDiscovery()      # Agent 发现
        self.skill_matcher = SkillMatcher()          # 能力匹配
        self.workflow_engine = WorkflowEngine()      # 工作流执行
        self.context_manager = ContextManager()      # 上下文管理
    
    async def execute(self, user_message: str) -> str:
        """自动编排执行用户任务"""
        # 1. 分析任务
        task_info = await self.task_analyzer.analyze(user_message)
        
        # 2. 匹配 Agent
        agents = await self.skill_matcher.match(task_info)
        
        # 3. 生成工作流
        workflow = await self.workflow_engine.plan(task_info, agents)
        
        # 4. 执行工作流
        result = await self.workflow_engine.execute(workflow)
        
        return result
```

#### 2.2.2 TaskAnalyzer（任务分析器）

**职责：** 理解用户意图，提取任务特征

```python
class TaskAnalyzer:
    async def analyze(self, user_message: str) -> TaskInfo:
        """分析任务，提取关键信息"""
        prompt = f"""
        分析以下用户任务：
        {user_message}
        
        请提取：
        1. 任务类型（问答/分析/生成/翻译/计算等）
        2. 语言偏好（中文/英文）
        3. 领域标签（技术/商业/科学/文化等）
        4. 复杂度（简单/中等/复杂）
        5. 是否需要多 Agent 协作
        
        返回 JSON 格式。
        """
        
        # 调用 Claude 进行分析
        analysis = await self.call_claude(prompt)
        
        return TaskInfo(
            type=analysis["type"],
            language=analysis["language"],
            tags=analysis["tags"],
            complexity=analysis["complexity"],
            need_collaboration=analysis["need_collaboration"]
        )
```

#### 2.2.3 AgentDiscovery（Agent 发现器）

**职责：** 发现和管理所有可用的 Agent

```python
class AgentDiscovery:
    def __init__(self):
        self.agents = {}  # {agent_name: AgentInfo}
        self.registry_urls = [
            "http://127.0.0.1:10000",  # Claude
            "http://127.0.0.1:10001",  # GLM
        ]
    
    async def discover_all(self):
        """发现所有 Agent 并缓存其 AgentCard"""
        for url in self.registry_urls:
            try:
                card = await self.fetch_agent_card(url)
                self.agents[card["name"]] = AgentInfo(
                    name=card["name"],
                    url=url,
                    description=card["description"],
                    skills=card["skills"],
                    capabilities=card["capabilities"]
                )
            except Exception as e:
                print(f"Failed to discover agent at {url}: {e}")
    
    async def fetch_agent_card(self, base_url: str) -> dict:
        """获取 Agent 的 AgentCard"""
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{base_url}/.well-known/agent-card.json")
            return resp.json()
    
    def get_all_agents(self) -> list[AgentInfo]:
        """获取所有可用的 Agent"""
        return list(self.agents.values())
```

#### 2.2.4 SkillMatcher（能力匹配器）

**职责：** 根据任务需求匹配最合适的 Agent

```python
class SkillMatcher:
    def __init__(self, agent_discovery: AgentDiscovery):
        self.discovery = agent_discovery
    
    async def match(self, task_info: TaskInfo) -> list[AgentInfo]:
        """匹配合适的 Agent"""
        all_agents = self.discovery.get_all_agents()
        
        # 策略 1: 基于标签匹配
        matched = []
        for agent in all_agents:
            score = self.calculate_match_score(task_info, agent)
            if score > 0.5:  # 阈值
                matched.append((agent, score))
        
        # 按匹配度排序
        matched.sort(key=lambda x: x[1], reverse=True)
        
        return [agent for agent, score in matched]
    
    def calculate_match_score(self, task_info: TaskInfo, agent: AgentInfo) -> float:
        """计算匹配分数"""
        score = 0.0
        
        # 检查技能标签匹配
        for skill in agent.skills:
            common_tags = set(task_info.tags) & set(skill["tags"])
            score += len(common_tags) * 0.2
        
        # 语言偏好匹配
        if task_info.language == "chinese" and "chinese" in agent.description.lower():
            score += 0.3
        
        # 复杂度匹配
        if task_info.complexity == "complex" and "reasoning" in str(agent.skills):
            score += 0.2
        
        return min(score, 1.0)
```

#### 2.2.5 WorkflowEngine（工作流引擎）

**职责：** 生成和执行 Agent 协作工作流

```python
class WorkflowEngine:
    async def plan(self, task_info: TaskInfo, agents: list[AgentInfo]) -> Workflow:
        """规划工作流"""
        if not task_info.need_collaboration:
            # 单 Agent 执行
            return Workflow(steps=[
                WorkflowStep(agent=agents[0], action="execute", input_key="user_message")
            ])
        else:
            # 多 Agent 协作
            return Workflow(steps=[
                WorkflowStep(agent=agents[0], action="analyze", input_key="user_message"),
                WorkflowStep(agent=agents[1], action="execute", input_key="step_0_output"),
                WorkflowStep(agent=agents[0], action="summarize", input_key="step_1_output")
            ])
    
    async def execute(self, workflow: Workflow) -> str:
        """执行工作流"""
        context = {}
        
        for i, step in enumerate(workflow.steps):
            # 构建输入
            input_message = self.build_input(step, context)
            
            # 调用 Agent
            result = await self.call_agent(step.agent, input_message)
            
            # 保存输出
            context[f"step_{i}_output"] = result
        
        return context[f"step_{len(workflow.steps)-1}_output"]
    
    async def call_agent(self, agent: AgentInfo, message: str) -> str:
        """通过 A2A 协议调用 Agent"""
        async with httpx.AsyncClient(timeout=300.0) as client:
            resolver = A2ACardResolver(httpx_client=client, base_url=agent.url)
            card = await resolver.get_agent_card()
            a2a_client = await create_client(agent=card, client_config=ClientConfig(streaming=False, httpx_client=client))
            
            result = ""
            async for chunk in a2a_client.send_message(
                SendMessageRequest(message=new_text_message(message, role=Role.ROLE_USER))
            ):
                result = self.extract_text(chunk)
            
            await a2a_client.close()
            return result
```

#### 2.2.6 ContextManager（上下文管理器）

**职责：** 管理多轮对话的上下文

```python
class ContextManager:
    def __init__(self):
        self.sessions = {}  # {session_id: SessionContext}
    
    def create_session(self, user_id: str) -> str:
        """创建会话"""
        session_id = str(uuid.uuid4())
        self.sessions[session_id] = SessionContext(
            user_id=user_id,
            history=[],
            metadata={}
        )
        return session_id
    
    def add_message(self, session_id: str, role: str, content: str):
        """添加消息到历史"""
        session = self.sessions.get(session_id)
        if session:
            session.history.append({"role": role, "content": content})
    
    def get_context(self, session_id: str, max_turns: int = 5) -> str:
        """获取上下文摘要"""
        session = self.sessions.get(session_id)
        if not session:
            return ""
        
        recent_history = session.history[-max_turns:]
        return "\n".join([f"{msg['role']}: {msg['content']}" for msg in recent_history])
```

---

## 三、实现路线图

### 3.1 阶段一：基础自动编排（2-3 周）

**目标：** 实现单任务的自动 Agent 选择和调用

**任务清单：**

1. ✅ 实现 `AgentDiscovery` 模块
   - 自动拉取所有 Agent 的 AgentCard
   - 缓存 Agent 信息

2. ✅ 实现 `TaskAnalyzer` 模块
   - 使用 Claude 分析用户任务
   - 提取任务特征（类型、语言、标签）

3. ✅ 实现 `SkillMatcher` 模块
   - 基于标签的简单匹配算法
   - 返回最匹配的 Agent

4. ✅ 实现 `Orchestrator` 核心逻辑
   - 串联各模块
   - 实现单 Agent 自动调用

5. ✅ 集成到 Web UI
   - 添加"智能模式"选项卡
   - 用户输入任务，系统自动编排

**验收标准：**
- 用户输入"分析中国AI政策"，系统自动选择 GLM Agent
- 用户输入"Analyze global AI trends"，系统自动选择 Claude Agent

---

### 3.2 阶段二：多 Agent 协作编排（3-4 周）

**目标：** 实现多 Agent 自动协作工作流

**任务清单：**

1. ✅ 实现 `WorkflowEngine` 模块
   - 工作流规划算法
   - 工作流执行引擎

2. ✅ 实现协作模式识别
   - 任务委派模式
   - 多轮对话模式
   - 信息检索+总结模式

3. ✅ 实现 `ContextManager` 模块
   - 多轮对话上下文管理
   - Agent 间信息传递

4. ✅ 优化工作流生成
   - 使用 Claude 生成动态工作流
   - 支持条件分支和循环

5. ✅ 前端可视化
   - 显示工作流执行过程
   - 实时展示 Agent 间通信

**验收标准：**
- 用户输入复杂任务，系统自动生成 3 步工作流并执行
- 前端实时显示每个 Agent 的执行状态

---

### 3.3 阶段三：智能优化与扩展（4-5 周）

**目标：** 优化编排算法，支持更多 Agent

**任务清单：**

1. ✅ 优化匹配算法
   - 引入机器学习模型
   - 基于历史数据优化匹配

2. ✅ 实现 Agent 注册中心
   - 支持动态注册/注销 Agent
   - 健康检查和故障转移

3. ✅ 实现工作流模板
   - 预定义常用协作模式
   - 支持用户自定义模板

4. ✅ 性能优化
   - Agent 调用并行化
   - 结果缓存机制

5. ✅ 监控和日志
   - 工作流执行追踪
   - 性能指标收集

**验收标准：**
- 支持 5+ Agent 的动态协作
- 工作流执行时间减少 30%
- 完整的监控面板

---

## 四、技术选型

### 4.1 核心技术栈

| 组件 | 技术选型 | 说明 |
|------|---------|------|
| **编排引擎** | Python 3.12 + asyncio | 异步高性能 |
| **决策引擎** | Claude Opus 4.6 | 任务分析和工作流规划 |
| **通信协议** | A2A SDK 1.0 | 标准化 Agent 通信 |
| **Web 框架** | Starlette + Uvicorn | 轻量级 ASGI 服务器 |
| **前端框架** | Gradio 6.13 | 快速原型开发 |
| **数据存储** | Redis（可选） | 上下文缓存和会话管理 |
| **监控日志** | Prometheus + Grafana | 性能监控 |

### 4.2 目录结构

```
D:\trae_Dproject3\a2a-agents\
├── orchestrator/                    # 编排引擎（新增）
│   ├── __init__.py
│   ├── orchestrator.py              # 主编排器
│   ├── task_analyzer.py             # 任务分析器
│   ├── agent_discovery.py           # Agent 发现器
│   ├── skill_matcher.py             # 能力匹配器
│   ├── workflow_engine.py           # 工作流引擎
│   ├── context_manager.py           # 上下文管理器
│   └── models.py                    # 数据模型
├── agents/                          # Agent 实现（现有）
│   ├── claude_agent/
│   ├── glm_agent/
│   └── proto_compat.py
├── hosts/                           # 手动编排（保留）
│   └── host_client.py
├── web_ui.py                        # Web 界面（升级）
├── web_ui_auto.py                   # 自动编排 Web 界面（新增）
├── run.py                           # 启动脚本（升级）
└── .env
```

---

## 五、关键技术挑战

### 5.1 任务理解的准确性

**挑战：** 如何准确理解用户意图，避免误判？

**解决方案：**
1. 使用 Claude Opus 4.6 作为决策引擎（推理能力强）
2. 引入多轮确认机制（不确定时询问用户）
3. 基于历史数据训练分类模型

### 5.2 工作流的动态生成

**挑战：** 如何生成高质量的协作工作流？

**解决方案：**
1. 预定义常用协作模式模板
2. 使用 LLM 生成动态工作流
3. 引入工作流验证机制（检查循环依赖、死锁）

### 5.3 Agent 故障处理

**挑战：** Agent 不可用或响应超时怎么办？

**解决方案：**
1. 实现健康检查机制
2. 故障转移（切换到备用 Agent）
3. 降级策略（单 Agent 完成任务）

### 5.4 上下文传递的效率

**挑战：** 多 Agent 协作时如何高效传递上下文？

**解决方案：**
1. 上下文压缩（只传递关键信息）
2. 引用机制（传递 artifact ID 而非完整内容）
3. 分布式缓存（Redis）

---

## 六、性能指标

### 6.1 目标指标

| 指标 | 目标值 | 说明 |
|------|--------|------|
| **任务分析延迟** | < 2s | 从用户输入到生成工作流 |
| **Agent 匹配准确率** | > 90% | 选择正确的 Agent |
| **工作流执行时间** | < 60s | 3 步工作流的总耗时 |
| **系统可用性** | > 99% | 月度可用性 |
| **并发支持** | 100+ | 同时处理的任务数 |

### 6.2 监控指标

- Agent 调用次数和成功率
- 工作流执行时间分布
- 任务类型分布
- Agent 负载均衡情况
- 错误率和异常类型

---

## 七、风险评估

### 7.1 技术风险

| 风险 | 概率 | 影响 | 缓解措施 |
|------|------|------|---------|
| LLM 决策不稳定 | 中 | 高 | 引入规则引擎兜底 |
| Agent 响应超时 | 高 | 中 | 实现超时重试和降级 |
| 工作流死锁 | 低 | 高 | 工作流验证和超时机制 |
| 上下文丢失 | 中 | 中 | 持久化存储和恢复机制 |

### 7.2 业务风险

| 风险 | 概率 | 影响 | 缓解措施 |
|------|------|------|---------|
| 用户不信任自动编排 | 中 | 中 | 提供手动模式切换 |
| 成本增加（API 调用） | 高 | 中 | 优化调用次数，引入缓存 |
| 复杂任务失败率高 | 中 | 高 | 逐步扩展支持的任务类型 |

---

## 八、后续演进方向

### 8.1 短期（3-6 个月）

1. **支持更多 Agent**
   - 集成搜索 Agent（联网能力）
   - 集成代码执行 Agent
   - 集成数据分析 Agent

2. **优化用户体验**
   - 流式输出工作流执行过程
   - 支持用户中断和修改工作流
   - 提供工作流可视化编辑器

3. **增强智能化**
   - 基于用户反馈优化匹配算法
   - 自动学习常用协作模式
   - 预测用户需求

### 8.2 中期（6-12 个月）

1. **企业级功能**
   - 多租户支持
   - 权限和安全控制
   - 审计日志

2. **生态建设**
   - Agent 市场（第三方 Agent 接入）
   - 工作流模板市场
   - 开发者工具和 SDK

3. **性能优化**
   - 分布式编排引擎
   - Agent 调用并行化
   - 智能缓存和预加载

### 8.3 长期（12+ 个月）

1. **自主学习**
   - 基于强化学习优化编排策略
   - 自动发现新的协作模式
   - 自适应工作流调整

2. **跨平台协作**
   - 支持跨云 Agent 协作
   - 与其他协议（MCP）互操作
   - 联邦学习和隐私保护

3. **行业解决方案**
   - 垂直领域的专用编排引擎
   - 行业知识图谱集成
   - 合规和监管支持

---

## 九、总结

### 9.1 核心价值

自动编排系统将为 A2A Multi-Agent 平台带来：

1. **10x 灵活性提升**：从 3 个固定场景到无限可能
2. **5x 开发效率提升**：新增 Agent 无需修改编排逻辑
3. **3x 用户体验提升**：自然交互，无需选择场景
4. **可持续演进**：为未来 100+ Agent 生态奠定基础

### 9.2 成功标准

- ✅ 90% 的任务能自动选择正确的 Agent
- ✅ 80% 的复杂任务能自动生成有效工作流
- ✅ 用户满意度从 70% 提升到 90%
- ✅ 系统可扩展到 10+ Agent 无性能下降

### 9.3 下一步行动

1. **立即启动**：阶段一开发（基础自动编排）
2. **并行进行**：完善手动编排和前端美术优化
3. **持续迭代**：每 2 周发布一个可用版本
4. **收集反馈**：与用户保持紧密沟通

---

## 附录

### A. 参考资料

- [A2A Protocol Specification v1.0.0](https://a2a-protocol.org/latest/specification)
- [A2A Python SDK Documentation](https://github.com/a2aproject/a2a-python)
- [Multi-Agent Systems: A Survey](https://arxiv.org/abs/2401.00001)
- [LangGraph: Multi-Agent Workflows](https://github.com/langchain-ai/langgraph)

### B. 术语表

| 术语 | 定义 |
|------|------|
| **编排 (Orchestration)** | 协调多个 Agent 按特定流程协作完成任务 |
| **工作流 (Workflow)** | 一系列有序的 Agent 调用步骤 |
| **AgentCard** | Agent 的自描述元数据文档 |
| **Skill** | Agent 声明的能力或功能 |
| **上下文 (Context)** | 多轮对话或协作中的历史信息 |

### C. 联系方式

- **技术负责人**：架构师团队
- **项目仓库**：D:\trae_Dproject3\a2a-agents
- **文档更新**：每月更新一次

---

**文档状态：** ✅ 已完成 | **下次审查：** 2026-05-23
