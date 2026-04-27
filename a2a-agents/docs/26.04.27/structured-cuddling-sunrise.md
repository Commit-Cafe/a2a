# A2A Multi-Agent 系统现状评估与改进计划

## 📋 问题分析

用户提出了三个关键问题：

### 问题 1: Agent 之间是否使用 A2A 协议通信？

**现状评估**: ❌ **未使用 A2A 协议进行 Agent 间通信**

**证据**:
- `app.py:194-203` - Agent 间通信使用直接调用：
  ```python
  def _get_agent(name):
      return claude_agent if name == "claude" else glm_agent
  
  def _call_direct(name, msg, session_id="system"):
      agent = _get_agent(name)
      return _run_async(agent.invoke(msg, session_id=session_id))
  ```
- `app.py:346-389` - 委派任务流程中，Claude 和 GLM 通过 `_call_direct()` 直接调用，**绕过了 A2A 协议**
- `app.py:396-495` - 协作讨论中，两个 Agent 通过 `_call_streaming_sync()` 直接调用

**A2A 协议的实际使用位置**:
- ✅ `utils/agent_caller.py:141-189` - `AgentCaller` 类正确使用了 A2A 协议（`A2ACardResolver`, `create_client`, `SendMessageRequest`）
- ✅ `chat.py:28-84` - CLI 聊天工具使用 A2A 协议
- ✅ `agents/claude_agent/__main__.py` 和 `agents/glm_agent/__main__.py` - Agent 服务端正确实现了 A2A 协议

**问题根源**: 
Web UI (`app.py`) 为了性能和简化，直接实例化了 `ClaudeAgent` 和 `GLMAgent` 对象，绕过了 A2A 协议的标准化通信流程。

---

### 问题 2: Agent 能否操控电脑文件？能否为程序员工作？

**现状评估**: ❌ **不能操控文件，功能局限于文字工作**

**当前工具能力** (`agents/tools.py`):
1. ✅ `get_weather` - 查询天气
2. ✅ `get_github_trending` - GitHub 热门项目
3. ✅ `web_search` - 网页搜索
4. ✅ `web_fetch` - 抓取网页
5. ✅ `execute_code` - 执行 Python 代码（沙箱环境，**无文件操作权限**）
6. ✅ `todo_write` / `todo_read` - 任务规划（内存存储）

**缺失的编程能力**:
- ❌ 文件读写（`read_file`, `write_file`, `edit_file`）
- ❌ 目录操作（`list_directory`, `create_directory`）
- ❌ Shell 命令执行（`run_command`）
- ❌ Git 操作（`git_commit`, `git_push`, `git_branch`）
- ❌ 代码分析（`analyze_code`, `find_references`）
- ❌ 测试运行（`run_tests`）
- ❌ 依赖管理（`install_package`）

**安全限制**:
- `execute_code` 沙箱禁止 `import os`, `open()`, `subprocess` 等
- 无法访问文件系统
- 无法执行系统命令

**结论**: 当前系统**无法为程序员完成实际编程工作**，只能进行文字讨论和简单计算。

---

### 问题 3: 如何添加编程协作模块？

**需求场景**:
1. 共同理解用户需求
2. 讨论技术选型
3. 项目职责任务分工
4. 长时间、多轮次配合推进项目完成

**现状评估**: ⚠️ **部分支持，但缺少关键能力**

**已有能力**:
- ✅ 协作讨论功能（`/api/collab`）- 支持多轮讨论
- ✅ 任务委派功能（`/api/delegate`）- 支持任务分配
- ✅ 会话管理（`SessionManager`）- 支持长时间对话
- ✅ 流式输出 - 实时反馈

**缺失能力**:
- ❌ 文件操作工具（无法写代码）
- ❌ 项目结构管理（无法创建项目）
- ❌ 代码审查工具（无法检查代码质量）
- ❌ 持久化任务跟踪（TODO 只在内存中）
- ❌ 自动编排引擎（需要手动选择场景）

---

## 🎯 改进方案

### 方案 A: 修复 A2A 协议使用（优先级：P0）

**目标**: 让 Web UI 中的 Agent 间通信使用标准 A2A 协议

