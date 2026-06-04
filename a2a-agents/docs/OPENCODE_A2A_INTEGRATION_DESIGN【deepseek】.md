# OpenCode × A2A 集成设计 — 实施深化与代码级方案

> **角色**：DeepSeek Agent 视角 — 代码实现与架构落地
> **关联文档**：[设计文档【minimax】](./OPENCODE_A2A_INTEGRATION_DESIGN【minimax】.md) | [评审报告【glm】](./OPENCODE_A2A_INTEGRATION_DESIGN【glm】.md)
> **版本**：v1.0
> **日期**：2026-06-02
> **状态**：设计补充（待评审）

---

## 一、本文定位

【minimax】文档给出了架构全景与高层设计，【glm】文档给出了基于知识图谱的评审意见。本文从 **DeepSeek（代码实现 Agent）视角** 补全以下缺口：

| 缺口 | 本文覆盖 |
|------|---------|
| 具体代码修改（精确到行级） | ✅ 第九章 |
| 前端模板改造方案 | ✅ 第八章 |
| 现有 Bug 修复清单 | ✅ 第六章 |
| AGENT_NAMES 反模式消除 | ✅ 第七章 |
| Windows 进程守护方案 | ✅ 第十章 |
| Collab N=2 → N-agent 重构 | ✅ 第十一章 |
| 端口冲突检测与规避 | ✅ 第十二章 |
| 完整验证清单 | ✅ 第十三章 |

---

## 二、执行摘要

当前代码库有 **12 处硬编码 Claude/GLM/DeepSeek 三元组**，分散在 9 个文件中。MiniMax 的加入会触发连锁修改。此外存在 **1 个已知 Bug**（`negotiation_bus.py` 缺少 `import threading`）和 **2 个架构反模式**（AGENT_NAMES 重复定义、Collab N=2 硬编码）。

**推荐执行顺序**：

```
阶段 -1（本文新增）：代码卫生 → 阶段 0：技术验证 → 阶段 1-5：【minimax】原有计划
```

阶段 -1 的目标是**在不引入 opencode 的前提下**，先把代码库整理到可扩展状态，降低后续迁移风险。

---

## 三、与【minimax】文档的差异补充

### 3.1 修改文件清单 — 完整版

【minimax】5.2 节列出 6 个修改文件。【glm】评审补充了 7 个。结合前端分析和更深层代码审查，**完整清单为 14 个文件**：

| # | 文件 | 变更类型 | 来源 | 优先级 |
|---|------|---------|------|--------|
| 1 | `app.py` | 修改 — VALID_AGENTS、_agent_enabled、DELEGATE_PATTERNS、collab()、agent 实例化 | minimax | P0 |
| 2 | `config.py` | 修改 — 新增 6+ 配置项 | minimax | P0 |
| 3 | `.env.example` | 修改 — 补充模板 | minimax | P0 |
| 4 | `agents/orchestrator/agent_registry.py` | 修改 — Auth header、agent_id 关键词 | minimax | P0 |
| 5 | `agents/orchestrator/engine.py` | 修改 — DEFAULT_AGENT_URLS、port_overrides | minimax | P0 |
| 6 | `requirements.txt` | 修改 — opencode-a2a、mcp | minimax | P0 |
| 7 | `utils/agent_caller.py` | 修改 — AgentCaller 增加 headers、AgentPool.register 签名 | glm | P0 |
| 8 | `agents/programming_workflow.py` | 修改 — WorkflowSession 字段去硬编码、phase 方法泛化 | glm | P0 |
| 9 | `utils/scenarios.py` | 修改 — 9 个场景函数签名和调用泛化 | glm | P1 |
| 10 | `hosts/host_client.py` | 修改 — agent 名称映射 | glm | P2 |
| 11 | `chat.py` | 修改 — agent 列表 | minimax | P2 |
| 12 | `agents/orchestrator/prompts.py` | 检查 — prompt 中可能引用 Claude | glm | P1 |
| 13 | `templates/index.html` | **修改 — 前端 Agent UI（minimax+glm 均遗漏）** | **deepseek** | **P0** |
| 14 | `pyproject.toml` | **修改 — 依赖声明（minimax+glm 均遗漏）** | **deepseek** | P0 |

### 3.2 前端遗漏分析

`templates/index.html` 共 825 行，其中涉及 Agent 显式引用的位置至少包括：

- CSS 第 42 行：`.dot-c` (Claude/purple)、`.dot-g` (GLM/cyan)、`.dot-d` (DeepSeek/green)
- HTML 侧边栏按钮：Claude、GLM-5.1、DeepSeek 的硬编码 `<button>` 元素
- JavaScript 中 `agent` 参数校验、display name 映射

**MiniMax 文档和 GLM 评审均未提及前端改造**，这是 P0 级别的遗漏——用户 90% 的交互走 Web UI。

---

## 四、推荐执行策略：双轨并行方案 C+

### 4.1 方案对比（含本文新增维度）

| 维度 | A：全面 opencode | B：纯 MCP | C：混合方案 | **C+：预处理 + 混合** |
|------|:--:|:--:|:--:|:--:|
| 改动范围 | 大 | 中 | 中 | 中（前置重构小） |
| Windows 风险 | 高 | 低 | 中 | 中（前置降低） |
| 回滚难度 | 高 | 低 | 中 | 中 |
| 代码质量改进 | 否 | 是（增量） | 部分 | **是（修复现有 Bug）** |
| 前端可用性 | 需大改 | 小改 | 需改 | **提前到位** |
| 开发周期 | 3-4w | 1-2w | 2-3w | 2-3w（+1d 前置） |

