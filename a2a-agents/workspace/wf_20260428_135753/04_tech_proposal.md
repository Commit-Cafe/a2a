# 在线待办事项应用 - 技术方案设计

基于 PRD 的约束条件（纯前端、单文件、零依赖、< 100KB），我提出以下 3 个候选技术方案：

---

## 方案一：原生 HTML/CSS/JS 单文件方案 ⭐ **推荐**

### 技术栈

| 层级 | 技术选型 | 说明 |
|------|---------|------|
| **HTML** | HTML5 语义化标签 | `<header>`, `<main>`, `<section>`, `<article>` |
| **CSS** | 原生 CSS3 | Flexbox + Grid 布局，CSS Variables，CSS Animations |
| **JavaScript** | ES6+ 原生 JS | 模块化函数设计，无任何外部库 |
| **数据存储** | LocalStorage API | 原生浏览器 API |
| **构建工具** | 无 | 直接编写，无需编译 |
| **文件结构** | 单 HTML 文件 | 内联 `<style>` 和 `<script>` |

### 架构模式

```
┌─────────────────────────────────────────┐
│         todo-app.html (单文件)           │
├─────────────────────────────────────────┤
│  <style>                                │
│    • CSS Variables (主题色、间距)        │
│    • BEM 命名规范                        │
│    • 响应式媒体查询                      │
│    • 动画关键帧                          │
│  </style>                               │
├─────────────────────────────────────────┤
│  <body>                                 │
│    • 输入区域 (header)                   │
│    • 统计区域 (今日完成计数)             │
│    • 任务列表 (main)                     │
│    • 空状态引导                          │
│    • Toast 提示容器                      │
│    • 底部工具栏 (导出/提示)              │
│  </body>                                │
├─────────────────────────────────────────┤
│  <script>                               │
│    ┌─────────────────────────────────┐ │
│    │ 数据层 (Data Layer)              │ │
│    │  • TodoStore 类                  │ │
│    │  • LocalStorage 封装             │ │
│    │  • 数据模型验证                  │ │
│    └─────────────────────────────────┘ │
│    ┌─────────────────────────────────┐ │
│    │ 业务逻辑层 (Business Logic)      │ │
│    │  • addTodo()                     │ │
│    │  • toggleTodo()                  │ │
│    │  • deleteTodo()                  │ │
│    │  • editTodo()                    │ │
│    │  • exportData()                  │ │
│    └─────────────────────────────────┘ │
│    ┌─────────────────────────────────┐ │
│    │ 视图层 (View Layer)              │ │
│    │  • renderTodos()                 │ │
│    │  • renderEmptyState()            │ │
│    │  • showToast()                   │ │
│    │  • updateStats()                 │ │
│    └─────────────────────────────────┘ │
│    ┌─────────────────────────────────┐ │
│    │ 事件处理层 (Event Handlers)      │ │
│    │  • 输入法兼容处理                │ │
│    │  • 键盘事件监听                  │ │
│    │  • 双击编辑                      │ │
│    │  • 撤销删除                      │ │
│    └─────────────────────────────────┘ │
│  </script>                              │
└─────────────────────────────────────────┘
```

**核心设计模式**：
- **MVC 轻量变体**：数据层、业务逻辑层、视图层分离
- **观察者模式**：数据变化自动触发视图更新
- **单例模式**：TodoStore 全局唯一实例

### 代码组织示例

```javascript
// ========== 数据层 ==========
class TodoStore {
  constructor() {
    this.todos = this.loadFromStorage();
    this.listeners = [];
  }
  
  loadFromStorage() { /* ... */ }
  saveToStorage() { /* ... */ }
  subscribe(callback) { /* ... */ }
  notify() { /* ... */ }
}

// ========== 业务逻辑层 ==========
const TodoService = {
  addTodo(content) { /* ... */ },
  toggleTodo(id) { /* ... */ },
  deleteTodo(id) { /* ... */ },
  editTodo(id, newContent) { /* ... */ }
};

// ========== 视图层 ==========
const TodoView = {
  render() { /* ... */ },
  renderItem(todo) { /* ... */ },
  showToast(message) { /* ... */ }
};

// ========== 初始化 ==========
document.addEventListener('DOMContentLoaded', () => {
  initApp();
});
```

### 优势