**实施步骤**:

1. **重构 `app.py` 中的 Agent 调用**
   - 将 `_call_direct()` 改为使用 `AgentCaller`
   - 将 `_call_streaming()` 改为使用 A2A 协议的流式调用
   - 移除直接实例化的 `claude_agent` 和 `glm_agent`

2. **修改点**:
   ```python
   # 当前实现（错误）
   claude_agent = ClaudeAgent(...)
   glm_agent = GLMAgent(...)
   
   def _call_direct(name, msg, session_id="system"):
       agent = _get_agent(name)
       return _run_async(agent.invoke(msg, session_id=session_id))
   
   # 改进实现（正确）
   from utils.agent_caller import AgentPool
   
   agent_pool = AgentPool()
   agent_pool.register("claude", "http://127.0.0.1:10000")
   agent_pool.register("glm", "http://127.0.0.1:10001")
   
   async def _call_direct(name, msg, session_id="system"):
       caller = agent_pool.get(name)
       result = await caller.call(msg, streaming=False)
       return result.content if result.success else f"[Error] {result.error}"
   ```

3. **影响范围**:
   - `app.py:198-203` - `_call_direct()`
   - `app.py:206-212` - `_call_streaming()`
   - `app.py:346-389` - `/api/delegate` 端点
   - `app.py:396-495` - `/api/collab` 端点

**优点**:
- ✅ 符合 A2A 协议标准
- ✅ 支持 Agent 动态发现
- ✅ 便于扩展新 Agent
- ✅ 统一错误处理和重试机制

**缺点**:
- ⚠️ 性能略有下降（增加 HTTP 调用开销）
- ⚠️ 需要确保 Agent 服务已启动

---

### 方案 B: 添加文件操作工具（优先级：P1）

**目标**: 让 Agent 能够操作文件系统，支持编程工作

**新增工具列表**:

1. **`read_file(path: str) -> str`**
   - 读取文件内容
   - 安全检查：路径遍历防护、文件大小限制

2. **`write_file(path: str, content: str) -> str`**
   - 写入文件内容
   - 安全检查：禁止写入系统目录、文件大小限制

3. **`list_directory(path: str) -> str`**
   - 列出目录内容
   - 安全检查：禁止访问系统目录

4. **`run_command(command: str, cwd: str = None) -> str`**
   - 执行 Shell 命令
   - 安全检查：命令白名单（git, npm, python, pip 等）、超时限制

5. **`analyze_code(path: str, language: str) -> str`**
   - 代码静态分析
   - 使用 AST 解析，提取函数、类、导入等信息

**安全策略**:
```python
# 工作目录白名单
ALLOWED_WORKSPACES = [
    "/workspace",
    "/projects",
    os.path.expanduser("~/projects")
]

# 命令白名单
ALLOWED_COMMANDS = {
    "git": ["status", "log", "diff", "add", "commit", "push", "pull", "branch"],
    "npm": ["install", "run", "test", "build"],
    "python": ["-m", "-c"],
    "pip": ["install", "list", "show"],
}

def validate_path(path: str) -> bool:
    """验证路径是否在允许的工作空间内"""
    abs_path = os.path.abspath(path)
    return any(abs_path.startswith(ws) for ws in ALLOWED_WORKSPACES)

def validate_command(command: str) -> bool:
    """验证命令是否在白名单内"""
    parts = command.split()
    if not parts:
        return False
    cmd = parts[0]
    if cmd not in ALLOWED_COMMANDS:
        return False
    # 检查子命令
    if len(parts) > 1:
        subcmd = parts[1]
        return subcmd in ALLOWED_COMMANDS[cmd]
    return True
```

**实施位置**: `agents/tools.py` 新增工具函数

---

### 方案 C: 实现编程协作场景（优先级：P1）

**目标**: 支持完整的软件开发协作流程

**新增场景**:

#### 场景 1: 需求分析与技术选型

**流程**:
1. 用户输入项目需求
2. Claude 分析需求，提出技术方案
3. GLM 补充中文技术生态建议
4. Claude 总结技术选型建议