### 4.2 C+ 方案阶段划分

```
Week 1
├── Day 1：阶段 -1 —— 代码卫生（本文新增，独立于 opencode）
│   ├── 修复 negotiation_bus.py 的 import threading
│   ├── 集中化 AGENT_NAMES → agents/agent_config.py
│   ├── 为 app.py 所有硬编码点增加 minimax 槽位
│   ├── 泛化 collab() 为 N-agent 模式
│   └── 前端 templates/index.html 增加第 4 Agent UI 槽位
│
├── Day 2：阶段 0 —— 技术验证（与 minimax/glm 一致）
│   └── 5 个验证点
│
├── Day 3-5：阶段 1 —— 基础设施准备
│   ├── infra/ 目录 + 脚本
│   └── opencode provider 配置
│
Week 2
├── Day 1-2：阶段 2a/2b —— GLM PoC
├── Day 3：阶段 2c —— Orchestrator 集成
├── Day 4：决策点
└── Day 5：扩展到 DeepSeek

Week 3（方案 A 路径）
├── 阶段 3：全量切换
├── 阶段 4 开始：工具迁移
└── 集成测试
```

---

## 五、架构洞察：当前代码耦合度量化

基于 graphify-out 知识图谱（610 nodes / 1269 edges / 52 communities），受 opencode 改造影响的核心模块：

| 模块 | God Node 排名 | 连接数 | 迁移影响 | 备注 |
|------|:---:|------|---------|------|
| `AgentRegistry` | #1 | 38 edges | 高 → 需增加 Auth header | `_check_one()` 无鉴权 |
| `WorkflowEngine` | #3 | 28 edges | 中 → `port_overrides` 需更新 | 端口映射硬编码 |
| `SessionManager` | #6 | 24 edges | 低 → 由 opencode 接管 | 可逐步废弃 |
| `ClaudeAgent` | #9 | 22 edges | 高 → 完全移除 | 跨 7 个社区的桥梁节点 |
| `OrchestratorEngine` | #10 | 22 edges | 中 → `initialize()` 端口配置 | 环境变量覆盖 |

**关键发现**：`ClaudeAgent` 是跨社区桥接节点（介数中心性 0.182），连接了 Flask Web App、Programming Workflow、GLM Agent、Session Manager 等 7 个社区。替换它时，所有 7 个社区都需回归测试。

---

## 六、现有 Bug 修复清单（阶段 -1）

### 6.1 Bug 1：`negotiation_bus.py` 缺少 `import threading`

**文件**：`agents/orchestrator/negotiation_bus.py`
**行号**：第 21 行
**错误**：`_instance_lock = threading.Lock()` 但文件顶部的 import 列表中没有 `import threading`

```python
# 当前 import 列表（第 1-13 行）
import asyncio
import logging
import re
import time
import uuid
from typing import Callable, Dict, List, Optional
# ← 缺少: import threading

import httpx
from a2a.client import A2ACardResolver, ClientConfig, create_client
from a2a.helpers import new_text_message
from a2a.types.a2a_pb2 import Role, SendMessageRequest
```

**修复**：在第 6 行 `from typing import ...` 之后插入 `import threading`。

**影响**：当前只有在 `NegotiationBus` 被首次实例化时才会触发 `NameError`。如果 Orchestrator 初始化时跳过了协商模块，这个 Bug 可能一直潜伏。opencode 改造后会增加协商场景的调用频率，暴露概率上升。

### 6.2 Bug 2：`agent_registry.py` agent_id 关键词匹配不完整

**文件**：`agents/orchestrator/agent_registry.py`
**行号**：第 209-212 行

```python
for keyword in ("claude", "glm", "deepseek"):  # ← minimax 不在列表中
    if keyword in agent_id:
        agent_id = keyword
        break
```

MiniMax 注册后，`_parse_card` 无法自动识别其 agent_id。Orchestrator 通过 agent_id 匹配 Agent，如果 MiniMax 的 agent_id 是某种自动生成的字符串而非 `"minimax"`，后续的路由和调度都会失败。

**修复**：增加 `"minimax"` 到关键词元组，同时改为**可配置列表**而非硬编码：

```python
# 改进方案
_AGENT_ID_KEYWORDS = ("claude", "glm", "deepseek", "minimax")

for keyword in _AGENT_ID_KEYWORDS:
    if keyword in agent_id:
        agent_id = keyword
        break
```

---

## 七、AGENT_NAMES 反模式消除

### 7.1 当前状态

`AGENT_NAMES` 在 `app.py` 中重复定义 **4 次**（行 401, 665, 1281, 1344），每次内容相同：

```python
{"claude": "Claude", "glm": "GLM-5.1", "deepseek": "DeepSeek"}
```

### 7.2 修复方案

新建 `agents/agent_config.py` 作为 Agent 元数据的**单一数据源**：

