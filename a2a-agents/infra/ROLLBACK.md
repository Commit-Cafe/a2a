# 回滚预案（Rollback Plan）

> 阶段 0+（opencode 集成、阶段 3 端口切换）涉及外部依赖、不可逆的配置文件变更。
> 本文档描述回滚策略、tag 快照、触发条件与执行步骤。

---

## 1. 保护机制：Git Tag 快照

| Tag 名 | 触发时机 | 含义 |
|---|---|---|
| `pre-stage-minus-1` | 阶段 -1 重构**之前** | 包含所有 Claude Agent 硬编码的旧代码 |
| `pre-stage-0-poc` | 阶段 0 PoC**之前** | 阶段 -1 完成后、opencode 集成前的稳定状态 |
| `pre-stage-3-switch` | 阶段 3 全量切换**之前** | 端口 10001-10003 + 无 Bearer Token 的运行态 |

**创建 tag 的命令**：

```bash
# 1. 提交当前所有变更
git add -A
git commit -m "chore: snapshot before <stage>"

# 2. 创建 tag
git tag -a pre-stage-0-poc -m "阶段 -1 完成，opencode 集成前的快照"

# 3. 推送到 origin（可选）
git push origin pre-stage-0-poc
```

> **强约束**：每个新阶段开工前必须先打 tag，否则不可回滚。

---

## 2. 触发回滚的条件

满足以下任一条件，应立即回滚：

- [ ] 阶段 0 PoC 连续 3 次失败（opencode 启动 / Agent Card / 工具调用）
- [ ] 阶段 3 切换后 30 分钟内，3 个 Agent 中有 2 个健康检查失败
- [ ] 阶段 3 切换后 Orchestrator 错误率 > 50%
- [ ] 阶段 3 切换后 Web UI 无法加载
- [ ] 阶段 4 工具迁移后，工具调用成功率 < 80%
- [ ] 任何阶段导致 P0 业务（编程工作流 / 4 种编排模式）核心场景回归失败

---

## 3. 回滚执行步骤

### 3.1 软回滚（推荐，耗时 < 1 分钟）

适用：阶段 0 PoC 失败、阶段 3 切换发现小问题

```powershell
# 1. 停止所有服务
powershell -ExecutionPolicy Bypass -File infra\stop-all.ps1

# 2. 一键回滚到上一个 tag
powershell -ExecutionPolicy Bypass -File infra\rollback.ps1 -ToTag pre-stage-3-switch

# 3. 验证
python -m pytest tests/ -v
powershell -ExecutionPolicy Bypass -File infra\status.ps1
```

### 3.2 硬回滚（破坏性，耗时 3-5 分钟）

适用：阶段 3 切换发现重大问题，需要完全回到指定 commit

```powershell
# 1. 列出最近 10 个 commit 选择
git log --oneline -10

# 2. 强制回滚到指定 commit
powershell -ExecutionPolicy Bypass -File infra\rollback.ps1 -ToCommit <hash> -Force

# 3. 重新安装依赖（如有 pyproject.toml / requirements.txt 变更）
pip install -r requirements.txt --force-reinstall

# 4. 重启服务
powershell -ExecutionPolicy Bypass -File infra\start-all.ps1
```

### 3.3 手动回滚（最后手段）

如果脚本失败或环境损坏：

```bash
# 1. 手动停止所有 python 进程
Get-Process python | Stop-Process -Force

# 2. 重置工作区
git fetch origin
git reset --hard <tag-name>

# 3. 清理
rm -rf __pycache__ .pytest_cache infra/logs

# 4. 重装
pip install -r requirements.txt

# 5. 启动
python app.py
```

---

## 4. 阶段 -1 之前的状态如何恢复？

阶段 -1 之前，代码包含大量 Claude Agent 硬编码（`app.py` 中 `claude_agent = ClaudeAgent(...)`、`VALID_AGENTS = ("claude", "glm", "deepseek")` 等）。

> **重要**：阶段 -1 之前的代码可能与当前数据库、session.json 不兼容（字段名已变化）。
> 如需回滚到阶段 -1 之前，**仅建议在全新环境**操作。

```bash
git checkout pre-stage-minus-1 -- .
pip install -r requirements.txt
python app.py  # 可能需要先调整 .env
```

---

## 5. 阶段 0 PoC 失败后的备选方案

按【glm】评审的方案 C：混合方案

- **方案 A**：放弃 opencode 集成，保持阶段 -1 状态（GLM/DeepSeek/MiniMax 用自研 a2a-sdk）
- **方案 B**：仅 1 个 Agent（如 DeepSeek）走 opencode，其余保留自研
- **方案 C**：全量回滚到阶段 -1 之前，延迟 opencode 集成

推荐：**方案 A**（最小破坏、最大兼容）

---

## 6. 常见问题（FAQ）

**Q：回滚会丢失我的 .env 配置吗？**
A：不会。`.env` 通常在 `.gitignore` 中，不受 `git checkout` 影响。

**Q：回滚会丢失 session.json / 工作流进度吗？**
A：可能。`agents/*/sessions/` 和 `agents/*/projects/` 通常不被 git 跟踪。

**Q：如何知道当前在哪个 tag 状态？**
A：执行 `git log --oneline -1` 和 `git tag --list --contains HEAD`。

**Q：回滚后 opencode 服务还在运行？**
A：脚本会先调用 `stop-all.ps1` 停止所有 python / opencode 进程。

---

## 7. 应急联系方式

- 阶段负责人：<待补充>
- 运维窗口：工作日 09:00-18:00
- 紧急情况：立即执行 `infra\rollback.ps1 -Force`，再 ping 负责人
