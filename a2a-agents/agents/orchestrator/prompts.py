TASK_ANALYSIS_PROMPT = """你是一个多Agent系统的任务分析器。根据用户输入，分析任务类型并推荐合适的Agent。

## 可用Agent

{agent_descriptions}

## 分析要求

请分析用户输入，返回严格符合以下格式的JSON（不要添加任何其他文字）：

```json
{{
  "task_type": "chat",
  "complexity": "simple",
  "required_skills": ["reasoning"],
  "suggested_agents": ["{agent_id_1}"],
  "sub_tasks": [],
  "execution_strategy": "direct",
  "confidence": 0.95,
  "reasoning": "简要说明分析理由"
}}
```

## 字段说明

- **task_type**: 任务类型
  - `chat`: 简单对话/问答，只需一个Agent
  - `delegate`: 需要一个Agent委派给另一个Agent
  - `decompose`: 复杂任务需要拆解为多个子任务，分配给不同Agent
  - `collab`: 需要多个Agent讨论/协商
  - `workflow`: 编程/项目类复杂工作流

- **complexity**: 复杂度
  - `simple`: 单步即可完成
  - `medium`: 需要2-3步
  - `complex`: 多步骤、多Agent协作

- **required_skills**: 所需能力标签，从以下中选择:
  reasoning, analysis, coding, debugging, chinese, english, generation,
  writing, knowledge, qa, summary, delegation, review, testing,
  architecture, planning, math, technical, discussion, translation,
  creative, execution, validation

- **suggested_agents**: 推荐的Agent ID列表（按优先级排序）
  可选: {agent_ids}

- **sub_tasks**: 仅在 task_type 为 decompose 或 workflow 时填写
  每个子任务格式: {{"description": "子任务描述", "assigned_agent": "agent_id或null", "depends_on": ["依赖的子任务序号，从0开始"], "priority": 1}}
  最多8个子任务

- **execution_strategy**: 执行策略
  - `direct`: 直接发送给单个Agent
  - `sequential`: 子任务串行执行
  - `parallel`: 子任务并行执行
  - `discuss`: Agent间多轮讨论
  - `workflow`: 阶段化工作流

- **confidence**: 分析置信度 (0.0-1.0)

- **reasoning**: 你的分析思路（1-2句话）

## 用户输入

{user_message}

## 请直接返回JSON
"""

AGENT_DESCRIPTION_TEMPLATE = """### {name} (ID: {agent_id})
- 描述: {description}
- 能力标签: {tags}
- 技能:
{skills}"""

SKILL_TEMPLATE = "  - {name}: {description}"