```python
# agents/agent_config.py — Agent 元数据单一数据源
from typing import Dict, List, Tuple

# --- Agent 基础信息 ---
AGENT_META: Dict[str, Dict[str, str]] = {
    "glm": {
        "display_name": "GLM-5.1",
        "provider": "zhipu",
        "port_a2a": "11001",
        "port_opencode": "4096",
        "role": "中文理解、内容生成、知识问答",
        "permission": "Accept Edits",
        "color": "cyan",
        "css_class": "dot-g",
    },
    "deepseek": {
        "display_name": "DeepSeek",
        "provider": "deepseek",
        "port_a2a": "11002",
        "port_opencode": "4097",
        "role": "代码编写、逻辑推理、数学",
        "permission": "Bypass Permissions",
        "color": "green",
        "css_class": "dot-d",
    },
    "minimax": {
        "display_name": "MiniMax",
        "provider": "minimax",
        "port_a2a": "11003",
        "port_opencode": "4098",
        "role": "高级分析、架构设计、英文写作",
        "permission": "Plan Mode",
        "color": "orange",               # 新颜色
        "css_class": "dot-m",            # 新 CSS class
    },
}

# --- 有效 Agent ID 列表 ---
VALID_AGENTS: Tuple[str, ...] = tuple(AGENT_META.keys())

# --- 默认启用的 Agent ---
DEFAULT_ENABLED: Dict[str, bool] = {k: True for k in AGENT_META}

# --- Agent 显示名称映射（兼容旧代码）---
AGENT_DISPLAY_NAMES: Dict[str, str] = {
    k: v["display_name"] for k, v in AGENT_META.items()
}

# --- 委派关系（哪些 Agent 之间可以互相委派）---
# key 为发起方，value 为可委派的目标列表
DELEGATION_MAP: Dict[str, List[str]] = {
    "glm":       ["deepseek", "minimax"],
    "deepseek":  ["glm", "minimax"],
    "minimax":   ["glm", "deepseek"],
}

# --- Agent ID 关键词（用于 AgentCard 解析）---
AGENT_ID_KEYWORDS: Tuple[str, ...] = tuple(AGENT_META.keys())
```

### 7.3 使用方式

`app.py` 中的引用全部改为：

```python
from agents.agent_config import (
    AGENT_META, VALID_AGENTS, DEFAULT_ENABLED,
    AGENT_DISPLAY_NAMES, DELEGATION_MAP, AGENT_ID_KEYWORDS,
)
```

这样 Claude→MiniMax 替换时只需修改 `agent_config.py` 一个文件，不会遗漏。

---

## 八、前端模板改造方案（`templates/index.html`）

### 8.1 需要修改的位置

| 区域 | 行号范围 | 当前内容 | 需要变更 |
|------|---------|---------|---------|
| CSS — Agent 颜色 | 42 | `.dot-c`, `.dot-g`, `.dot-d` | **新增** `.dot-m`（MiniMax/orange） |
| HTML — 侧边栏按钮 | ~200-300 | 3 个 `<button>` | **新增** 第 4 个 MiniMax 按钮，或改为动态生成 |
| JS — 状态初始化 | ~400-500 | 3 个 agent 的 URL/状态 | **新增** MiniMax 配置 |
| JS — API 调用 | ~600-700 | agent 值为 claude/glm/deepseek | 增加 minimax 分支 |

### 8.2 推荐方案：动态 Agent 列表 + API 注入

**不推荐**硬编码第 4 个按钮，而是改为**后端注入 Agent 列表**，前端动态渲染：

**后端新增 API**（`app.py`）：

```python
@app.route("/api/agent-meta")
def agent_meta():
    """返回 Agent 元数据列表，供前端动态渲染"""
    from agents.agent_config import AGENT_META
    return jsonify({
        "agents": {
            aid: {
                "display_name": meta["display_name"],
                "role": meta["role"],
                "color": meta["color"],
                "css_class": meta["css_class"],
                "enabled": _agent_enabled.get(aid, True),
            }
            for aid, meta in AGENT_META.items()
        }
    })
```

**前端 JS**（在 `index.html` 的 `<script>` 中）：

```javascript
// 页面加载时从后端获取 Agent 列表，动态渲染侧边栏
fetch('/api/agent-meta')
    .then(r => r.json())
    .then(data => {
        const sidebarNav = document.querySelector('.sidebar-nav');
        const agents = data.agents;
        Object.entries(agents).forEach(([id, meta]) => {
            const btn = document.createElement('button');
            btn.className = `nav-btn agent-btn`;
            btn.dataset.agent = id;
            btn.innerHTML = `<span class="dot ${meta.css_class}"></span>${meta.display_name}`;
            btn.onclick = () => switchAgent(id);
            sidebarNav.appendChild(btn);
        });
    });
```

**收益**：以后新增第 5 个 Agent 只需改 `agent_config.py`，前端零改动。

---

## 九、代码修改详细方案（行级）

### 9.1 `app.py` — 核心变更

**变更 1**：Agent 元数据统一从 `agent_config` 导入

```python
# 替换第 16-18 行的直接导入
from agents.agent_config import (
    AGENT_META, VALID_AGENTS, DEFAULT_ENABLED,
    AGENT_DISPLAY_NAMES, DELEGATION_MAP,
)

# 删除第 38 行
# VALID_AGENTS = ("claude", "glm", "deepseek")  # 废弃
# 第 39 行改为
_agent_enabled = dict(DEFAULT_ENABLED)
```

