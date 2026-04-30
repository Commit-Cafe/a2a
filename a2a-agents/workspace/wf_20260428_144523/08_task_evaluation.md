```json
{
  "task_id": "T001",
  "task_name": "项目初始化",
  "original_complexity": "medium",
  "adjusted_complexity": "low",
  "adjustment_reason": "零依赖单文件项目，无构建工具链，本质是创建一个HTML文件并写好骨架代码",

  "estimated_hours": {
    "breakdown": [
      { "item": "HTML文件骨架（Canvas、分数显示、游戏结束界面、重启按钮、meta、favicon）", "hours": 0.5 },
      { "item": "CSS完整样式（暗色背景、Canvas居中、游戏结束遮罩、飘字动画、抖动动画、移动端适配、禁止选中）", "hours": 0.8 },
      { "item": "JS核心框架（state对象、游戏循环rAF+累计时间、Canvas初始化+响应式、方向队列）", "hours": 1.0 },
      { "item": "代码审查（Claude）", "hours": 0.2 }
    ],
    "total_hours": 2.5,
    "note": "贪吃蛇比待办应用多一个渲染循环和Canvas初始化，骨架代码略复杂"
  },

  "priority": "P0",
  "priority_reason": "所有游戏逻辑（蛇移动、食物、碰撞、分数）都依赖Canvas初始化和游戏循环框架",
  "execution_order": 1,

  "subtasks": [
    {
      "id": "T001-1",
      "name": "创建HTML文件结构和DOM骨架",
      "hours": 0.5,
      "assignee": "GLM",
      "reason": "GLM负责业务实现，DOM结构直接影响后续交互逻辑"
    },
    {
      "id": "T001-2",
      "name": "编写完整CSS样式（暗色主题、Canvas样式、动画、移动端）",
      "hours": 0.8,
      "assignee": "GLM",
      "reason": "暗色游戏主题、移动端禁止滚动等属于中文用户体验范畴"
    },
    {
      "id": "T001-3",
      "name": "编写JS核心框架（state、游戏循环、Canvas初始化、方向队列、输入处理骨架）",
      "hours": 1.0,
      "assignee": "GLM",
      "reason": "GLM主责实现，游戏循环和输入队列是整个游戏的基础设施"
    },
    {
      "id": "T001-4",
      "name": "代码审查：游戏循环正确性、Canvas初始化边界、输入队列安全性",
      "hours": 0.2,
      "assignee": "Claude",
      "reason": "Claude擅长审查架构合理性和潜在bug（如rAF时序、Canvas尺寸边界）"
    }
  ],

  "responsibility": {
    "primary_implementer": "GLM",
    "primary_reviewer": "Claude",
    "glm_role": "编写完整HTML文件，输出可直接在浏览器运行的snake-game.html",
    "claude_role": "审查游戏循环实现（rAF+累计时间）、Canvas响应式边界处理、方向队列防穿身逻辑",
    "collaboration_pattern": "GLM直接输出完整文件 → Claude审查核心逻辑 → 如有问题GLM修正"
  },

  "risks": [
    {
      "risk": "Canvas尺寸在极端屏幕下计算出0列或0行",
      "mitigation": "cols和rows设置最小值为5，避免除零或无法渲染"
    },
    {
      "risk": "蛇的初始位置在随机地图尺寸下可能越界",
      "mitigation": "init时根据实际cols/rows计算安全的初始位置，不硬编码{x:5,y:5}"
    },
    {
      "risk": "移动端禁止touchmove导致页面其他区域也无法滚动",
      "mitigation": "仅在Canvas元素上禁止touchmove，不影响页面其他区域"
    }
  ],

  "done_criteria": [
    "浏览器打开文件可看到Canvas画布和分数显示区域",
    "Canvas尺寸自适应屏幕，移动端和桌面端均正常显示",
    "按方向键或触摸滑动可在控制台看到方向变化日志",
    "游戏循环可启动和停止，无报错",
    "移动端触摸时页面不滚动",
    "浏览器F12控制台无JS报错",
    "文件大小 < 50KB"
  ]
}
```

### 核心结论

| 维度 | 结论 |
|------|------|
| **工时** | 2.5 小时（GLM写 2.3h + Claude审查 0.2h） |
| **优先级** | **P0** — 游戏的一切基础设施 |
| **执行顺序** | 第 1 个任务 |
| **主力** | GLM（编写全部代码） |
| **审查** | Claude（游戏循环 + Canvas边界） |

**和待办应用的关键区别**：贪吃蛇的 T001 需要在骨架阶段就解决两个待办应用没有的问题——**游戏循环时序**和**Canvas响应式尺寸**。这两个处理不好，后续所有功能都会出问题。所以 Claude 的审查重点应该是这俩，而不是CSS样式或DOM结构。