# A2A Multi-Agent System

<div align="center">

![Version](https://img.shields.io/badge/version-0.3.0-blue)
![Python](https://img.shields.io/badge/python-3.12-green)
![License](https://img.shields.io/badge/license-MIT-orange)
![Agents](https://img.shields.io/badge/agents-3-purple)

**基于 A2A 协议的多 Agent 智能编排协作系统**

</div>

---

## 📖 项目简介

A2A Multi-Agent System 是一个基于 [A2A 协议](https://a2a-protocol.org) 构建的多 Agent 智能编排协作系统，实现了 **Claude Opus 4.6**、**GLM-5.1** 和 **DeepSeek** 三个 AI Agent 的智能协作，支持全自动任务编排。

**核心特性：**
- ✅ 标准化的 Agent 间通信（A2A 协议）
- ✅ 三 Agent 独立对话窗口（Claude / GLM / DeepSeek）
- ✅ 全自动智能编排引擎（任务分析 → Agent 选择 → 执行 → 结果汇总）
- ✅ 协作空间支持多轮讨论
- ✅ 流式输出，实时响应
- ✅ 智能任务委派
- ✅ 14 个 Matt Pocock 专业编程 Skills
- ✅ 12 个工具函数（文件操作、代码执行、搜索等）
- ✅ 5 阶段编程协作工作流
- ✅ 安全沙箱 + 路径白名单 + 命令注入防护
- ✅ 简洁的 Web 界面

---

## ✨ 功能特性

### 🤖 三 Agent 系统

| Agent | 模型 | 特长 | 端口 |
|-------|------|------|------|
| **Claude Agent** | claude-opus-4-6 | 高级分析、推理、总结、架构设计 | 10000 |
| **GLM Agent** | glm-5.1 | 中文理解、内容生成、知识问答 | 10001 |
| **DeepSeek Agent** | deepseek-chat | 代码编写、逻辑推理、数学分析 | 10002 |

### 🎯 四大功能模块

#### 1. Agent 对话窗口
- 与 Claude / GLM / DeepSeek 直接对话
- 支持流式输出
- 可以说"让 XX 去..."触发任务委派

#### 2. 智能编排
- 输入自然语言任务，系统自动分析并分配最合适的 Agent
- 支持四种编排模式：直接路由、任务分解、Agent 协商、动态工作流
- 实时显示编排进度

#### 3. 协作空间
- 多 Agent 多轮讨论
- 智能轮次识别（最多 20 轮）
- 适合辩论、头脑风暴等场景
- 最后一轮自动总结

#### 4. 编程协作
- 5 阶段完整流程：需求分析 → 技术选型 → 任务分解 → 代码实现 → 测试验证
- 支持 TDD 模式
- 自动代码审查

### 🛠️ 工具集成（12 个）

- **文件操作** - 读取/写入文件（路径白名单验证）
- **目录浏览** - 列出目录内容
- **命令执行** - 白名单命令执行（git/npm/python/pip 等）
- **代码分析** - Python 代码静态分析
- **天气查询** - 查询指定城市天气
- **GitHub 热点** - 获取 GitHub Trending 项目
- **网页搜索** - DuckDuckGo 搜索
- **网页抓取** - URL 内容获取（SSRF 防护）
- **代码执行** - 安全沙箱执行 Python 代码（5秒超时）
- **任务管理** - Todo 列表读写

### 🛡️ 安全特性

- **代码执行沙箱** - 禁止文件/网络/系统操作，5秒超时，100行输出限制
- **路径遍历防护** - `os.path.realpath()` + `os.path.commonpath()` 白名单验证
- **命令注入防护** - `shlex.split()` + `create_subprocess_exec()` 参数化执行
- **SSRF 防护** - 内网 IP / 元数据端点 / 私有域名黑名单
- **命令白名单** - 仅允许 git/npm/python/pip 等安全命令
- **文件大小限制** - 读 500KB，写 1MB

---

## 🚀 快速开始

### 环境要求

- Python 3.12+
- Windows / macOS / Linux
- 8GB+ RAM

### 安装依赖

```bash
cd D:\trae_Dproject3\a2a-agents
pip install -r requirements.txt
```

### 配置 API Keys

编辑 `.env` 文件：

```env
# Claude API
CLAUDE_API_KEY=your_claude_api_key
CLAUDE_BASE_URL=https://cc-vibe.com
CLAUDE_MODEL=claude-opus-4-6

# GLM API
GLM_API_KEY=your_glm_api_key
GLM_BASE_URL=https://open.bigmodel.cn/api/coding/paas/v4
GLM_MODEL=glm-5.1

# Ports
CLAUDE_AGENT_PORT=10000
GLM_AGENT_PORT=10001
WEB_UI_PORT=7860
```

### 启动系统

```bash
python app.py
```

服务将在 **http://127.0.0.1:7860** 启动

---

## 📚 使用指南

### 基础对话

1. 点击左侧菜单 **"💬 Claude 对话"** 或 **"💬 GLM-5.1 对话"**
2. 在输入框输入消息，按 Enter 或点击"发送"
3. 查看 Agent 流式响应
4. 点击"⏹ 停止"可中断生成

### 任务委派

在任一对话窗口输入：
```
让 GLM 去查询北京的天气
让 Claude 去分析一下 AI 发展趋势
```

系统会自动识别委派意图，将任务转发给目标 Agent。

### 协作讨论

1. 点击 **"🤝 协作空间"**
2. 输入讨论话题，例如：
   ```
   辩论：微服务架构 vs 单体架构，在中小型项目中哪个更合适？
   Claude 支持微服务，GLM 支持单体。双方模拟4轮
   ```
3. 系统自动识别轮次（4轮 = 8次发言）
4. 观察双方逐字辩论，最后一轮自动总结

**轮次识别规则：**
- "4轮" → 8次发言（每方4次）
- "6回合" → 12次发言
- "3辩" → 6次发言
- 最多支持 20 轮（40次发言）

---

## 🔧 高级功能

### 流式输出

所有窗口均支持流式输出：
- Claude 对话窗口：逐字显示 Claude 回复
- GLM 对话窗口：逐字显示 GLM 回复
- 协作空间：逐字显示双方辩论内容

### 思考状态提示

每个 Agent 思考时会显示：
- "Claude 思考中..." + 动画
- "GLM-5.1 思考中..." + 动画

### 代码执行示例

```python
# 在对话窗口输入
帮我执行这段代码：
print("Hello, A2A!")
for i in range(5):
    print(f"Count: {i}")
```

Agent 会调用代码执行工具，在安全沙箱中运行。

---

## 📁 项目结构

```
a2a-agents/
├── agents/                          # Agent 实现
│   ├── claude_agent/
│   │   ├── __main__.py              # Claude Agent 服务端
│   │   └── agent_executor.py        # Claude API 调用
│   ├── glm_agent/
│   │   ├── __main__.py              # GLM Agent 服务端
│   │   └── agent_executor.py        # GLM API 调用
│   ├── deepseek_agent/
│   │   ├── __main__.py              # DeepSeek Agent 服务端
│   │   └── agent_executor.py        # DeepSeek API 调用
│   ├── orchestrator/                # 编排引擎
│   │   ├── engine.py                # 编排引擎主入口
│   │   ├── agent_registry.py        # Agent 注册表（动态发现）
│   │   ├── task_analyzer.py         # LLM 任务分析器
│   │   ├── workflow_engine.py       # 工作流引擎（5种执行策略）
│   │   ├── negotiation_bus.py       # Agent 间协商总线
│   │   ├── skill_matcher.py         # 技能匹配器
│   │   ├── models.py                # 数据模型
│   │   └── prompts.py               # LLM Prompt 模板
│   ├── tools.py                     # 工具函数（12 个）
│   ├── skill_loader.py              # Matt Pocock Skills 加载器
│   ├── programming_workflow.py      # 编程协作工作流
│   ├── session_manager.py           # 会话管理器
│   ├── error_handling.py            # Result 类型错误处理
│   └── proto_compat.py              # Protobuf 兼容性补丁
├── utils/                           # 工具模块
│   ├── agent_caller.py              # Agent 调用器（A2A 协议 + 重试）
│   ├── history_manager.py           # 历史记录管理器
│   └── scenarios.py                 # 场景管理器
├── hosts/
│   └── host_client.py               # A2A Host 客户端
├── templates/
│   └── index.html                   # Web UI（多窗口架构）
├── docs/                            # 文档目录
├── app.py                           # Flask 主应用
├── config.py                        # 统一配置管理
├── chat.py                          # CLI 交互模式
├── run.py                           # 启动器
├── .env.example                     # 环境配置示例
├── requirements.txt                 # Python 依赖
└── README.md                        # 本文件
```

---

## 📖 文档

- [A2A 自动编排升级设计文档](./docs/A2A自动编排升级设计文档.md) - 全自动编排引擎设计
- [项目进度报告](./PROGRESS_REPORT.md) - v0.2.5 完成报告
- [安全修复报告](./SECURITY_FIXES_REPORT.md) - 安全加固详情
- [A2A 官方文档](https://a2a-protocol.org) - A2A 协议规范
- [知识图谱](../graphify-out/graph.html) - 项目代码知识图谱（浏览器打开）
- [图谱分析报告](../graphify-out/GRAPH_REPORT.md) - 图谱审计报告

---

## 🐛 故障排查

### Agent 无法启动

**问题：** `Address already in use`

**解决：**
```bash
# Windows
netstat -ano | findstr :7860
taskkill /PID <PID> /F

# Linux/macOS
lsof -i :7860
kill -9 <PID>
```

### API 调用失败

**问题：** `[Error] 连接错误：无法连接到 Agent`

**检查：**
1. API Key 是否正确配置？
2. 网络是否正常？
3. API 服务是否可用？

**解决：**
```bash
# 检查健康状态
curl http://127.0.0.1:7860/health
```

---

## 🔄 更新日志

### v0.3.0 (2026-05-28)

**新增 Agent：**
- ✅ 新增 DeepSeek Agent（代码编写、逻辑推理、数学分析）
- ✅ 三 Agent 系统完整运行

**编排引擎：**
- ✅ 全自动编排引擎 `agents/orchestrator/`
- ✅ `AgentRegistry` - Agent 动态注册与发现（AgentCard 能力查询）
- ✅ `TaskAnalyzer` - LLM 智能任务分析（替代正则匹配）
- ✅ `WorkflowEngine` - 5 种执行策略（direct/sequential/parallel/discuss/workflow）
- ✅ `NegotiationBus` - Agent 间自主协商通信
- ✅ `SkillMatcher` - 技能匹配与 Agent 选择

**编程协作：**
- ✅ 5 阶段编程工作流（需求分析 → 技术选型 → 任务分解 → 代码实现 → 测试验证）
- ✅ 14 个 Matt Pocock 专业编程 Skills 集成
- ✅ 12 个工具函数（文件操作、命令执行、搜索、代码分析等）

**安全加固：**
- ✅ P0: 路径遍历漏洞修复（`os.path.realpath` + 白名单）
- ✅ P0: 命令注入风险修复（`shlex.split` + 参数化执行）
- ✅ SSRF 防护增强（内网 IP / 元数据端点黑名单）
- ✅ 代码质量评分 7.5 → 9.0，安全评分 6.0 → 9.5

**知识图谱：**
- ✅ 使用 Graphify 生成项目知识图谱（610 nodes, 1269 edges, 52 communities）
- ✅ 交互式 HTML 可视化 + JSON 图数据 + 审计报告

### v0.2.3 (2026-04-27)

**架构优化：**
- ✅ 新增 `agents/session_manager.py` 公共会话管理模块（单例模式 + 线程安全）
- ✅ 消除 Claude/GLM Agent 间重复的会话管理代码
- ✅ `_cleanup()` 方法锁内聚化，独立线程安全

**安全加固：**
- ✅ `web_fetch` SSRF 防护增强：新增 `BLOCKED_HOSTS` 黑名单（localhost/AWS metadata/GCP metadata）
- ✅ `web_fetch` 新增内网域名后缀检查（.local/.internal/.intranet）
- ✅ 私有 IP/回环地址/保留地址检测

**性能优化：**
- ✅ HTTP 连接池复用：`httpx.AsyncClient` 改为模块级共享实例，避免每次请求创建新连接
- ✅ `abort_events` 内存泄漏修复：新增 TTL（600s）自动清理 + 每 5 分钟定期清理线程

**代码质量：**
- ✅ 全项目 `print` 替换为 `logging` 模块（25+ 处），支持日志级别和结构化输出
- ✅ 统一事件循环：`_call_streaming_sync` 改用 `_run_async()`，消除多事件循环混乱
- ✅ `sys.path.insert` 全部清理（6 个文件），改用标准 Python 包导入

**用户体验：**
- ✅ 协作讨论相似度提前终止：≥3 轮后自动检测观点趋同（>80% 相似度），避免无效轮次

**文档：**
- ✅ 新增《项目设计架构文档 v2.0》，完整覆盖协议规范 + 应用架构 + 优化建议

### v2.1 (2026-04-24)

**Bug 修复：**
- ✅ 修复窗口消息错乱问题（流式消息 ID 冲突）
- ✅ 修复历史记录截断逻辑错误
- ✅ 修复协作空间 req_id 未定义错误
- ✅ 修复对话历史不保存问题

**新增功能：**
- ✅ 协作空间支持流式输出
- ✅ 智能轮次识别（最多 20 轮）
- ✅ 思考中提示显示模型名称
- ✅ 代码执行超时限制（5秒）
- ✅ API Key 启动验证

**优化改进：**
- ✅ 文档整理到 docs/ 目录
- ✅ 完善错误处理和异常捕获
- ✅ 提升用户体验和界面流畅度

### v2.0 (2026-04-23)

**新增功能：**
- ✅ 错误处理和重试机制（最多 3 次）
- ✅ 流式输出支持
- ✅ 历史记录后端存储
- ✅ 6 个新协作场景（场景 4-9）
- ✅ Agent 连接池
- ✅ 增强版 Web UI（渐变色、动画效果）

**优化改进：**
- ✅ 代码结构重构（utils 模块）
- ✅ 完善技术文档
- ✅ 友好的错误提示
- ✅ 性能优化

### v1.0 (2026-04-23)

**初始版本：**
- ✅ A2A 协议集成
- ✅ Claude + GLM 双 Agent 系统
- ✅ 3 个预设场景
- ✅ 基础 Web UI
- ✅ 调研报告

---

## 🎯 路线图

### 短期计划
- [ ] 添加历史记录查看按钮（前端）
- [ ] 支持导出对话记录（Markdown/JSON）
- [ ] 添加单元测试
- [ ] 优化错误提示

### 中期计划
- [ ] 实现自动编排引擎
- [ ] 工作流可视化
- [ ] 自定义场景编排
- [ ] 引入 Redis 缓存

### 长期计划
- [ ] 多租户支持
- [ ] Agent 市场
- [ ] 分布式编排
- [ ] 企业级功能

---

## 📄 许可证

本项目采用 MIT 许可证

---

## 🙏 致谢

- [A2A Protocol](https://a2a-protocol.org) - Agent 间通信标准
- [Anthropic](https://www.anthropic.com) - Claude API
- [智谱 AI](https://open.bigmodel.cn) - GLM API
- [Flask](https://flask.palletsprojects.com/) - Web 框架

---

## 📞 联系方式

- **Gitee 仓库：** http://172.31.45.252:3001/tangzean/a2a
- **问题反馈：** 通过 Issues 提交

---

<div align="center">

Made with ❤️ by AI Architect Team

</div>