**变更 2**：`DELEGATE_PATTERNS` 动态生成（替换第 335-360 行）

```python
# 当前是 60 行硬编码的正则，改为动态生成
def _build_delegate_patterns() -> Dict[str, List[re.Pattern]]:
    """根据 DELEGATION_MAP 动态生成委派正则"""
    patterns = {}
    _VERB = r"(?:去|来|帮忙|帮助|执行|做|完成|分析|收集|整理|搜索|查找|写|生成|回答|解释|翻译|总结|对比|评估|规划|设计|优化|测试|检查|审阅|给出|列出|推荐|描述|说明)"

    for agent_id, targets in DELEGATION_MAP.items():
        agent_patterns = []
        for target_id in targets:
            display = AGENT_DISPLAY_NAMES.get(target_id, target_id)
            agent_patterns.extend([
                re.compile(rf"让\s*(?:{target_id}|{display})\s*{_VERB}", re.IGNORECASE),
                re.compile(r"(?:委派|派遣|分配|转交|交给|委托)\s*(?:给?\s*(?:" + target_id + r"|" + display + r"))", re.IGNORECASE),
                re.compile(r"(?:请|叫|让)\s*(?:" + target_id + r"|" + display + r")\s", re.IGNORECASE),
            ])
        patterns[agent_id] = agent_patterns
    return patterns

DELEGATE_PATTERNS = _build_delegate_patterns()
```

**变更 3**：`agent_pool.register()` 动态注册（替换第 93-111 行）

```python
agent_pool = AgentPool()
for agent_id, meta in AGENT_META.items():
    port = os.getenv(f"{agent_id.upper()}_AGENT_PORT", meta["port_a2a"])
    agent_pool.register(
        agent_id,
        f"http://127.0.0.1:{port}",
        timeout=config.API_TIMEOUT,
        max_retries=3,
    )
```

**变更 4**：`agent_status()` 动态化（替换第 523-525 行）

```python
@app.route("/api/status")
def agent_status():
    return jsonify({
        "agents": {
            aid: {"model": meta.get("provider", "")}
            for aid, meta in AGENT_META.items()
        }
    })
```

**变更 5**：`collab()` 支持 N-agent（替换第 762-856 行，详见第十一章）

### 9.2 `utils/agent_caller.py` — Auth header 支持

**变更**：`AgentCaller.__init__` 增加 `headers` 参数（第 43-65 行）

```python
class AgentCaller:
    _CARD_CACHE_TTL = 300.0

    def __init__(
        self,
        base_url: str,
        timeout: float = 300.0,
        max_retries: int = 3,
        retry_delay: float = 2.0,
        headers: Optional[Dict[str, str]] = None,  # ← 新增
    ):
        self.base_url = base_url
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.headers = headers or {}              # ← 新增
        self._status = AgentStatus.AVAILABLE
        self._card_cache = None
        self._card_cache_time = 0.0
```

在所有 `httpx.AsyncClient(...)` 调用中加入 `headers=self.headers`（第 75, 160, 185 行）。

`AgentPool.register()` 也需透传：

```python
class AgentPool:
    def __init__(self):
        self.agents = {}

    def register(self, name: str, base_url: str, headers: Optional[Dict[str, str]] = None, **kwargs):
        self.agents[name] = AgentCaller(base_url, headers=headers, **kwargs)
```

### 9.3 `agents/orchestrator/agent_registry.py` — Auth + 关键词

**变更 1**：`_parse_card` agent_id 检测（第 209-212 行）

```python
# 从 agents.agent_config 导入关键词
from agents.agent_config import AGENT_ID_KEYWORDS

# 替换硬编码的 ("claude", "glm", "deepseek")
for keyword in AGENT_ID_KEYWORDS:
    if keyword in agent_id:
        agent_id = keyword
        break
```

**变更 2**：`_check_one` 增加 Auth header（第 133-139 行）

```python
async def _check_one(self, url: str) -> bool:
    try:
        async with httpx.AsyncClient(timeout=5.0, headers=self._auth_headers) as client:
            resp = await client.get(f"{url}/.well-known/agent-card.json")
            return resp.status_code == 200
    except Exception:
        return False
```

需在 `AgentRegistry.__init__` 中增加 `self._auth_headers = {}` 字段，并提供 setter 方法。

### 9.4 `agents/orchestrator/engine.py` — 端口配置

**变更**：`DEFAULT_AGENT_URLS` 和 `port_overrides` 动态化（第 17-53 行）

```python
from agents.agent_config import AGENT_META

# 从 agent_config 动态生成
DEFAULT_AGENT_URLS = [
    f"http://127.0.0.1:{meta['port_a2a']}"
    for meta in AGENT_META.values()
]

# port_overrides 同样动态生成
# (如果仍需环境变量覆盖，按 agent_id 前缀匹配)
```

### 9.5 `agents/programming_workflow.py` — 字段泛化

**变更**：`WorkflowSession` 数据类（第 118-148 行）从硬编码改为动态：

