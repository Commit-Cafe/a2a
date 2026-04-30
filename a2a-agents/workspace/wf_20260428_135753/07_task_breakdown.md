```json
[
  {
    "task_id": "T001",
    "title": "搭建 HTML 基础结构和 Head 配置",
    "description": "创建 todo-app.html 文件，完成 HTML5 文档结构、meta 标签、title、favicon（使用 data URI 的 emoji）。\
\
交付物：\
- <!DOCTYPE html> 声明\
- <html lang=\\"zh-CN\\">\
- <head> 包含 charset、viewport、title、favicon\
- <body> 基础容器结构（.container、#toast-container）\
\
验收标准：\
- 文件可在浏览器中打开\
- favicon 显示为 ✅ emoji\
- 页面标题为「待办事项」",
    "dependencies": [],
    "category": "frontend",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T002",
    "title": "编写 CSS 全局样式和布局系统",
    "description": "在 <style> 标签中实现全局样式、CSS Variables、响应式布局基础。\
\
实现内容：\
- CSS Reset（* { margin: 0; padding: 0; box-sizing: border-box; }）\
- CSS Variables（主题色 #3B82F6、间距、字体栈）\
- body 样式（字体、背景色、行高）\
- .container 样式（max-width: 600px、居中、padding）\
- 响应式媒体查询（@media (max-width: 768px)）\
\
验收标准：\
- 页面在桌面端（≥1024px）和移动端（320-767px）显示正常\
- 字体使用 PingFang SC / Microsoft YaHei 优先",
    "dependencies": ["T001"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T003",
    "title": "实现输入区域 HTML 和样式",
    "description": "创建任务输入区域的 HTML 结构和 CSS 样式。\
\
实现内容：\
- HTML: <div class=\\"input-section\\"> 包含 <input id=\\"todo-input\\">\
- CSS: 输入框样式、focus 状态、placeholder 样式\
- 输入框属性：type=\\"text\\", placeholder=\\"输入任务内容，按回车添加...\\", maxlength=\\"500\\"\
\
验收标准：\
- 输入框宽度 100%，padding 12px\
- focus 时边框变为主题色 #3B82F6\
- 移动端字体大小 ≥ 16px（防止自动缩放）",
    "dependencies": ["T002"],
    "category": "frontend",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T004",
    "title": "实现任务列表区域 HTML 和样式",
    "description": "创建任务列表的 HTML 结构和 CSS 样式，包括空状态。\
\
实现内容：\
- HTML: <div id=\\"stats\\">（统计区域）、<ul id=\\"todo-list\\">（列表容器）\
- CSS: 列表项样式（.todo-item）、hover 效果、边框分隔\
- 空状态样式（.empty-state、.empty-icon、.empty-text、.empty-hint）\
\
验收标准：\
- 列表项 display: flex，垂直居中\
- hover 时背景色变为 #fafafa\
- 空状态居中显示，图标 48px",
    "dependencies": ["T002"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T005",
    "title": "实现自定义 Checkbox 样式",
    "description": "使用 CSS 实现跨平台一致的自定义 checkbox 样式。\
\
实现内容：\
- appearance: none 重置默认样式\
- 自定义边框、圆角、尺寸（20x20px）\
- checked 状态：背景色 #3B82F6，白色 ✓ 图标\
- 使用 ::after 伪元素实现勾选图标\
- transition 动画效果\
\
验收标准：\
- 在 Windows/macOS/iOS/Android 上样式一致\
- 选中时有平滑过渡动画\
- 图标居中显示",
    "dependencies": ["T004"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T006",
    "title": "实现 Toast 提示组件样式",
    "description": "创建 Toast 提示的 HTML 容器和 CSS 样式，包括动画效果。\
\
实现内容：\
- HTML: <div id=\\"toast-container\\">（固定在页面底部）\
- CSS: .toast 样式（背景 #333、白色文字、圆角、阴影）\
- .toast-undo 按钮样式\
- @keyframes slideUp 和 fadeOut 动画\
\
验收标准：\
- Toast 固定在页面底部居中\
- 出现时从下往上滑入（slideUp 动画）\
- 消失时淡出（fadeOut 动画）\
- 撤销按钮背景色 #3B82F6",
    "dependencies": ["T002"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T007",
    "title": "实现底部工具栏 HTML 和样式",
    "description": "创建底部工具栏的 HTML 结构和 CSS 样式。\
\
实现内容：\
- HTML: <div class=\\"footer\\"> 包含 <button id=\\"export-btn\\"> 和提示文案\
- CSS: 按钮样式、hover 效果、文案样式（灰色小字）\
- 按钮文字：「导出数据」\
- 提示文案：「数据仅保存在您的浏览器中」\
\
验收标准：\
- 按钮背景色 #3B82F6，hover 时变为 #2563EB\
- 提示文案字号 14px，颜色 #999\
- 整体居中对齐",
    "dependencies": ["T002"],
    "category": "frontend",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T008",
    "title": "实现全局状态和工具函数",
    "description": "在 <script> 标签中实现全局状态对象和工具函数模块。\
\
实现内容：\
```javascript\
const state = {\
  todos: [],\
  todayCompletedCount: 0,\
  lastResetDate: null\
};\
\
const utils = {\
  generateId: () => `${Date.now()}-${Math.random().toString(36).slice(2)}`,\
  formatDate: (timestamp) => { /* YYYY年MM月DD日 */ },\
  isToday: (dateString) => { /* 判断是否今天 */ }\
};\
```\
\
验收标准：\
- generateId() 生成唯一 ID\
- formatDate() 返回中文日期格式\
- isToday() 正确判断日期",
    "dependencies": ["T001"],
    "category": "frontend",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T009",
    "title": "实现 LocalStorage 存储模块",
    "description": "实现 storage 模块，包含初始化、加载、保存功能，带异常处理。\
\
实现内容：\
```javascript\
const storage = {\
  isAvailable: false,\
  init() { /* 检测 LocalStorage 可用性 */ },\
  load() { /* 从 LocalStorage 加载数据到 state */ },\
  save() { /* 保存 state 到 LocalStorage */ }\
};\
```\
\
关键点：\
- init() 使用 try-catch 检测可用性\
- load() 处理 JSON.parse 异常\
- save() 处理存储满的异常\
- 跨天重置 todayCompletedCount\
\
验收标准：\
- 隐私模式下不报错，显示友好提示\
- 存储满时显示错误提示\
- 跨天后计数自动重置",
    "dependencies": ["T008"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T010",
    "title": "实现添加待办功能（含中文输入法兼容）",
    "description": "实现 addTodo() 函数和 setupInputHandler() 函数，处理中文输入法兼容。\
\
实现内容：\
```javascript\
function addTodo(content) {\
  // 验证内容（非空、长度 ≤ 500）\
  // 创建 todo 对象（id, content, completed, createdAt, completedAt）\
  // 添加到 state.todos 开头\
  // 调用 storage.save()\
  // 调用 render()\
  // 清空输入框并保持聚焦\
}\
\
function setupInputHandler() {\
  // 监听 compositionstart/compositionend\
  // 使用 setTimeout(0) 延迟重置 isComposing\
  // 监听 keydown Enter，检查 isComposing\
}\
```\
\
验收标准：\
- 空内容不能提交，显示 Toast 提示\
- 超过 500 字符显示提示\
- 中文输入法组合中按回车不提交\
- 提交后输入框清空并保持聚焦",
    "dependencies": ["T009"],
    "category": "frontend",
    "estimated_complexity": "high"
  },
  {
    "task_id": "T011",
    "title": "实现渲染函数和空状态",
    "description": "实现 render()、createTodoElement()、renderEmptyState() 函数。\
\
实现内容：\
```javascript\
function render() {\
  // 分离未完成和已完成任务\
  // 清空列表\
  // 如果为空，调用 renderEmptyState()\
  // 使用 DocumentFragment 批量插入\
  // 调用 updateStats() 和 updateTitle()\
}\
\
function createTodoElement(todo) {\
  // 使用 createElement 创建 li、checkbox、span、button\
  // 绑定事件（checkbox change、span dblclick、button click）\
  // 返回 li 元素\
}\
\
function renderEmptyState(container) {\
  // 创建空状态 div（使用 innerHTML，添加注释说明）\
  // 显示图标 ✨、文案、提示\
}\
```\
\
验收标准：\
- 未完成任务在上方，已完成任务在下方\
- 空状态居中显示，文案友好\
- 所有 DOM 操作使用 createElement + textContent（除空状态）",
    "dependencies": ["T010"],
    "category": "frontend",
    "estimated_complexity": "high"
  },
  {
    "task_id": "T012",
    "title": "实现标记完成/取消完成功能",
    "description": "实现 toggleTodo() 函数，处理任务完成状态切换。\
\
实现内容：\
```javascript\
function toggleTodo(id) {\
  // 查找 todo\
  // 切换 completed 状态\
  // 更新 completedAt 时间戳\
  // 更新 todayCompletedCount\
  // 调用 storage.save()\
  // 调用 render()\
}\
```\
\
验收标准：\
- 点击 checkbox 切换状态\
- 已完成任务文字有删除线\
- 已完成任务自动移到列表底部\
- todayCompletedCount 正确更新",
    "dependencies": ["T011"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T013",
    "title": "实现删除待办功能（含撤销）",
    "description": "实现 deleteTodo() 函数和 showToast() 函数，支持撤销删除。\
\
实现内容：\
```javascript\
function deleteTodo(id) {\
  // 查找并删除 todo\
  // 如果是已完成任务，减少 todayCompletedCount\
  // 调用 storage.save()\
  // 调用 render()\
  // 调用 showToast() 显示撤销提示\
}\
\
function showToast(message, undoCallback) {\
  // 使用 createElement 创建 toast 元素\
  // 如果有 undoCallback，创建撤销按钮\
  // 3 秒后自动消失（带淡出动画）\
}\
```\
\
验收标准：\
- 删除后任务消失\
- 显示「已删除」Toast，带撤销按钮\
- 3 秒内点击撤销可恢复\
- 3 秒后 Toast 自动消失\
- 所有 DOM 操作使用 createElement",
    "dependencies": ["T012"],
    "category": "frontend",
    "estimated_complexity": "high"
  },
  {
    "task_id": "T014",
    "title": "实现编辑待办功能（防双触发）",
    "description": "实现 editTodo() 和 enterEditMode() 函数，处理双击编辑和防双触发。\
\
实现内容：\
```javascript\
function editTodo(id, newContent) {\
  // 验证内容（非空、长度 ≤ 500）\
  // 更新 todo.content\
  // 调用 storage.save()\
  // 调用 render()\
  // 显示「修改成功」Toast\
}\
\
function enterEditMode(li, todo) {\
  // 替换 span 为 input\
  // 聚焦并选中文字\
  // 使用 editSaved 标志位防双触发\
  // 监听 Enter 保存、ESC 取消、blur 保存\
}\
```\
\
验收标准：\
- 双击任务文字进入编辑模式\
- 编辑框自动聚焦并选中文字\
- Enter 保存，ESC 取消\
- 不会因为 Enter + blur 触发两次保存\
- 空内容或超长内容显示提示",
    "dependencies": ["T013"],
    "category": "frontend",
    "estimated_complexity": "high"
  },
  {
    "task_id": "T015",
    "title": "实现今日完成计数和跨天重置",
    "description": "实现 updateStats() 和 updateTitle() 函数，处理统计显示和跨天重置。\
\
实现内容：\
```javascript\
function updateStats() {\
  // 检查跨天重置（每次调用都检查）\
  // 如果 todayCompletedCount > 0，显示统计\
  // 否则隐藏统计区域\
}\
\
function updateTitle() {\
  // 计算未完成任务数量\
  // 更新 document.title（如「待办 (3)」）\
}\
```\
\
验收标准：\
- 完成任务时显示「今天已完成 X 项 🎉」\
- 跨天后计数自动重置为 0\
- 页面标题显示未完成数量\
- 长时间挂起页面也能正确重置",
    "dependencies": ["T012"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T016",
    "title": "实现导出数据功能",
    "description": "实现 exportData() 函数，支持导出 JSON 文件。\
\
实现内容：\
```javascript\
function exportData() {\
  // 将 state.todos 转为 JSON 字符串（格式化）\
  // 创建 Blob 对象\
  // 创建下载链接（使用 URL.createObjectURL）\
  // 触发下载（文件名包含日期）\
  // 释放 URL 对象\
  // 显示「数据已导出」Toast\
}\
```\
\
验收标准：\
- 点击「导出数据」按钮下载 JSON 文件\
- 文件名格式：todos-YYYY-MM-DD.json\
- JSON 格式正确，可被解析\
- 导出后显示成功提示",
    "dependencies": ["T013"],
    "category": "frontend",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T017",
    "title": "实现初始化函数和事件绑定",
    "description": "实现 init() 函数，完成应用初始化和事件绑定。\
\
实现内容：\
```javascript\
function init() {\
  storage.init();\
  storage.load();\
  render();\
  setupInputHandler();\
  document.getElementById('export-btn').addEventListener('click', exportData);\
  document.getElementById('todo-input').focus();\
}\
\
document.addEventListener('DOMContentLoaded', init);\
```\
\
验收标准：\
- 页面加载后自动初始化\
- 输入框自动聚焦\
- 从 LocalStorage 加载数据\
- 所有事件正确绑定",
    "dependencies": ["T016"],
    "category": "frontend",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T018",
    "title": "实现 CSS 动画效果",
    "description": "为任务完成、删除、Toast 等交互添加 CSS 动画效果。\
\
实现内容：\
- 复选框选中动画（transition）\
- 删除线渐变动画（transition）\
- 任务移动到底部的过渡效果（可选，使用 CSS transition）\
- Toast 滑入/淡出动画（@keyframes slideUp、fadeOut）\
\
验收标准：\
- 所有动画流畅，帧率 ≥ 60 FPS\
- 动画时长合理（0.2-0.3s）\
- 使用 CSS Animations 而非 JS 动画",
    "dependencies": ["T017"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T019",
    "title": "P0 功能集成测试",
    "description": "对所有 P0 功能进行集成测试，确保核心流程正常。\
\
测试内容：\
- 添加待办（空内容、正常内容、超长内容、中文输入法）\
- 展示列表（空状态、有数据、未完成/已完成分离）\
- 标记完成（切换状态、自动排序、计数更新）\
- 删除待办（删除、撤销、计数更新）\
- 数据持久化（刷新页面、关闭浏览器）\
- 中文输入法兼容（搜狗、微软拼音、QQ 拼音）\
\
验收标准：\
- 所有 P0 验收标准通过\
- 无控制台报错\
- 数据正确保存和加载",
    "dependencies": ["T018"],
    "category": "test",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T020",
    "title": "跨浏览器兼容性测试",
    "description": "在多个浏览器和设备上测试应用兼容性。\
\
测试环境：\
- Chrome 90+ (Windows/macOS)\
- Edge 90+ (Windows)\
- Safari 14+ (macOS/iOS)\
- Firefox 88+ (Windows/macOS)\
- 移动端浏览器（iOS Safari、Android Chrome）\
\
测试内容：\
- 页面布局和样式\
- 所有功能正常运行\
- 自定义 checkbox 样式一致\
- 中文输入法兼容\
- 响应式布局\
\
验收标准：\
- 所有目标浏览器测试通过\
- 移动端触摸操作流畅\
- 无明显样式差异",
    "dependencies": ["T019"],
    "category": "test",
    "estimated_complexity": "high"
  },
  {
    "task_id": "T021",
    "title": "性能优化和测试",
    "description": "优化应用性能，确保满足性能指标。\
\
优化内容：\
- 使用 DocumentFragment 批量插入 DOM\
- 使用 CSS Animations 而非 JS 动画\
- 避免不必要的 render() 调用\
- 优化事件监听（使用事件委托，如适用）\
\
性能测试：\
- 页面加载时间（目标 < 1s）\
- 添加任务响应时间（目标 < 300ms）\
- 删除任务响应时间（目标 < 300ms）\
- 标记完成响应时间（目标 < 300ms）\
- 1000 条任务的渲染性能\
\
验收标准：\
- 所有性能指标达标\
- Chrome DevTools Performance 分析无明显瓶颈",
    "dependencies": ["T020"],
    "category": "test",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T022",
    "title": "代码审查和注释补充",
    "description": "对代码进行审查，补充注释，确保代码质量。\
\
审查内容：\
- 代码结构清晰，模块边界明确\
- 函数单一职责，长度 ≤ 50 行\
- 变量命名语义化\
- 补充关键逻辑的注释\
- 删除调试代码和 console.log\
\
注释要求：\
- 每个模块有分隔注释（如 // ========== 全局状态 ==========）\
- 复杂逻辑有行内注释\
- 关键函数有 JSDoc 注释（可选）\
- 注释覆盖率 ≥ 20%\
\
验收标准：\
- 代码通过 ESLint 检查（如有）\
- 注释清晰易懂\
- 无冗余代码",
    "dependencies": ["T021"],
    "category": "frontend",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T023",
    "title": "编写 README 文档",
    "description": "编写 README.md 文档，说明应用使用方法和技术细节。\
\
文档内容：\
- 项目简介\
- 功能列表\
- 使用方法（打开 HTML 文件即可）\
- 浏览器兼容性\
- 数据存储说明（LocalStorage）\
- 技术栈\
- 文件结构\
- 已知限制\
- 后续计划（可选）\
\
验收标准：\
- 文档结构清晰\
- 使用说明完整\
- Markdown 格式正确",
    "dependencies": ["T022"],
    "category": "docs",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T024",
    "title": "最终验收和交付",
    "description": "进行最终验收，确保所有交付物完整。\
\
验收内容：\
- todo-app.html 文件完整，大小 < 100 KB\
- README.md 文档完整\
- 所有 P0 和 P1 功能正常\
- 所有已知 bug 已修复\
- 浏览器兼容性测试通过\
- 性能测试通过\
\
交付清单：\
- [x] todo-app.html（单文件，~12 KB）\
- [x] README.md（使用说明）\
- [x] 浏览器兼容性测试报告（可选）\
- [x] 性能测试报告（可选）\
\
验收标准：\
- 所有验收标准通过\
- 可直接交付给用户使用",
    "dependencies": ["T023"],
    "category": "test",
    "estimated_complexity": "low"
  }
]
```