| 优势 | 说明 |
|------|------|
| ✅ **零依赖** | 无需 npm、webpack、babel，打开即用 |
| ✅ **极致轻量** | 预估 15-25 KB（未压缩），远低于 100 KB 限制 |
| ✅ **加载极快** | 无网络请求，本地文件秒开 |
| ✅ **兼容性强** | 所有现代浏览器原生支持 ES6+ |
| ✅ **易于调试** | 单文件，Chrome DevTools 直接调试 |
| ✅ **易于分发** | 一个文件，发邮件/U盘/网盘都可以 |
| ✅ **无构建成本** | 不需要学习构建工具，新手友好 |
| ✅ **性能最优** | 无框架开销，直接操作 DOM |

### 劣势和风险

| 劣势/风险 | 缓解措施 |
|----------|---------|
| ⚠️ **代码组织挑战** | 严格按模块注释分隔，使用 IIFE 避免全局污染 |
| ⚠️ **无类型检查** | 使用 JSDoc 注释提供类型提示 |
| ⚠️ **手动 DOM 操作** | 封装 `createElement` 辅助函数，减少重复代码 |
| ⚠️ **动画性能** | 使用 CSS Animations 而非 JS 动画，利用 GPU 加速 |
| ⚠️ **扩展性限制** | 预留清晰的模块边界，后续可迁移到框架 |

### 预估开发周期

| 阶段 | 工作内容 | 时间 |
|------|---------|------|
| **Day 1** | P0 功能（添加、展示、完成、删除、持久化、输入法兼容） | 6-8 小时 |
| **Day 2** | P1 功能（编辑、动画、计数、空状态、导出、提示） | 4-6 小时 |
| **Day 3** | 测试、优化、兼容性调试 | 4-6 小时 |
| **总计** | **MVP 完整交付** | **2-3 天** |

---

## 方案二：Vue 3 CDN 单文件方案

### 技术栈

| 层级 | 技术选型 | 说明 |
|------|---------|------|
| **框架** | Vue 3 (CDN) | 通过 `<script src="vue.global.js">` 引入 |
| **状态管理** | Vue Composition API | 使用 `ref`, `reactive`, `computed` |
| **样式** | 原生 CSS + Scoped Style | Vue 单文件组件风格 |
| **数据存储** | LocalStorage + VueUse | 使用 `useLocalStorage` 组合式函数 |
| **构建工具** | 无 | 直接在浏览器中运行 |

### 架构模式

```
┌─────────────────────────────────────────┐
│         todo-app.html (单文件)           │
├─────────────────────────────────────────┤
│  <script src="vue.global.js"></script>  │  ← 从国内 CDN 加载
│  <script src="vueuse.js"></script>      │  ← 可选，提供 useLocalStorage
├─────────────────────────────────────────┤
│  <div id="app">                         │
│    <todo-input />                       │
│    <todo-stats />                       │
│    <todo-list />                        │
│    <todo-footer />                      │
│  </div>                                 │
├─────────────────────────────────────────┤
│  <script>                               │
│    const { createApp, ref, computed } = Vue;
│                                         │
│    const app = createApp({              │
│      setup() {                          │
│        const todos = ref([]);           │
│        const addTodo = () => { ... };   │
│        return { todos, addTodo };       │
│      }                                  │
│    });                                  │
│                                         │
│    app.component('todo-input', { ... });│
│    app.component('todo-list', { ... }); │
│    app.mount('#app');                   │
│  </script>                              │
└─────────────────────────────────────────┘
```

### 优势

| 优势 | 说明 |
|------|------|
| ✅ **响应式系统** | Vue 自动追踪依赖，无需手动更新 DOM |
| ✅ **组件化** | 代码结构更清晰，易于维护 |
| ✅ **模板语法** | `v-for`, `v-if` 比手动拼接 HTML 更直观 |
| ✅ **生态丰富** | VueUse 提供大量组合式函数 |
| ✅ **开发体验** | Vue DevTools 调试工具强大 |

### 劣势和风险

| 劣势/风险 | 影响 |
|----------|------|
| ❌ **依赖外部 CDN** | 违反 PRD "零依赖"约束，国内 CDN 也可能不稳定 |
| ❌ **文件体积增大** | Vue 3 压缩后 ~50 KB，接近预算上限 |
| ❌ **加载时间增加** | 需要先下载 Vue，首次加载变慢 |
| ❌ **离线不可用** | 无网络时无法使用（除非内联 Vue 代码） |
| ❌ **学习成本** | 团队需要熟悉 Vue 3 Composition API |