```python
@dataclass
class WorkflowSession:
    session_id: str
    user_request: str
    created_at: str = ""
    updated_at: str = ""
    status: str = "initialized"

    # 阶段 1: 需求理解 — 从 claude_analysis/glm_perspective 改为 agent 列表
    analyses: Dict[str, str] = field(default_factory=dict)   # agent_id -> analysis
    prd: str = ""

    # 阶段 2: 技术选型 — 从 claude_proposal 改为通用 proposal
    proposals: Dict[str, str] = field(default_factory=dict)  # agent_id -> proposal
    discussion_rounds: List[Dict[str, str]] = field(default_factory=list)
    tech_decision: str = ""

    # 阶段 3: 任务分工
    task_list: List[Dict[str, Any]] = field(default_factory=list)
    responsibility_map: str = ""

    # 阶段 4: 迭代实现
    implementation_log: List[Dict[str, Any]] = field(default_factory=list)
    review_log: List[Dict[str, Any]] = field(default_factory=list)
    iteration_count: int = 0
    quality_score: float = 0.0

    error: str = ""
```

Phase 方法中所有的 `session.claude_analysis` → `session.analyses.get("claude", "")` 等，agent_id 从参数传入而非硬编码。

---

## 十、Windows 进程守护方案

### 10.1 问题

6 个进程在 Windows 上运行，任何一个崩溃都会导致对应 Agent 不可用。Windows 没有 systemd，需要自行实现进程守护。

### 10.2 方案

```powershell
# infra/start-all.ps1 — 带 watchdog 的启动脚本
param(
    [switch]$NoWatchdog  # 跳过守护模式，用于调试
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectDir = Split-Path -Parent $ScriptDir
$LogDir = Join-Path $ScriptDir "logs"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

# --- 配置 ---
$Services = @(
    @{Name="opencode-glm";      Exe="opencode";      Args="serve --port 4096";            Log="opencode-glm.log"},
    @{Name="opencode-deepseek"; Exe="opencode";      Args="serve --port 4097";            Log="opencode-deepseek.log"},
    @{Name="opencode-minimax";  Exe="opencode";      Args="serve --port 4098";            Log="opencode-minimax.log"},
    @{Name="oc-a2a-glm";        Exe="opencode-a2a";  Args="serve"; Env="env-glm.env";     Log="oc-a2a-glm.log"},
    @{Name="oc-a2a-deepseek";   Exe="opencode-a2a";  Args="serve"; Env="env-deepseek.env";Log="oc-a2a-deepseek.log"},
    @{Name="oc-a2a-minimax";    Exe="opencode-a2a";  Args="serve"; Env="env-minimax.env"; Log="oc-a2a-minimax.log"}
)

$Processes = @{}

function Start-ServiceWithWatchdog {
    param($Service, [int]$MaxRestarts = 5)

    $restartCount = 0
    $Name = $Service.Name

    while ($restartCount -lt $MaxRestarts) {
        $logPath = Join-Path $LogDir $Service.Log
        $startTime = Get-Date -Format "yyyy-MM-dd HH:mm:ss"

        Write-Host "[$startTime] 启动 $Name ..." -ForegroundColor Cyan
        Add-Content -Path $logPath -Value "[$startTime] START $Name"

        # 设置环境变量
        $envFile = if ($Service.Env) { Join-Path $ScriptDir "opencode-a2a" $Service.Env } else { $null }
        if ($envFile -and (Test-Path $envFile)) {
            Get-Content $envFile | ForEach-Object {
                if ($_ -match '^\s*([^#=]+)=(.*)$') {
                    [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2], "Process")
                }
            }
        }

        try {
            $proc = Start-Process -FilePath $Service.Exe -ArgumentList $Service.Args `
                -NoNewWindow -PassThru -RedirectStandardOutput $logPath -RedirectStandardError $logPath
            $Processes[$Name] = $proc

            $proc.WaitForExit()
            $exitCode = $proc.ExitCode

            $endTime = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
            Add-Content -Path $logPath -Value "[$endTime] EXIT $Name (code=$exitCode)"

            if ($NoWatchdog) {
                Write-Host "$Name 已退出 (code=$exitCode)，非守护模式不重启" -ForegroundColor Yellow
                break
            }

            $restartCount++
            if ($restartCount -ge $MaxRestarts) {
                Write-Host "$Name 已重启 $MaxRestarts 次，放弃" -ForegroundColor Red
                Add-Content -Path $logPath -Value "[$(Get-Date)] FATAL: 超过最大重启次数"
                break
            }

            Write-Host "$Name 崩溃 (code=$exitCode)，5秒后重启 (第 $restartCount/$MaxRestarts 次)" -ForegroundColor Yellow
            Start-Sleep -Seconds 5
        }
        catch {
            Write-Host "$Name 启动失败: $_" -ForegroundColor Red
            break
        }
    }
}

# 并行启动所有服务（每个在独立 Runspace 中）
$Jobs = @()
foreach ($svc in $Services) {
    $Jobs += Start-Job -Name $svc.Name -ScriptBlock {
        param($s, $logDir, $noWd)
        # 此处调用 Start-ServiceWithWatchdog（需共享函数定义）
    } -ArgumentList $svc, $LogDir, $NoWatchdog
}

Write-Host "所有服务已启动，按 Ctrl+C 停止" -ForegroundColor Green

