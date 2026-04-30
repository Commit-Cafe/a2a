```json
[
  {
    "task_id": "T001",
    "title": "项目初始化和环境配置",
    "description": "使用 pnpm 创建 Vite + React + TypeScript 项目，配置 TailwindCSS、ESLint、Prettier、husky、commitlint。设置 .npmrc 使用淘宝镜像。初始化 Git 仓库并配置 .gitignore。",
    "dependencies": [],
    "category": "infra",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T002",
    "title": "安装核心依赖包",
    "description": "安装项目所需的所有依赖：zustand, @tanstack/react-query, @tanstack/react-virtual, framer-motion, react-hook-form, date-fns, react-router-dom, dexie (IndexedDB 封装)。安装开发依赖：vitest, @testing-library/react, @playwright/test, @sentry/react。",
    "dependencies": ["T001"],
    "category": "infra",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T003",
    "title": "配置 shadcn/ui",
    "description": "运行 `pnpx shadcn-ui@latest init` 初始化 shadcn/ui。配置 components.json，设置主题色和组件路径。安装基础组件：Button, Input, Checkbox, Dialog, Toast, Select, Calendar。",
    "dependencies": ["T002"],
    "category": "frontend",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T004",
    "title": "定义核心数据类型",
    "description": "创建 src/types/todo.ts，定义 Todo 接口（包含 id, userId, parentId, title, notes, priority, sortOrder, dueDate, completedAt, deletedAt, createdAt, updatedAt, titleUpdatedAt, notesUpdatedAt, completedAtUpdatedAt, syncStatus）。定义 CreateTodoDto, UpdateTodoDto, TodoFilter 等辅助类型。",
    "dependencies": ["T001"],
    "category": "frontend",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T005",
    "title": "实现 TodoRepository 接口",
    "description": "创建 src/repositories/TodoRepository.ts，定义 TodoRepository 接口，包含方法：getAll(userId), getById(id), getByDate(userId, date), create(todo), update(id, data), delete(id), batchUpdate(updates), batchUpsert(todos), reorder(userId, todoIds)。",
    "dependencies": ["T004"],
    "category": "frontend",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T006",
    "title": "实现 LocalStorageRepository",
    "description": "创建 src/repositories/LocalStorageRepository.ts，实现 TodoRepository 接口。使用 Dexie.js 封装 IndexedDB 操作。实现所有 CRUD 方法，支持按 userId 过滤、按 sortOrder 排序、软删除（deletedAt）。添加单元测试（Vitest）覆盖所有方法。",
    "dependencies": ["T005"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T007",
    "title": "实现 SyncQueue 同步队列",
    "description": "创建 src/lib/SyncQueue.ts，实现离线操作队列。支持 enqueue(operation), dequeue(), processQueue(), retry(operation)。使用 IndexedDB 持久化队列。实现自动重试机制（最多 3 次，指数退避）。添加单元测试。",
    "dependencies": ["T004"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T008",
    "title": "实现冲突解决器",
    "description": "创建 src/lib/conflict-resolver.ts，实现 mergeTodos(local, remote) 函数。采用字段级 Last-Write-Wins 策略，比较 titleUpdatedAt, notesUpdatedAt, completedAtUpdatedAt 等时间戳。添加单元测试覆盖各种冲突场景（本地新、远端新、同时修改不同字段）。",
    "dependencies": ["T004"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T009",
    "title": "实现 TodoService（组合模式）",
    "description": "创建 src/services/TodoService.ts，实现组合模式。构造函数接收 localRepo, remoteRepo (可选), syncQueue。实现 getAll(), create(), update(), delete() 方法，采用本地优先策略。实现 syncInBackground() 后台同步逻辑，调用 conflict-resolver 合并数据。添加单元测试（mock localRepo 和 remoteRepo）。",
    "dependencies": ["T006", "T007", "T008"],
    "category": "frontend",
    "estimated_complexity": "high"
  },
  {
    "task_id": "T010",
    "title": "配置 Zustand 全局状态",
    "description": "创建 src/store/useAppStore.ts，使用 Zustand 管理全局状态：currentUser (User | null), theme ('light' | 'dark'), sidebarOpen (boolean)。实现 actions: setUser, setTheme, toggleSidebar。支持 localStorage 持久化。",
    "dependencies": ["T002"],
    "category": "frontend",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T011",
    "title": "配置 TanStack Query",
    "description": "创建 src/lib/queryClient.ts，配置 QueryClient，设置 defaultOptions（staleTime: 5分钟, gcTime: 30分钟, retry: 3次）。创建 src/providers/QueryProvider.tsx 包装 QueryClientProvider。",
    "dependencies": ["T002"],
    "category": "frontend",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T012",
    "title": "实现 useTodos Hook",
    "description": "创建 src/hooks/useTodos.ts，使用 TanStack Query 封装 TodoService。实现 useQuery 获取任务列表，useMutation 实现 createTodo, updateTodo, deleteTodo, toggleComplete。支持乐观更新（onMutate）、错误回滚（onError）、成功反馈（onSuccess）。添加 toast 提示和触觉反馈。",
    "dependencies": ["T009", "T011"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T013",
    "title": "实现 TodoInput 组件",
    "description": "创建 src/components/TodoInput.tsx，实现任务输入框。支持回车创建任务、自动聚焦、连续输入。集成 React Hook Form 进行表单验证。支持快捷语法解析（#标签 @日期 !优先级）。添加组件测试（Testing Library）。",
    "dependencies": ["T003", "T012"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T014",
    "title": "实现 TodoItem 组件",
    "description": "创建 src/components/TodoItem.tsx，展示单个任务。支持复选框切换完成状态、点击编辑、左滑删除（移动端）、右键菜单（桌面端）。使用 Framer Motion 实现完成动效（划线、淡出）。添加无障碍属性（aria-label, role, aria-checked）。添加组件测试。",
    "dependencies": ["T003", "T012"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T015",
    "title": "实现 TodoList 组件（虚拟滚动）",
    "description": "创建 src/components/TodoList.tsx，使用 TanStack Virtual 实现虚拟滚动。支持大列表（1000+ 任务）流畅滚动。支持按 sortOrder 排序、拖拽重排序。支持分组显示（今日/过期/未来）。添加空状态提示。添加组件测试。",
    "dependencies": ["T014"],
    "category": "frontend",
    "estimated_complexity": "high"
  },
  {
    "task_id": "T016",
    "title": "实现 TodayView 页面",
    "description": "创建 src/pages/TodayView.tsx，实现"我的今天"视图。显示今日任务 + 过期未完成任务（红色标记）。显示今日完成率环形图（使用 recharts 或 SVG）。支持一键延期过期任务到今天。集成 TodoInput 和 TodoList 组件。",
    "dependencies": ["T013", "T015"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T017",
    "title": "实现路由配置",
    "description": "创建 src/router/index.tsx，使用 React Router 配置路由。定义路由：/ (TodayView), /all (AllTodosView), /calendar (CalendarView, 标准版), /settings (SettingsView)。实现 Layout 组件（包含侧边栏、顶部栏）。添加路由守卫（标准版需要登录）。",
    "dependencies": ["T016"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T018",
    "title": "实现响应式布局（移动端优先）",
    "description": "使用 TailwindCSS 实现响应式布局。移动端：底部导航栏（Tab Bar）、全屏内容区。桌面端：左侧边栏 + 主内容区。适配 iOS 安全区域（safe-area-inset）。支持横屏和竖屏切换。测试不同设备尺寸（iPhone SE, iPhone 14 Pro, iPad, Desktop）。",
    "dependencies": ["T017"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T019",
    "title": "实现暗色模式",
    "description": "使用 TailwindCSS dark mode 实现暗色模式。支持系统级切换（prefers-color-scheme）和手动切换。使用 Zustand 持久化用户偏好。更新所有组件的暗色样式。添加切换动画（Framer Motion）。",
    "dependencies": ["T010", "T018"],
    "category": "frontend",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T020",
    "title": "实现数据导出/导入功能",
    "description": "创建 src/lib/data-export.ts，实现 exportToJSON(todos), importFromJSON(jsonString)。支持导出所有任务为 JSON 文件。支持从 JSON 文件导入任务（验证格式、去重）。在 SettingsView 添加导出/导入按钮。添加单元测试。",
    "dependencies": ["T009"],
    "category": "frontend",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T021",
    "title": "配置 Vitest 单元测试",
    "description": "创建 vitest.config.ts，配置测试环境（jsdom）、覆盖率报告（istanbul）、测试文件匹配规则。创建 src/test/setup.ts，配置全局 mock（localStorage, IndexedDB）。编写示例测试确保配置正确。设置 CI 脚本（package.json）。",
    "dependencies": ["T002"],
    "category": "test",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T022",
    "title": "配置 Playwright E2E 测试",
    "description": "创建 playwright.config.ts，配置测试浏览器（Chromium, Firefox, WebKit）、baseURL、截图、视频录制。创建 tests/e2e/todo-crud.spec.ts，编写核心流程测试：创建任务 → 完成任务 → 刷新页面 → 验证数据持久化。设置 CI 脚本。",
    "dependencies": ["T002"],
    "category": "test",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T023",
    "title": "编写 E2E 测试：今日视图",
    "description": "创建 tests/e2e/today-view.spec.ts，测试今日视图功能：显示今日任务、显示过期任务（红色标记）、显示完成率、一键延期过期任务。测试移动端和桌面端布局。",
    "dependencies": ["T022", "T016"],
    "category": "test",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T024",
    "title": "编写 E2E 测试：离线功能",
    "description": "创建 tests/e2e/offline.spec.ts，测试离线功能：断网后创建任务 → 任务保存到本地 → 恢复网络 → 验证数据同步。使用 Playwright 的 context.setOffline() 模拟离线。",
    "dependencies": ["T022", "T009"],
    "category": "test",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T025",
    "title": "配置 Vercel 部署",
    "description": "创建 vercel.json，配置构建命令（pnpm build）、输出目录（dist）、环境变量。连接 GitHub 仓库到 Vercel。配置自动部署（main 分支推送触发）。配置预览部署（PR 触发）。测试部署流程。",
    "dependencies": ["T018"],
    "category": "infra",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T026",
    "title": "配置 Sentry 错误追踪",
    "description": "注册 Sentry 账号，创建项目。安装 @sentry/react。在 src/main.tsx 初始化 Sentry（dsn, environment, tracesSampleRate）。配置 ErrorBoundary 捕获 React 错误。配置 sourcemap 上传（vite-plugin-sentry）。测试错误上报。",
    "dependencies": ["T002"],
    "category": "infra",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T027",
    "title": "编写 MVP 用户文档",
    "description": "创建 docs/user-guide-mvp.md，编写 MVP 用户指南：如何创建任务、如何完成任务、如何删除任务、如何导出数据。添加截图和 GIF 演示。创建 FAQ 文档（docs/faq.md）。",
    "dependencies": ["T025"],
    "category": "docs",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T028",
    "title": "MVP 性能优化",
    "description": "使用 Lighthouse 测试性能，目标 Performance Score ≥ 90。优化首屏加载：代码分割（React.lazy）、图片懒加载、字体优化。优化运行时性能：React.memo、useMemo、useCallback。优化构建产物：Tree-shaking、压缩、Gzip。",
    "dependencies": ["T025"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T029",
    "title": "MVP 无障碍优化",
    "description": "使用 axe DevTools 检测无障碍问题。修复所有 Critical 和 Serious 问题。确保键盘导航可用（Tab、Enter、Escape）。确保屏幕阅读器可用（NVDA、VoiceOver）。确保颜色对比度符合 WCAG AA 标准。",
    "dependencies": ["T018"],
    "category": "frontend",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T030",
    "title": "MVP 用户测试和 Bug 修复",
    "description": "邀请 5-10 名用户进行 MVP 测试。收集反馈（问卷、访谈）。修复发现的 Bug。优化用户体验（根据反馈调整 UI/交互）。更新 CHANGELOG.md。准备 v1.0.0 发布。",
    "dependencies": ["T027", "T028", "T029"],
    "category": "test",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T031",
    "title": "注册 Supabase Cloud 账号",
    "description": "注册 Supabase Cloud 账号（supabase.com）。创建新项目（选择区域：Singapore 或 Tokyo，国内访问较快）。记录 Project URL 和 anon key。配置项目设置（启用 Email Auth、配置 SMTP）。",
    "dependencies": ["T030"],
    "category": "backend",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T032",
    "title": "创建数据库表结构",
    "description": "在 Supabase SQL Editor 执行数据库迁移脚本（创建 users, todos, tags, todo_tags 表）。创建索引（idx_todos_user_id, idx_todos_due_date, idx_todos_sort_order）。配置 Row Level Security (RLS) 策略。创建触发器（自动更新 updated_at）。验证表结构。",
    "dependencies": ["T031"],
    "category": "backend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T033",
    "title": "实现 SupabaseRepository",
    "description": "创建 src/repositories/SupabaseRepository.ts，实现 TodoRepository 接口。使用 @supabase/supabase-js 客户端。实现所有 CRUD 方法，调用 Supabase REST API。实现 mapFromDb() 和 mapToDb() 转换数据格式（snake_case ↔ camelCase）。添加单元测试（mock Supabase 客户端）。",
    "dependencies": ["T032", "T005"],
    "category": "backend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T034",
    "title": "实现数据迁移模块",
    "description": "创建 src/lib/migration.ts，实现 DataMigration 类。实现 migrateToCloud(userId) 方法：读取本地数据 → 转换格式 → 批量上传 → 验证完整性 → 标记迁移完成。实现 cleanupBackup() 清理过期备份。添加单元测试。",
    "dependencies": ["T033", "T006"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T035",
    "title": "实现用户认证（邮箱登录）",
    "description": "创建 src/lib/supabase.ts，初始化 Supabase 客户端。创建 src/hooks/useAuth.ts，封装认证逻辑：signUp(email, password), signIn(email, password), signOut(), resetPassword(email)。创建 LoginView 和 SignUpView 页面。添加表单验证（React Hook Form + Zod）。",
    "dependencies": ["T033"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T036",
    "title": "实现 Session 管理",
    "description": "在 src/hooks/useAuth.ts 添加 Session 管理：监听 onAuthStateChange 事件、自动刷新 Token、处理 Token 过期。在 Zustand store 保存 currentUser。实现路由守卫（ProtectedRoute 组件）。添加登录状态持久化。",
    "dependencies": ["T035"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T037",
    "title": "集成 TodoService 与 Supabase",
    "description": "修改 src/services/TodoService.ts，在构造函数中注入 SupabaseRepository。修改 src/hooks/useTodos.ts，根据登录状态切换 Repository（未登录用 LocalStorageRepository，登录后用 SupabaseRepository）。实现首次登录时自动触发数据迁移。",
    "dependencies": ["T034", "T036"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T038",
    "title": "实现实时同步（Supabase Realtime）",
    "description": "在 src/hooks/useTodos.ts 添加 Realtime 订阅：监听 todos 表的 INSERT, UPDATE, DELETE 事件。收到事件后更新本地缓存（TanStack Query）。实现多设备同步：设备 A 修改 → 设备 B 实时更新。添加同步状态指示器（SyncIndicator 组件）。",
    "dependencies": ["T037"],
    "category": "frontend",
    "estimated_complexity": "high"
  },
  {
    "task_id": "T039",
    "title": "实现任务优先级功能",
    "description": "在 TodoItem 组件添加优先级选择器（低/中/高）。使用不同颜色标记优先级（绿/黄/红）。在 TodoList 支持按优先级排序。在 TodoInput 支持快捷语法（!高 / !中 / !低）。更新数据库和 Repository。",
    "dependencies": ["T037"],
    "category": "frontend",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T040",
    "title": "实现任务标签功能",
    "description": "创建 Tag 数据类型和 TagRepository。实现 TagInput 组件（支持创建、选择标签）。在 TodoItem 显示标签（彩色徽章）。在 TodoList 支持按标签筛选。在 TodoInput 支持快捷语法（#工作 #紧急）。实现标签管理页面（创建、编辑、删除、设置颜色）。",
    "dependencies": ["T037"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T041",
    "title": "实现任务截止日期功能",
    "description": "在 TodoItem 添加日期选择器（使用 shadcn/ui Calendar 组件）。支持设置截止日期和时间。过期任务自动标红。在 TodoList 支持按截止日期排序。在 TodayView 显示"即将到期"提醒（3 天内）。",
    "dependencies": ["T037"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T042",
    "title": "实现自然语言日期解析",
    "description": "安装 chrono-node。创建 src/lib/date-parser.ts，封装日期解析逻辑。支持中文："明天"、"下周一"、"后天下午3点"、"这周五"。支持英文："tomorrow", "next monday"。在 TodoInput 集成日期解析（输入时自动识别）。添加单元测试覆盖各种日期格式。",
    "dependencies": ["T041"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T043",
    "title": "实现搜索功能",
    "description": "创建 SearchBar 组件（带搜索图标和清除按钮）。实现全文搜索：任务标题、备注、标签。支持拼音首字母搜索（使用 pinyin-match 库）。实现搜索结果高亮。添加搜索历史（localStorage）。优化搜索性能（防抖、虚拟滚动）。",
    "dependencies": ["T040"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T044",
    "title": "实现筛选功能",
    "description": "创建 FilterPanel 组件。支持多维度筛选：状态（全部/进行中/已完成）、优先级、标签、日期范围。支持筛选条件组合。显示当前筛选条件（Chip 组件）。支持保存筛选预设。",
    "dependencies": ["T040"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T045",
    "title": "实现日历视图",
    "description": "创建 CalendarView 页面。使用 react-big-calendar 或自定义日历组件。按日期分组显示任务。支持拖拽调整任务日期。支持月视图、周视图、日视图切换。高亮今天、过期任务、即将到期任务。",
    "dependencies": ["T041"],
    "category": "frontend",
    "estimated_complexity": "high"
  },
  {
    "task_id": "T046",
    "title": "实现任务统计功能",
    "description": "创建 StatsView 页面。显示统计数据：今日/本周/本月完成数、完成率趋势图（使用 recharts）、连续打卡天数、任务分布（按优先级、按标签）。实现时间分布分析（识别高效时段）。支持导出统计报告（PDF/图片）。",
    "dependencies": ["T037"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T047",
    "title": "对接节假日 API",
    "description": "创建 src/lib/holiday-api.ts，对接 timor.tech 节假日 API。实现 getHolidays(year), isWorkday(date), getNextWorkday(date)。在日历视图标记节假日。在任务提醒中跳过节假日（"下个工作日提醒"）。添加缓存（localStorage）减少 API 调用。",
    "dependencies": ["T045"],
    "category": "frontend",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T048",
    "title": "实现农历支持",
    "description": "安装 lunar-javascript 库。在日期选择器添加公历/农历切换。显示农历日期（如"腊月二十三"）。支持农历提醒（如"每年腊月二十三提醒"）。在日历视图显示农历节日（春节、中秋等）。",
    "dependencies": ["T045"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T049",
    "title": "实现任务模板功能",
    "description": "创建 Template 数据类型和 TemplateRepository。内置模板：晨间例行、周计划、项目跟进。支持用户创建自定义模板。实现模板应用（一键创建多个任务）。实现模板分享（导出/导入 JSON）。创建模板市场页面（展示社区模板）。",
    "dependencies": ["T037"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T050",
    "title": "实现主题定制功能",
    "description": "创建 ThemeCustomizer 组件。支持自定义主色调（色轮选择器）。支持自定义背景图（上传到 Supabase Storage）。内置多套预设主题（简约、活力、专业）。实时预览主题效果。保存主题配置到 users.settings。",
    "dependencies": ["T036"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T051",
    "title": "实现子任务功能",
    "description": "在 TodoItem 添加"添加子任务"按钮。支持多层级子任务（parent_id 自引用）。子