### 预估开发周期

| 阶段 | 时间 |
|------|------|
| **Day 1-2** | P0 + P1 功能 | 1.5-2 天 |
| **Day 3** | 测试优化 | 0.5-1 天 |
| **总计** | **2-3 天** |

---

## 方案三：Alpine.js 轻量级方案

### 技术栈

| 层级 | 技术选型 | 说明 |
|------|---------|------|
| **框架** | Alpine.js (CDN) | 仅 15 KB，类似 Vue 的声明式语法 |
| **样式** | 原生 CSS | Tailwind CSS CDN（可选） |
| **数据存储** | LocalStorage | 手动封装或使用 Alpine Persist 插件 |

### 架构模式

```html
<div x-data="todoApp()">
  <input x-model="newTodo" @keydown.enter="addTodo">
  
  <template x-for="todo in activeTodos">
    <div>
      <input type="checkbox" x-model="todo.completed">
      <span x-text="todo.content"></span>
    </div>
  </template>
</div>

<script>
function todoApp() {
  return {
    todos: Alpine.$persist([]).as('todos'),
    newTodo: '',
    addTodo() { ... },
    get activeTodos() { ... }
  }
}
</script>
```

### 优势

| 优势 | 说明 |
|------|------|
| ✅ **极致轻量** | Alpine.js 仅 15 KB，比 Vue 小 70% |
| ✅ **学习曲线平缓** | 语法简单，类似 Vue 但更轻量 |
| ✅ **渐进增强** | 可以在现有 HTML 上逐步添加交互 |

### 劣势和风险

| 劣势/风险 | 影响 |
|----------|------|
| ❌ **仍依赖 CDN** | 违反"零依赖"约束 |
| ❌ **生态较小** | 插件和工具不如 Vue/React 丰富 |
| ❌ **复杂交互受限** | 适合简单应用，复杂逻辑不如 Vue 灵活 |

### 预估开发周期

**2-3 天**（与方案二类似）

---

## 方案对比矩阵

| 维度 | 方案一：原生 JS | 方案二：Vue 3 CDN | 方案三：Alpine.js |
|------|---------------|------------------|------------------|
| **符合 PRD 约束** | ✅ 完全符合 | ❌ 违反"零依赖" | ❌ 违反"零依赖" |
| **文件大小** | ✅ 15-25 KB | ⚠️ ~70 KB | ⚠️ ~30 KB |
| **加载速度** | ✅ 秒开 | ⚠️ 需下载框架 | ⚠️ 需下载框架 |
| **离线可用** | ✅ 完全可用 | ❌ 需内联代码 | ❌ 需内联代码 |
| **开发效率** | ⚠️ 中等 | ✅ 高 | ✅ 高 |
| **代码可维护性** | ⚠️ 需严格组织 | ✅ 组件化清晰 | ✅ 声明式清晰 |
| **性能** | ✅ 最优 | ⚠️ 框架开销 | ✅ 接近原生 |
| **扩展性** | ⚠️ 需重构 | ✅ 易扩展 | ⚠️ 中等 |
| **学习成本** | ✅ 零成本 | ⚠️ 需学 Vue | ⚠️ 需学 Alpine |
| **调试体验** | ⚠️ 原生工具 | ✅ Vue DevTools | ⚠️ 原生工具 |
| **团队熟悉度** | ✅ 所有人都会 | ⚠️ 取决于团队 | ❌ 较少人用 |
| **风险** | ✅ 低 | ⚠️ CDN 依赖 | ⚠️ CDN 依赖 |

---

## 最终推荐：方案一（原生 HTML/CSS/JS）⭐

### 推荐理由

#### 1. **完全符合 PRD 约束**
PRD 明确要求：
- ✅ "纯前端实现，不依赖后端服务器"
- ✅ "使用原生 HTML/CSS/JavaScript，不引入框架"
- ✅ "单文件交付（HTML 内联 CSS 和 JS）"
- ✅ "文件大小 < 100 KB"

**方案二和方案三都违反了"不引入框架"的硬性约束**。

#### 2. **零风险交付**
- 无 CDN 依赖，不受网络影响
- 无构建工具，不会出现环境问题
- 无框架版本升级风险
- 所有现代浏览器原生支持