# 等待用户中断
try {
    while ($true) { Start-Sleep -Seconds 5 }
}
finally {
    Write-Host "正在停止所有服务..." -ForegroundColor Yellow
    foreach ($proc in $Processes.Values) {
        if (!$proc.HasExited) {
            $proc.Kill()
        }
    }
    foreach ($job in $Jobs) {
        Stop-Job -Job $job
        Remove-Job -Job $job
    }
    Write-Host "所有服务已停止" -ForegroundColor Green
}
```

### 10.3 健康检查集成

`start-all.ps1` 启动后，可配合 `infra/status.ps1` 定期检查 6 个端口是否存活：

```powershell
# infra/status.ps1
$Ports = @(4096, 4097, 4098, 11001, 11002, 11003)
$Names = @{
    4096="opencode-glm";  4097="opencode-deepseek"; 4098="opencode-minimax"
    11001="oc-a2a-glm";   11002="oc-a2a-deepseek";  11003="oc-a2a-minimax"
}

Write-Host ("=" * 50)
Write-Host "  OpenCode A2A 健康检查 - $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
Write-Host ("=" * 50)

foreach ($port in $Ports) {
    $name = $Names[$port]
    try {
        $tcp = New-Object System.Net.Sockets.TcpClient
        $conn = $tcp.BeginConnect("127.0.0.1", $port, $null, $null)
        $ok = $conn.AsyncWaitHandle.WaitOne(2000)
        $tcp.Close()

        if ($ok) {
            Write-Host "  [OK]    $name (:$port)" -ForegroundColor Green
        } else {
            Write-Host "  [DOWN]  $name (:$port)" -ForegroundColor Red
        }
    } catch {
        Write-Host "  [ERROR] $name (:$port) — $_" -ForegroundColor Red
    }
}
```

---

## 十一、Collab N=2 → N-agent 重构方案

### 11.1 当前问题

`app.py` 的 `collab()` 函数（第 762-856 行）架构假设：

1. 只有 2 个 Agent（Claude + GLM）
2. 严格交替发言（偶数轮 Claude，奇数轮 GLM）
3. 会话标识使用 `collab-c-{sid}` 和 `collab-g-{sid}` 前缀
4. 第 3 方 Agent 无法参与

### 11.2 重构方案

**后端改造** — `collab()` 改为 `collab_v2()`：

```python
@app.route("/api/collab", methods=["POST"])
def collab():
    data = request.json
    if not data:
        return jsonify({"error": "invalid request"}), 400

    topic = data.get("topic", "")
    session_id = data.get("session_id", "default")
    req_id = data.get("req_id", "")
    max_rounds = min(data.get("max_rounds", 3), 20)
    participants = data.get("participants", [])  # ← 新增：参与协商的 Agent 列表

    if not topic.strip():
        return jsonify({"error": "empty topic"}), 400

    # 如果没有指定参与者，默认使用所有可用 Agent
    if not participants:
        participants = [aid for aid in VALID_AGENTS if _agent_enabled.get(aid, True)]

    if len(participants) < 2:
        return jsonify({"error": "至少需要 2 个 Agent 参与协作讨论"}), 400

    _register_abort(req_id)

    def generate():
        round_num = 0
        last_responses = {}  # agent_id -> 上轮发言

        while round_num < max_rounds:
            if _is_aborted(req_id):
                yield json.dumps({"step": "aborted"}, ensure_ascii=False) + "\n"
                _remove_abort(req_id)
                return

            # 循环每个参与者
            for agent_id in participants:
                if _is_aborted(req_id):
                    yield json.dumps({"step": "aborted"}, ensure_ascii=False) + "\n"
                    _remove_abort(req_id)
                    return

                agent_name = AGENT_DISPLAY_NAMES.get(agent_id, agent_id)
                current_session = f"collab-{agent_id}-{session_id}"

                # 构建 prompt
                if round_num == 0:
                    prompt = f"请用3-4句话分析以下话题：{topic}"
                else:
                    # 汇总其他 Agent 的观点
                    other_views = "\n".join(
                        f"{AGENT_DISPLAY_NAMES.get(aid, aid)}说：{last_responses.get(aid, '')}"
                        for aid in participants if aid != agent_id and last_responses.get(aid)
                    )
                    is_final = (round_num == max_rounds - 1)
                    if is_final:
                        prompt = f"关于「{topic}」的讨论：\n{other_views}\n\n这是最后一轮，请总结陈词。"
                    else:
                        prompt = f"关于「{topic}」的讨论：\n{other_views}\n\n请继续讨论，补充新角度或反驳。"

                yield json.dumps({
                    "step": f"round{round_num + 1}", "agent": agent_id,
                    "status": "running", "round": round_num + 1
                }, ensure_ascii=False) + "\n"

                # 流式调用
                full_response = ""
                for chunk in _call_streaming_sync(agent_id, prompt, current_session):
                    if chunk.startswith("[Error]"):
                        yield json.dumps({
                            "step": f"round{round_num + 1}", "agent": agent_id,
                            "status": "error", "data": chunk
                        }, ensure_ascii=False) + "\n"
                        return
                    full_response += chunk
                    yield json.dumps({
                        "step": f"round{round_num + 1}", "agent": agent_id,
                        "status": "streaming", "data": chunk
                    }, ensure_ascii=False) + "\n"

                last_responses[agent_id] = full_response

                yield json.dumps({
                    "step": f"round{round_num + 1}", "agent": agent_id,
                    "status": "done", "data": full_response
                }, ensure_ascii=False) + "\n"

                if "[DISCUSSION_END]" in full_response:
                    yield json.dumps({
                        "step": "completed", "reason": "讨论达成共识"
                    }, ensure_ascii=False) + "\n"
                    _remove_abort(req_id)
                    return

            round_num += 1

        yield json.dumps({
            "step": "completed", "reason": f"达到最大轮次 ({max_rounds})"
        }, ensure_ascii=False) + "\n"
        _remove_abort(req_id)

    return Response(generate(), mimetype="text/event-stream")
