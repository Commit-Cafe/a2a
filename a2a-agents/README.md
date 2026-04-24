# A2A Multi-Agent System - Enhanced Edition

<div align="center">

![Version](https://img.shields.io/badge/version-2.1-blue)
![Python](https://img.shields.io/badge/python-3.12-green)
![License](https://img.shields.io/badge/license-MIT-orange)

**基于 A2A 协议的多 Agent 协作系统 - 增强版**

[功能特性](#-功能特性) • [快速开始](#-快速开始) • [使用指南](#-使用指南) • [文档](#-文档) • [更新日志](#-更新日志)

</div>

---

## 📖 项目简介

A2A Multi-Agent System 是一个基于 [A2A 协议](https://a2a-protocol.org) 构建的多 Agent 协作系统，实现了 Claude Opus 4.6 和 GLM-5.1 两个 AI Agent 的智能协作。

**核心价值：**
- ✅ 标准化的 Agent 间通信（A2A 协议）
- ✅ 9 种预设协作场景
- ✅ 完善的错误处理和重试机制
- ✅ 历史记录管理
- ✅ 流式输出，实时响应
- ✅ 简洁大气的 Web 界面

---

## ✨ 功能特性

### 🤖 双 Agent 系统

| Agent | 模型 | 特长 | 端口 |
|-------|------|------|------|
| **Claude Agent** | claude-opus-4-6 | 高级分析、推理、总结 | 10000 |
| **GLM Agent** | glm-5.1 | 中文理解、内容生成、知识问答 | 10001 |

### 🎯 9 种协作场景

1. **📋 任务委派** - Claude 分析 → GLM 执行 → Claude 总结
2. **💬 多轮对话** - Claude 引入 → GLM 补充 → Claude 综合
3. **📊 信息检索+总结** - GLM 生成 → Claude 分析
4. **🔍 代码审查** - Claude 审查 → GLM 优化 → Claude 报告
5. **🌐 翻译与润色** - GLM 翻译 → Claude 润色 → GLM 校对
6. **💡 头脑风暴** - 双 Agent 提出创意 → Claude 评估
7. **⚔️ 辩论对抗** - Claude 正方 vs GLM 反方 → 多轮辩论
8. **📖 故事接龙** - 双 Agent 接力创作完整故事
9. **🔧 问题解决** - 分析 → 方案 → 评估 → 优化

### 🛡️ 核心功能

- ✅ **错误处理** - 智能错误分类、自动重试（最多 3 次）
- ✅ **流式输出** - 实时响应，逐字显示（支持所有窗口）
- ✅ **历史记录** - 自动保存对话、支持导出 Markdown/JSON
- ✅ **健康检查** - Agent 状态监控
- ✅ **连接池管理** - 统一管理多个 Agent
- ✅ **美观界面** - 渐变色设计、动画效果、响应式布局
- ✅ **智能轮次** - 自动识别辩论轮次（最多 20 轮）
- ✅ **安全沙箱** - 代码执行超时限制（5秒）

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

**依赖列表：**
```
a2a-sdk==1.0.1
protobuf==5.29.6
httpx==0.28.1
uvicorn==0.44.0
starlette==1.0.0
flask==3.1.2
python-dotenv==1.2.1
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

**一键启动：**

```bash
python app.py
```

服务将在 **http://127.0.0.1:7860** 启动

---

## 📚 使用指南

### 基础对话

1. 点击左侧菜单 **"💬 Claude 对话"** 或 **"💬 GLM-5.1 对话"**
2. 在输入框输入消息
3. 点击 **"发送"** 按钮
4. 查看 Agent 响应（支持流式输出）

### 协作场景

#### 任务委派

1. 在 Claude 窗口输入："让 GLM 去查询北京的天气"
2. 系统自动切换到协作空间
3. 观察委派流程：分析 → 执行 → 总结

#### 辩论对抗

1. 点击 **"🤝 协作空间"**
2. 输入辩论话题，例如：
   ```
   辩论：微服务架构 vs 单体架构，在中小型项目中哪个更合适？
   Claude 支持微服务，GLM 支持单体。双方模拟4轮，分别对应1辩~4辩
   ```
3. 系统自动识别轮次（4轮 = 8次发言）
4. 观察双方逐字辩论，最后一轮自动总结

### 查看历史记录

1. 点击 **"📚 历史记录"**
2. 浏览所有对话会话
3. 点击 **"查看详情"** 查看完整对话

---

## 🔧 高级功能

### 智能轮次识别

协作空间支持自动识别用户指定的轮次：

```
"双方模拟4轮" → 8次发言（每方4次）
"进行6回合讨论" → 12次发言
"3辩制" → 6次发言
```

最多支持 20 轮（40 次发言）。

### 流式输出

所有窗口（Claude、GLM、协作空间）均支持流式输出，实时显示 AI 生成的内容。

### 代码执行安全

- 沙箱环境，禁止文件/网络/系统操作
- 5秒超时限制
- 输出行数限制（100行）
- AST 语法检查

---

## 📁 项目结构

```
D:\trae_Dproject3\a2a-agents\
├── agents/                          # Agent 实现
│   ├── claude_agent/
│   │   ├── __main__.py              # Claude Agent 服务端
│   │   └── agent_executor.py       # Claude API 调用
│   ├── glm_agent/
│   │   ├── __main__.py              # GLM Agent 服务端
│   │   └── agent_executor.py       # GLM API 调用
│   ├── tools.py                     # 工具函数（天气、GitHub、搜索、代码执行）
│   └── proto_compat.py              # Protobuf 兼容性补丁
├── utils/                           # 工具模块
│   ├── agent_caller.py              # Agent 调用器（错误处理+重试）
│   ├── history_manager.py           # 历史记录管理器
│   └── scenarios.py                 # 场景管理器（9个场景）
├── templates/                       # 前端模板
│   └── index.html                   # Web UI（三窗口架构）
├── docs/                            # 文档目录 ⭐
│   ├── A2A_调研与测试报告.md
│   ├── A2A自动编排技术方案.md
│   ├── claude-code-review-final.md  # 完整 Code Review 报告
│   ├── 任务完成报告.md
│   └── 功能完善说明.md
├── history/                         # 历史记录存储（自动创建）
├── app.py                           # Flask 主应用 ⭐
├── .env                             # 环境配置
├── .env.example                     # 环境配置示例
└── README.md                        # 本文件
```

---

## 📖 文档

- [完整 Code Review 报告](./docs/claude-code-review-final.md) - 代码质量审查和修复记录
- [A2A 自动编排技术方案](./docs/A2A自动编排技术方案.md) - 未来自动编排的技术设计
- [A2A 调研与测试报告](./docs/A2A_调研与测试报告.md) - 协议调研和测试结果
- [功能完善说明](./docs/功能完善说明.md) - v2.0 增强版功能详解
- [A2A 官方文档](https://a2a-protocol.org) - A2A 协议规范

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

### v2.0 Enhanced (2026-04-23)

**新增功能：**
- ✅ 错误处理和重试机制（最多 3 次）
- ✅ 流式输出支持
- ✅ 历史记录管理（保存、导出）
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

### 短期（1-2 周）
- [ ] 添加单元测试
- [ ] 添加请求频率限制
- [ ] 优化错误提示
- [ ] 历史记录搜索和导出按钮

### 中期（1 个月）
- [ ] 实现自动编排引擎
- [ ] 工作流可视化
- [ ] 自定义场景编排
- [ ] 引入 Redis 缓存

### 长期（3 个月）
- [ ] 多租户支持
- [ ] Agent 市场
- [ ] 分布式编排
- [ ] 企业级功能

---

## 🤝 贡献

欢迎贡献代码、报告问题、提出建议！

### 如何贡献

1. Fork 本项目
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 开启 Pull Request

---

## 📄 许可证

本项目采用 MIT 许可证 - 详见 [LICENSE](LICENSE) 文件

---

## 🙏 致谢

- [A2A Protocol](https://a2a-protocol.org) - Agent 间通信标准
- [Anthropic](https://www.anthropic.com) - Claude API
- [智谱 AI](https://open.bigmodel.cn) - GLM API
- [Flask](https://flask.palletsprojects.com/) - Web 框架

---

## 📞 联系方式

- **项目路径：** D:\trae_Dproject3\a2a-agents
- **Gitee 仓库：** http://172.31.45.252:3001/tangzean/a2a
- **问题反馈：** 通过 Issues 提交
- **技术交流：** 欢迎讨论 A2A 协议和多 Agent 系统

---

<div align="center">

**⭐ 如果这个项目对你有帮助，请给个 Star！**

Made with ❤️ by AI Architect Team

</div>

---

## ✨ 功能特性

### 🤖 双 Agent 系统

| Agent | 模型 | 特长 | 端口 |
|-------|------|------|------|
| **Claude Agent** | claude-opus-4-6 | 高级分析、推理、总结 | 10000 |
| **GLM Agent** | glm-5.1 | 中文理解、内容生成、知识问答 | 10001 |

### 🎯 9 种协作场景

1. **📋 任务委派** - Claude 分析 → GLM 执行 → Claude 总结
2. **💬 多轮对话** - Claude 引入 → GLM 补充 → Claude 综合
3. **📊 信息检索+总结** - GLM 生成 → Claude 分析
4. **🔍 代码审查** - Claude 审查 → GLM 优化 → Claude 报告
5. **🌐 翻译与润色** - GLM 翻译 → Claude 润色 → GLM 校对
6. **💡 头脑风暴** - 双 Agent 提出创意 → Claude 评估
7. **⚔️ 辩论对抗** - Claude 正方 vs GLM 反方 → 多轮辩论
8. **📖 故事接龙** - 双 Agent 接力创作完整故事
9. **🔧 问题解决** - 分析 → 方案 → 评估 → 优化

### 🛡️ 核心功能

- ✅ **错误处理** - 智能错误分类、自动重试（最多 3 次）
- ✅ **流式输出** - 支持实时响应（部分场景）
- ✅ **历史记录** - 自动保存对话、支持导出 Markdown/JSON
- ✅ **健康检查** - Agent 状态监控
- ✅ **连接池管理** - 统一管理多个 Agent
- ✅ **美观界面** - 渐变色设计、动画效果、响应式布局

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

**依赖列表：**
```
a2a-sdk==1.0.1
protobuf==5.29.6
httpx==0.28.1
uvicorn==0.44.0
starlette
gradio==6.13.0
python-dotenv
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

# Agent 端口
CLAUDE_AGENT_PORT=10000
GLM_AGENT_PORT=10001
```

### 启动系统

**方式一：一键启动（推荐）**

```bash
python run.py web
```

**方式二：分步启动**

```bash
# 终端1: Claude Agent
cd agents/claude_agent
python __main__.py

# 终端2: GLM Agent
cd agents/glm_agent
python __main__.py

# 终端3: Web UI（增强版）
python web_ui_enhanced.py
```

### 访问界面

打开浏览器访问：**http://127.0.0.1:7860**

---

## 📚 使用指南

### 基础对话

1. 点击左侧菜单 **"💬 Claude 对话"** 或 **"💬 GLM-5.1 对话"**
2. 在输入框输入消息
3. 点击 **"发送"** 按钮
4. 查看 Agent 响应

### 协作场景

#### 任务委派

1. 点击 **"📋 任务委派"**
2. 输入任务描述，例如：
   ```
   分析人工智能在 2025 年的三大重要突破
   ```
3. 点击 **"🚀 发送"**
4. 观察协作过程：
   - 左侧：用户与 Claude 的对话
   - 右侧：Claude 与 GLM 的通信过程

#### 合作模式

1. 点击 **"🤝 合作模式"**
2. 输入讨论话题，例如：
   ```
   量子计算与 AI 的结合
   ```
3. 点击 **"🚀 开始讨论"**
4. 观察三轮协作：
   - Round 1: Claude 发表观点
   - Round 2: GLM 补充观点
   - Round 3: Claude 综合总结

### 查看历史记录

1. 点击 **"📚 历史记录"**
2. 浏览所有对话会话
3. 点击 **"查看详情"** 查看完整对话

---

## 🔧 高级功能

### 使用 Agent 调用器

```python
from utils import AgentCaller

# 创建调用器
caller = AgentCaller(
    base_url="http://127.0.0.1:10000",
    timeout=300.0,
    max_retries=3
)

# 调用 Agent
result = await caller.call("你好")

if result.success:
    print(result.content)
    print(f"耗时: {result.elapsed_time:.2f}秒")
else:
    print(f"错误: {result.error}")
    print(f"重试次数: {result.retry_count}")
```

### 管理历史记录

```python
from utils import HistoryManager

manager = HistoryManager(storage_dir="history")

# 创建会话
session = manager.create_session("我的对话")

# 添加消息
manager.add_message(session, "user", "你好")
manager.add_message(session, "claude", "你好！")

# 保存会话
manager.save_session(session)

# 导出为 Markdown
markdown = manager.export_session_markdown(session)
with open("chat.md", "w", encoding="utf-8") as f:
    f.write(markdown)
```

### 自定义场景

```python
from utils.scenarios import ScenarioManager

manager = ScenarioManager(call_agent_func=your_call_function)

# 执行代码审查
async for role, content in manager.scene_code_review(code):
    print(f"[{role}] {content}")
```

---

## 📁 项目结构

```
D:\trae_Dproject3\a2a-agents\
├── agents/                          # Agent 实现
│   ├── claude_agent/
│   │   ├── __main__.py              # Claude Agent 服务端
│   │   └── agent_executor.py       # Claude API 调用
│   ├── glm_agent/
│   │   ├── __main__.py              # GLM Agent 服务端
│   │   └── agent_executor.py       # GLM API 调用
│   └── proto_compat.py              # Protobuf 兼容性补丁
├── utils/                           # 工具模块
│   ├── agent_caller.py              # Agent 调用器（错误处理+重试）
│   ├── history_manager.py           # 历史记录管理器
│   └── scenarios.py                 # 场景管理器（9个场景）
├── hosts/                           # 手动编排脚本
│   └── host_client.py               # 终端交互脚本
├── history/                         # 历史记录存储（自动创建）
├── web_ui.py                        # 原版 Web UI
├── web_ui_enhanced.py               # 增强版 Web UI ⭐
├── run.py                           # 一键启动脚本
├── .env                             # 环境配置
├── A2A自动编排技术方案.md           # 自动编排技术方案
├── A2A_调研与测试报告.md            # 调研报告
├── 功能完善说明.md                  # 功能完善说明
└── README.md                        # 本文件
```

---

## 📖 文档

- [A2A 自动编排技术方案](./A2A自动编排技术方案.md) - 未来自动编排的技术设计
- [A2A 调研与测试报告](./A2A_调研与测试报告.md) - 协议调研和测试结果
- [功能完善说明](./功能完善说明.md) - v2.0 增强版功能详解
- [A2A 官方文档](https://a2a-protocol.org) - A2A 协议规范

---

## 🐛 故障排查

### Agent 无法启动

**问题：** `Address already in use`

**解决：**
```bash
# Windows
netstat -ano | findstr :10000
taskkill /PID <PID> /F

# Linux/macOS
lsof -i :10000
kill -9 <PID>
```

### API 调用失败

**问题：** `[Error] 连接错误：无法连接到 Agent`

**检查：**
1. Agent 是否已启动？
2. 端口是否正确？
3. 防火墙是否阻止？

**解决：**
```bash
# 检查 Agent 状态
curl http://127.0.0.1:10000/.well-known/agent-card.json
```

### Protobuf 兼容性错误

**问题：** `AttributeError: 'FieldDescriptor' object has no attribute 'is_repeated'`

**解决：** 已通过 `proto_compat.py` 自动修复，确保在导入 a2a-sdk 前导入此模块。

---

## 🔄 更新日志

### v2.0 Enhanced (2026-04-23)

**新增功能：**
- ✅ 错误处理和重试机制（最多 3 次）
- ✅ 流式输出支持
- ✅ 历史记录管理（保存、导出）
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

### 短期（1-2 周）
- [ ] 完善流式输出展示
- [ ] 添加历史记录搜索和导出按钮
- [ ] Agent 状态实时监控
- [ ] 更多协作场景（场景 10-15）

### 中期（1 个月）
- [ ] 实现自动编排引擎
- [ ] 工作流可视化
- [ ] 自定义场景编排
- [ ] 性能优化和缓存

### 长期（3 个月）
- [ ] 多租户支持
- [ ] Agent 市场
- [ ] 分布式编排
- [ ] 企业级功能

---

## 🤝 贡献

欢迎贡献代码、报告问题、提出建议！

### 如何贡献

1. Fork 本项目
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 开启 Pull Request

---

## 📄 许可证

本项目采用 MIT 许可证 - 详见 [LICENSE](LICENSE) 文件

---

## 🙏 致谢

- [A2A Protocol](https://a2a-protocol.org) - Agent 间通信标准
- [Anthropic](https://www.anthropic.com) - Claude API
- [智谱 AI](https://open.bigmodel.cn) - GLM API
- [Gradio](https://gradio.app) - Web UI 框架

---

## 📞 联系方式

- **项目路径：** D:\trae_Dproject3\a2a-agents
- **问题反馈：** 通过 Issues 提交
- **技术交流：** 欢迎讨论 A2A 协议和多 Agent 系统

---

<div align="center">

**⭐ 如果这个项目对你有帮助，请给个 Star！**

Made with ❤️ by AI Architect Team

</div>