#### 3. **性能最优**
- 文件体积最小（15-25 KB vs 70 KB）
- 加载速度最快（本地文件秒开）
- 运行时性能最好（无框架开销）
- 内存占用最低

#### 4. **团队友好**
- 所有前端开发者都会原生 JS
- 无需学习新框架/工具
- 代码可读性强，易于交接
- 新人可以立即上手

#### 5. **符合 MVP 理念**
- 快速验证产品价值
- 避免过度工程化
- 后续可平滑迁移到框架（如果需要）

#### 6. **实际案例支持**
许多成功的轻量级工具都采用原生 JS：
- TodoMVC 原生版本
- GitHub 的 Markdown 编辑器
- CodePen 的代码编辑器

### 实施建议

#### 代码组织最佳实践

```javascript
// ========== 配置常量 ==========
const CONFIG = {
  STORAGE_KEY: 'todos',
  MAX_CONTENT_LENGTH: 500,
  TOAST_DURATION: 3000
};

// ========== 工具函数 ==========
const Utils = {
  generateId: () => `${Date.now()}-${Math.random()}`,
  escapeHtml: (text) => { /* ... */ },
  formatDate: (timestamp) => { /* ... */ }
};

// ========== 数据层 ==========
class TodoStore { /* ... */ }

// ========== 业务逻辑层 ==========
const TodoService = { /* ... */ };

// ========== 视图层 ==========
const TodoView = { /* ... */ };

// ========== 事件处理层 ==========
const EventHandlers = { /* ... */ };

// ========== 初始化 ==========
const App = {
  init() { /* ... */ }
};

document.addEventListener('DOMContentLoaded', () => App.init());
```

#### 关键技术实现

**1. 中文输入法兼容（P0 级）**
```javascript
let isComposing = false;
const input = document.getElementById('todo-input');

input.addEventListener('compositionstart', () => {
  isComposing = true;
});

input.addEventListener('compositionend', () => {
  isComposing = false;
});

input.addEventListener('keydown', (e) => {
  if (e.key === 'Enter' && !isComposing) {
    addTodo();
  }
});
```

**2. 撤销删除（P0 级）**
```javascript
let deletedTodo = null;
let undoTimer = null;

function deleteTodo(id) {
  deletedTodo = todos.find(t => t.id === id);
  todos = todos.filter(t => t.id !== id);
  
  showToast('已删除，<a href="#" onclick="undoDelete()">撤销</a>');
  
  undoTimer = setTimeout(() => {
    deletedTodo = null;
  }, 3000);
}

function undoDelete() {
  if (deletedTodo) {
    todos.push(deletedTodo);
    clearTimeout(undoTimer);
    deletedTodo = null;
    render();
  }
}
```

**3. 性能优化**
```javascript
// 使用 DocumentFragment 批量插入 DOM
function renderTodos() {
  const fragment = document.createDocumentFragment();
  
  todos.forEach(todo => {
    const li = createTodoElement(todo);
    fragment.appendChild(li);
  });
  
  todoList.innerHTML = '';
  todoList.appendChild(fragment);
}

// 使用 CSS 动画而非 JS 动画
.todo-item.completed {
  animation: fadeOut 0.3s ease-out;
}
```

### 风险缓解措施

| 风险 | 缓解措施 |
|------|---------|
| 代码组织混乱 | 严格按模块分隔，使用 JSDoc 注释 |
| 手动 DOM 操作繁琐 | 封装 `createElement` 辅助函数 |
| 无类型检查 | 使用 JSDoc 提供类型提示，VSCode 可识别 |
| 扩展性受限 | 预留清晰的模块边界，后续可迁移 |

### 交付清单

- [ ] `todo-app.html`（单文件，< 100 KB）
- [ ] `README.md`（使用说明）
- [ ] 浏览器兼容性测试报告
- [ ] 性能测试报告（加载时间、操作响应时间）

---

## 总结

**方案一（原生 JS）是唯一完全符合 PRD 约束的方案**，具有零依赖、极致轻量、性能最优、团队友好等优势。虽然开发效率略低于框架方案，但对于 MVP 规模的项目（2-3 天开发周期），这个差异可以忽略不计。

**如果未来需要扩展到复杂功能（如多用户协作、实时同步），可以在 MVP 验证成功后再考虑迁移到 Vue/React 等框架**。这种渐进式的技术选型策略，既满足了当前需求，又为未来留下了灵活性。