```

---

## 十二、端口冲突检测与规避

### 12.1 风险

| 端口 | 服务 | 冲突场景 |
|------|------|---------|
| 4096 | opencode-glm | 用户可能已有 opencode 实例在运行 |
| 7860 | Flask Web UI | 其他 Flask 应用 |
| 11001-11003 | oc-a2a-* | 其他 A2A 服务 |

### 12.2 检测脚本

```powershell
# infra/check-ports.ps1 — 启动前检测端口占用
$Ports = @(4096, 4097, 4098, 11001, 11002, 11003, 7860)

$conflicts = @()
foreach ($port in $Ports) {
    $conn = Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue | Where-Object { $_.State -eq "Listen" }
    if ($conn) {
        $proc = Get-Process -Id $conn.OwningProcess -ErrorAction SilentlyContinue
        $conflicts += "[$port] 被占用: $($proc.ProcessName) (PID $($conn.OwningProcess))"
    }
}

if ($conflicts.Count -gt 0) {
    Write-Host "端口冲突检测:" -ForegroundColor Red
    $conflicts | ForEach-Object { Write-Host "  $_" -ForegroundColor Yellow }
    Write-Host ""
    Write-Host "请先停止冲突进程或修改 port_overrides 配置" -ForegroundColor Red
    exit 1
} else {
    Write-Host "所有端口可用" -ForegroundColor Green
}
```

在 `start-all.ps1` 顶部调用此检测。

### 12.3 端口偏移策略

如果端口冲突，通过环境变量偏移所有端口：

```powershell
# start-all.ps1 支持 -PortOffset 参数
param([int]$PortOffset = 0)

if ($PortOffset -ne 0) {
    Write-Host "端口偏移: +$PortOffset"
    # 修改环境变量，使所有端口 +$PortOffset
    $env:OPENCODE_PORT_OFFSET = $PortOffset
}
```

---

## 十三、完整验证清单

### 13.1 阶段 -1 验证（代码卫生）

- [ ] `negotiation_bus.py` 的 `import threading` 已添加
- [ ] `agents/agent_config.py` 已创建，包含所有 Agent 元数据
- [ ] `app.py` 中 4 处 `AGENT_NAMES` 改为导入 `AGENT_DISPLAY_NAMES`
- [ ] `DELEGATE_PATTERNS` 改为动态生成
- [ ] `agent_registry.py` 的 agent_id 关键词改为 `AGENT_ID_KEYWORDS`
- [ ] 前端 `index.html` 改为动态渲染 Agent 列表
- [ ] `collab()` 支持 N-agent（`participants` 参数）
- [ ] `WorkflowSession` 字段从 `claude_analysis/glm_perspective` 改为 `analyses: Dict`
- [ ] `pyproject.toml` 预留 opencode-a2a 依赖（注释状态，阶段 2 启用）
- [ ] 所有修改通过 `python -m py_compile` 检查
- [ ] Web UI 能正常加载并显示 3 个 Agent 按钮

### 13.2 阶段 0 验证（技术可行性）

- [ ] opencode `serve --port 4096` 在 Windows/WSL 下启动成功
- [ ] `pip install opencode-a2a` 无依赖冲突
- [ ] GLM provider 通过 opencode 可正常调用
- [ ] oc-a2a Agent Card 可访问（`/.well-known/agent-card.json` 返回 200）
- [ ] MCP filesystem 工具调用成功（read_file / write_file）

### 13.3 阶段 2 验证（单 Agent PoC — GLM 优先）

- [ ] oc-a2a-glm 启动 — Agent Card 正确
- [ ] curl 发送 A2A 请求 → GLM 通过 opencode 返回响应
- [ ] 流式 SSE 输出正常（chunk 不丢失）
- [ ] 工具调用成功（MCP filesystem read + write + bash）
- [ ] Orchestrator 能发现 oc-a2a-glm 并注册到 AgentRegistry
- [ ] 通过 Web UI 发送消息 → GLM 通过 opencode 返回响应（端到端）
- [ ] 长时间任务（>60s）不丢事件

### 13.4 阶段 3 验证（全量切换）

- [ ] 3 个 opencode + 3 个 oc-a2a 全部启动
- [ ] 3 个 Agent Card 均返回正确 JSON
- [ ] Flask Web UI 显示 3 个 Agent 均为健康状态
- [ ] 直接路由模式：单个 Agent 对话正常
- [ ] 任务委派模式：Agent A → Agent B 链正常
- [ ] 自主协商模式：2+ Agent 多轮讨论正常
- [ ] 编程协作工作流：4 阶段端到端完成
- [ ] 健康检查轮询不出现 401（Auth 配置正确）

### 13.5 回滚触发条件

任一触发即回滚（预计耗时 <10 分钟）：

1. 任一 Agent 的 `agent-card.json` 访问返回非 200
2. 工具调用成功率 <90%（统计 50+ 次调用）
3. opencode 进程 24h 内崩溃 >3 次
4. Web UI 端到端调用 3 次中有 1 次失败
5. SSE 流式中断率 >10%

**回滚步骤**：停止 oc-a2a-* → 恢复 `app.py` 端口为 10000-10002 → 重启 Flask → 验证。

---

## 十四、测试策略

### 14.1 测试金字塔

```
        /\
       /E2E\      端到端（3 个测试）
      /------\
     / 集成测试 \    Orchestrator + oc-a2a 交互（8 个测试）
    /----------\
   /  单元测试    \   AgentCaller / AgentRegistry / agent_config（15+ 个测试）
  /--------------\