**实现**:
```python
@app.route("/api/project/analyze", methods=["POST"])
async def project_analyze():
    """项目需求分析"""
    data = request.json
    requirements = data.get("requirements", "")
    
    # 1. Claude 分析需求
    claude_analysis = await _call_direct("claude", 
        f"作为架构师，分析以下项目需求，提出技术方案：\n{requirements}")
    
    # 2. GLM 补充建议
    glm_suggestion = await _call_direct("glm",
        f"基于以下技术方案，补充中文技术生态的建议：\n{claude_analysis}")
    
    # 3. Claude 总结
    summary = await _call_direct("claude",
        f"总结技术选型建议：\nClaude方案：{claude_analysis}\nGLM建议：{glm_suggestion}")
    
    return jsonify({
        "analysis": claude_analysis,
        "suggestion": glm_suggestion,
        "summary": summary
    })
```

#### 场景 2: 任务分解与分工

**流程**:
1. 输入技术方案
2. Claude 分解任务，定义接口
3. GLM 分配优先级，评估工作量
4. 生成任务清单（持久化到文件）

**实现**:
```python
@app.route("/api/project/breakdown", methods=["POST"])
async def project_breakdown():
    """任务分解"""
    data = request.json
    tech_plan = data.get("tech_plan", "")
    
    # 1. Claude 分解任务
    tasks = await _call_direct("claude",
        f"将以下技术方案分解为具体任务，定义模块接口：\n{tech_plan}")
    
    # 2. GLM 评估
    evaluation = await _call_direct("glm",
        f"为以下任务分配优先级和评估工作量：\n{tasks}")
    
    # 3. 保存任务清单
    project_id = str(uuid.uuid4())[:8]
    task_file = f"projects/{project_id}/tasks.json"
    await write_file(task_file, json.dumps({
        "tasks": tasks,
        "evaluation": evaluation,
        "created_at": datetime.now().isoformat()
    }))
    
    return jsonify({
        "project_id": project_id,
        "tasks": tasks,
        "evaluation": evaluation
    })
```

#### 场景 3: 代码实现与审查

**流程**:
1. 选择任务
2. Claude 实现代码
3. GLM 代码审查
4. Claude 修复问题
5. 保存代码文件

**实现**:
```python
@app.route("/api/project/implement", methods=["POST"])
async def project_implement():
    """代码实现"""
    data = request.json
    task_description = data.get("task", "")
    project_id = data.get("project_id", "")
    
    # 1. Claude 实现代码
    code = await _call_direct("claude",
        f"实现以下任务的代码：\n{task_description}\n要求：包含完整的函数、注释、类型注解")
    
    # 2. GLM 代码审查
    review = await _call_direct("glm",
        f"审查以下代码，指出问题和改进建议：\n{code}")
    
    # 3. Claude 修复（如果有问题）
    if "问题" in review or "错误" in review:
        fixed_code = await _call_direct("claude",
            f"根据审查意见修复代码：\n原代码：{code}\n审查意见：{review}")
        code = fixed_code
    
    # 4. 保存代码
    file_path = f"projects/{project_id}/src/{task_description[:20]}.py"
    await write_file(file_path, code)
    
    return jsonify({
        "code": code,
        "review": review,
        "file_path": file_path
    })
```

#### 场景 4: 长期项目跟踪

**功能**:
- 项目状态持久化（JSON 文件）
- 任务进度跟踪
- 多轮次协作历史记录
- 项目文件结构管理

**数据结构**:
```json
{
  "project_id": "abc123",
  "name": "AI 聊天机器人",
  "status": "in_progress",
  "created_at": "2026-04-27T10:00:00",
  "tasks": [
    {
      "id": "task_1",
      "title": "实现用户认证模块",
      "status": "completed",
      "assignee": "claude",
      "code_files": ["src/auth.py"],
      "completed_at": "2026-04-27T12:00:00"
    },
    {
      "id": "task_2",
      "title": "实现对话管理",
      "status": "in_progress",
      "assignee": "glm",
      "code_files": []
    }
  ],
  "collaboration_history": [
    {
      "round": 1,
      "topic": "技术选型讨论",
      "participants": ["claude", "glm"],
      "summary": "决定使用 FastAPI + SQLite"
    }
  ]
}
```

