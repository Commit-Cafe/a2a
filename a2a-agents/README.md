# A2A Multi-Agent System

<div align="center">

![Version](https://img.shields.io/badge/version-0.2.3-blue)
![Python](https://img.shields.io/badge/python-3.12-green)
![License](https://img.shields.io/badge/license-MIT-orange)

**基于 A2A 协议的多 Agent 协作系统**

</div>

---

## 📖 项目简介

A2A Multi-Agent System 是一个基于 [A2A 协议](https://a2a-protocol.org) 构建的多 Agent 协作系统，实现了 Claude Opus 4.6 和 GLM-5.1 两个 AI Agent 的智能协作。

**核心特性：**
- ✅ 标准化的 Agent 间通信（A2A 协议）
- ✅ 双 Agent 独立对话窗口
- ✅ 协作空间支持多轮讨论
- ✅ 流式输出，实时响应
- ✅ 智能任务委派
- ✅ 简洁的 Web 界面

---

## ✨ 功能特性

### 🤖 双 Agent 系统

| Agent | 模型 | 特长 | 端口 |
|-------|------|------|------|
| **Claude Agent** | claude-opus-4-6 | 高级分析、推理、总结 | 10000 |
| **GLM Agent** | glm-5.1 | 中文理解、内容生成、知识问答 | 10001 |

### 🎯 三大功能模块

#### 1. Claude 对话窗口
- 与 Claude 直接对话
- 支持流式输出
- 可以说"让 GLM 去..."触发任务委派

#### 2. GLM-5.1 对话窗口
- 与 GLM 直接对话
- 支持流式输出
- 可以说"让 Claude 去..."触发任务委派

#### 3. 协作空间
- 双 Agent 多轮讨论
- 智能轮次识别（最多 20 轮）
- 适合辩论、头脑风暴等场景
- 最后一轮自动总结

### 🛠️ 工具集成

- **天气查询** - 查询指定城市天气
- **GitHub 热点** - 获取 GitHub Trending 项目
- **网页搜索** - DuckDuckGo 搜索
- **代码执行** - 安全沙箱执行 Python 代码（5秒超时）

### 🛡️ 安全特性

- 代码执行沙箱（禁止文件/网络/系统操作）
- 5秒超时限制
- 输出行数限制（100行）
- AST 语法检查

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
│   └── scenarios.py                 # 场景管理器
├── templates/                       # 前端模板
│   └── index.html                   # Web UI（三窗口架构）
├── docs/                            # 文档目录
│   ├── A2A_调研与测试报告.md
│   ├── A2A自动编排技术方案.md
│   ├── claude-code-review-final.md  # 完整 Code Review 报告
│   ├── 任务完成报告.md
│   └── 功能完善说明.md
├── history/                         # 历史记录存储（自动创建）
├── app.py                           # Flask 主应用
├── .env                             # 环境配置
├── .env.example                     # 环境配置示例
├── requirements.txt                 # Python 依赖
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