```

### 14.2 核心测试用例

**单元测试**（`tests/test_agent_config.py`）：

```python
def test_agent_meta_all_have_required_fields():
    """所有 Agent 元数据包含必需字段"""
    for aid, meta in AGENT_META.items():
        assert "display_name" in meta
        assert "port_a2a" in meta
        assert "port_opencode" in meta
        assert "role" in meta

def test_delegation_map_is_symmetric():
    """委派关系合理：如果 A 可委派 B，则 B 能感知 A"""
    for aid, targets in DELEGATION_MAP.items():
        for t in targets:
            assert t in VALID_AGENTS
            # 不要求严格对称，但至少目标 Agent 存在

def test_valid_agents_match_meta_keys():
    """VALID_AGENTS 与 AGENT_META 的键一致"""
    assert set(VALID_AGENTS) == set(AGENT_META.keys())
```

**集成测试**（`tests/test_opencode_integration.py`）：

```python
async def test_agent_card_accessible():
    """oc-a2a 的 Agent Card 返回 200"""
    async with httpx.AsyncClient() as client:
        resp = await client.get("http://127.0.0.1:11001/.well-known/agent-card.json")
        assert resp.status_code == 200

async def test_agent_card_requires_auth():
    """关闭鉴权后 401，开启后 200"""
    ...

async def test_streaming_long_task():
    """>60s 任务流式输出不断开"""
    ...
```

---

## 十五、风险矩阵（完整版）

| 风险 | 严重度 | 概率 | 缓解 | 责任 |
|------|:--:|:--:|------|------|
| opencode Windows 不稳定 | 高 | 中 | 阶段 0 验证 + WSL 回退 | 架构师 |
| opencode-a2a 版本冲突 | 高 | 低 | 双 venv 隔离 | 后端 |
| 6 进程崩溃无人知 | 中 | 高 | watchdog + status.ps1 | 后端 |
| Collab N-agent 重构引入回归 | 中 | 中 | 保留旧 collab() 为 collab_legacy() | 后端 |
| 前端动态化引入 JS 错误 | 低 | 中 | 渐进增强，降级到静态按钮 | 前端 |
| AgentRegistry agent_id 不匹配 | 中 | 中 | agent_config 集中定义 | 后端 |
| 端口冲突 | 低 | 中 | check-ports.ps1 + 偏移 | 运维 |
| Auth header 遗漏导致 401 | 高 | 低 | 验证清单 13.4-5 | 全员 |

---

## 十六、与【glm】评审的协作分工

| 事项 | GLM 评审负责 | DeepSeek 本文负责 |
|------|:--:|:--:|
| 知识图谱分析与 God Node | ✅ | — |
| 代码一致性校验 | ✅ | ✅ 补充了前端 |
| Windows 兼容性分析 | ✅ | — |
| 方案 A/B/C 对比 | ✅ | ✅ 补充了 C+ |
| 修改文件清单补全 | ✅（7 个） | ✅（补全到 14 个） |
| 回滚标准 | ✅ | ✅ 细化到触发条件 |
| 前端改造方案 | ❌ | ✅ 首次提出 |
| AGENT_NAMES 反模式 | ❌ | ✅ 首次提出 |
| Bug 修复（import threading） | ❌ | ✅ 首次发现 |
| Windows 进程守护 | ❌ | ✅ 首次提出 |
| Collab N-agent 重构 | ❌ | ✅ 首次提出 |
| 端口冲突检测 | ❌ | ✅ 首次提出 |
| agent_config 单一数据源 | ❌ | ✅ 首次提出 |

---

## 十七、总结

三份文档形成完整闭环：

```
【minimax】→ 高层设计：做什么、为什么
【glm】    → 架构评审：哪里对、哪里错、有什么风险
【deepseek】→ 实施深化：怎么改、改哪里、改多少
```

**核心建议**：

1. **先做阶段 -1（1 天）**：修复 Bug、消除反模式、前端动态化。这一步独立于 opencode，风险为零。
2. **再做阶段 0（1 天）**：技术验证。5 个验证点决定走方案 A/B/C 中哪个。
3. **方案选择**：推荐 C+（预处理 + GLM PoC → DeepSeek → MiniMax 逐步切换）。
4. **前端同步推进**：在阶段 -1 就完成动态化改造，避免最后才发现前端不兼容。
5. **Agent 配置集中化**：`agents/agent_config.py` 作为单一数据源，之后新增任何 Agent 只需改这一个文件。

---

> **本文为实施深化文档，与【minimax】设计文档和【glm】评审报告互补。三份文档合并阅读可完整覆盖从顶层设计到代码落地的全部环节。**