---

### 方案 D: 实现自动编排引擎（优先级：P2）

**目标**: 根据 `docs/A2A自动编排技术方案.md` 实现智能编排

**核心组件**:
1. `TaskAnalyzer` - 分析用户任务
2. `AgentDiscovery` - 发现可用 Agent
3. `SkillMatcher` - 匹配最佳 Agent
4. `WorkflowEngine` - 生成和执行工作流
5. `Orchestrator` - 编排引擎主控制器

**实施位置**: 新建 `orchestrator/` 目录

**参考**: `docs/A2A自动编排技术方案.md:82-277`

---

## 📊 实施优先级

| 方案 | 优先级 | 工作量 | 价值 | 风险 |
|------|--------|--------|------|------|
| **方案 A: 修复 A2A 协议** | P0 | 2-3 天 | 高 | 低 |
| **方案 B: 文件操作工具** | P1 | 3-5 天 | 高 | 中 |
| **方案 C: 编程协作场景** | P1 | 5-7 天 | 高 | 中 |
| **方案 D: 自动编排引擎** | P2 | 2-3 周 | 中 | 高 |

---

## 🚀 推荐实施路径

### 阶段 1: 修复协议使用（1 周）
1. 实施方案 A - 修复 A2A 协议使用
2. 测试 Agent 间通信
3. 更新文档

### 阶段 2: 添加编程能力（2 周）
1. 实施方案 B - 添加文件操作工具
2. 实施方案 C - 实现编程协作场景
3. 端到端测试：完成一个小项目

### 阶段 3: 智能编排（3-4 周）
1. 实施方案 D - 自动编排引擎
2. 集成到 Web UI
3. 性能优化

---

## ⚠️ 风险与挑战

### 安全风险
- **文件操作**: 需要严格的路径验证和权限控制
- **命令执行**: 需要命令白名单和沙箱隔离
- **代码注入**: 需要防止恶意代码执行

### 技术挑战
- **长时间任务**: 需要任务队列和后台执行
- **状态持久化**: 需要可靠的存储机制
- **错误恢复**: 需要完善的异常处理和重试机制

### 用户体验
- **响应时间**: 文件操作可能较慢，需要进度提示
- **错误提示**: 需要友好的错误信息
- **任务跟踪**: 需要清晰的项目状态展示

---

## 📝 关键文件

**需要修改的文件**:
- `app.py` - 修复 A2A 协议使用，添加新端点
- `agents/tools.py` - 添加文件操作工具
- `utils/agent_caller.py` - 已有 A2A 协议实现，可复用

**需要创建的文件**:
- `orchestrator/task_analyzer.py` - 任务分析器
- `orchestrator/agent_discovery.py` - Agent 发现
- `orchestrator/skill_matcher.py` - 能力匹配
- `orchestrator/workflow_engine.py` - 工作流引擎
- `orchestrator/orchestrator.py` - 主编排器

**参考文档**:
- `docs/A2A自动编排技术方案.md` - 自动编排设计
- `utils/agent_caller.py:141-189` - A2A 协议正确用法
- `chat.py:28-84` - A2A 协议示例

---

## ✅ 验收标准

### 方案 A 验收
- [ ] Web UI 中所有 Agent 调用使用 A2A 协议
- [ ] 委派任务功能正常工作
- [ ] 协作讨论功能正常工作
- [ ] 性能无明显下降

### 方案 B 验收
- [ ] Agent 能读取文件内容
- [ ] Agent 能写入文件
- [ ] Agent 能执行 git 命令
- [ ] 所有操作有安全限制

### 方案 C 验收
- [ ] 能完成需求分析与技术选型
- [ ] 能分解任务并分工
- [ ] 能实现代码并审查
- [ ] 能跟踪长期项目进度
- [ ] 端到端完成一个示例项目（如：TODO 应用）

### 方案 D 验收
- [ ] 用户输入任务，系统自动选择 Agent
- [ ] 支持多 Agent 协作工作流
- [ ] 能动态发现新 Agent
- [ ] 性能满足要求（<5 秒响应）
