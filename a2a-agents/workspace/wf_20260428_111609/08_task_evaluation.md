# T001 项目初始化 — 任务评估

基于前面讨论确认的最终技术方案，我把这个"中复杂度"的任务拆开来看：

## 📋 总览

项目初始化看起来简单（就是敲几个命令嘛），但根据我们的技术方案，实际上涉及**6个子任务**，其中几个如果不一开始就做对，后面会持续还债。

---

## 🔍 子任务拆解与评估

### T001-1: Vite + React + TypeScript 脚手架
```
pnpm create vite todo-app --template react-ts
```
- **预估工时**：0.5h
- **风险**：低
- **说明**：基本是命令行操作，但需要确认 `tsconfig.json` 的路径别名（`@/`）、严格模式配置

### T001-2: TailwindCSS + shadcn/ui 配置
```
安装 TailwindCSS v3、配置 tailwind.config.ts
安装 shadcn/ui CLI、初始化、配置主题色
```
- **预估工时**：1.5h
- **风险**：中
- **说明**：shadcn/ui 的初始化过程会修改多个配置文件（`components.json`、`tailwind.config.ts`、`tsconfig.json`），且版本兼容性偶尔有坑。国内网络安装 `@radix-ui/*` 可能需要配置镜像

### T001-3: 核心依赖安装与配置
```
- zustand（状态管理）
- @tanstack/react-query（数据获取）
- framer-motion（动画）
- react-router-dom（路由）
- @tanstack/react-virtual（虚拟滚动预留）
- dayjs（日期处理，轻量替代 moment）
- sonner（toast 通知）
```
- **预估工时**：0.5h
- **风险**：低
- **说明**：纯安装，但需要确认版本兼容性，建议锁版本号

### T001-4: 项目目录结构设计
```
src/
├── components/        # UI 组件
│   ├── ui/           # shadcn/ui 组件
│   └── todo/         # 业务组件
├── hooks/            # 自定义 hooks
├── lib/              # 工具函数
│   ├── repository/   # Repository 模式抽象层
│   └── utils.ts
├── types/            # TypeScript 类型定义
├── stores/           # Zustand stores
├── pages/            # 页面级组件
├── styles/           # 全局样式
└── App.tsx
```
- **预估工时**：1h
- **风险**：中
- **说明**：目录结构看似简单，但**这一步决定了后续所有文件的引用路径**。路径别名（`@/components/...`）必须在这里配好，否则后面全局替换很痛苦

### T001-5: Repository 接口与类型定义
```typescript
// types/todo.ts — 核心数据模型
// lib/repository/types.ts — Repository 接口
// lib/repository/local-storage.ts — localStorage 实现（骨架）
// lib/todo-service.ts — 组合模式的 Service（骨架）
```
- **预估工时**：2h
- **风险**：中高
- **说明**：这是**整个架构的地基**。类型定义一旦确定，后续所有组件都依赖它。上一轮讨论中我特别强调了要用**组合模式**而非简单切换，接口设计必须一次到位

### T001-6: 开发工具链配置
```
- .npmrc（淘宝镜像：registry.npmmirror.com）
- .editorconfig
- .prettierrc + .eslintrc（代码规范）
- commitlint + husky（提交规范）
- vitest 配置（测试框架）
- pnpm-workspace.yaml（如果未来需要 monorepo）
```
- **预估工时**：1.5h
- **风险**：低
- **说明**：每项单独看都简单，但配置文件之间的优先级冲突（ESLint vs Prettier vs TypeScript strict）经常踩坑

---

## 📊 汇总评估

```json
{
  "task": "T001-项目初始化",
  "overall_estimate": {
    "optimistic": "4h",
    "realistic": "7h",
    "pessimistic": "10h",
    "recommended_estimate": "1个工作日(8h)",
    "note": "含调试配置冲突和验证环境可用性的时间"
  },
  "priority": "P0",
  "priority_reason": "所有后续任务的前置依赖，没有任何功能可以跳过初始化开始开发",
  "execution_order": 1,
  "subtasks": [
    {
      "id": "T001-1",
      "name": "Vite + React + TS 脚手架",
      "estimate_hours": 0.5,
      "priority": "P0",
      "order": 1,
      "assignee": "GLM",
      "reason": "GLM负责业务实现，脚手架是业务代码的基础载体"
    },
    {
      "id": "T001-2",
      "name": "TailwindCSS + shadcn/ui 配置",
      "estimate_hours": 1.5,
      "priority": "P0",
      "order": 2,
      "assignee": "GLM",
      "reason": "UI组件库配置直接影响后续所有界面开发"
    },
    {
      "id": "T001-3",
      "name": "核心依赖安装",
      "estimate_hours": 0.5,
      "priority": "P0",
      "order": 3,
      "assignee": "GLM",
      "reason": "与脚手架一起完成，确保版本兼容性"
    },
    {
      "id": "T001-4",
      "name": "目录结构设计",
      "estimate_hours": 1.0,
      "priority": "P0",
      "order": 4,
      "assignee": "GLM",
      "reviewer": "Claude",
      "reason": "GLM按方案执行，Claude审查目录结构是否符合架构设计意图"
    },
    {
      "id": "T001-5",
      "name": "Repository接口与类型定义",
      "estimate_hours": 2.0,
      "priority": "P0",
      "order": 5,
      "assignee": "GLM",
      "reviewer": "Claude",
      "reason": "GLM实现代码，Claude重点审查：1)接口是否支持组合模式 2)类型是否完备 3)是否为Supabase升级预留空间"
    },
    {
      "id": "T001-6",
      "name": "开发工具链配置",
      "estimate_hours": 1.5,
      "priority": "P1",
      "order": 6,
      "assignee": "GLM",
      "reason": "可与其他子任务并行，但必须在T002前完成"
    }
  ],
  "dependencies": {
    "blocks": ["T002-任务CRUD", "T003-今日视图", "T004-完成动效"],
    "blocked_by": [],
    "parallel_with": []
  },
  "risks": [
    {
      "risk": "shadcn/ui 初始化与 TailwindCSS v4 不兼容",
      "mitigation": "锁定 TailwindCSS v3.x，不追 v4（v4目前生态支持不完整）",
      "severity": "medium"
    },
    {
      "risk": "国内 npm 镜像同步延迟导致安装失败",
      "mitigation": "配置 .npmrc 使用 npmmirror.com，必要时切回官方源重试",
      "severity": "low"
    },
    {
      "risk": "ESLint + Prettier 配置冲突",
      "mitigation": "使用 eslint-config-prettier 关闭冲突规则，不要自己调",
      "severity": "low"
    },
    {
      "risk": "路径别名(@/)在Vite和TS中需要分别配置",
      "mitigation": "同时配置 vite.config.ts 的 resolve.alias 和 tsconfig.json 的 paths",
      "severity": "medium"
    }
  ],
  "acceptance_criteria": [
    "pnpm dev 启动无报错，页面可正常访问",
    "TailwindCSS 样式生效（验证一个自定义 class）",
    "shadcn/ui 组件可正常导入使用（验证 Button 组件）",
    "TypeScript 编译无报错（pnpm tsc --noEmit 通过）",
    "路径别名 @/ 正常工作（import xxx from '@/types/xxx' 不报错）",
    "ESLint + Prettier 运行无报错",
    "pnpm test 可运行（即使还没有测试用例）",
    "Repository 接口已定义，TypeScript 类型检查通过"
  ],
  "responsibility_split": {
    "GLM": {
      "role": "主要执行者",
      "tasks": [
        "执行所有初始化命令",
        "编写配置文件",
        "实现 Repository 接口和类型定义",
        "验证环境可用性",
        "编写初始化后的验证测试"
      ],
      "estimated_effort": "6-7h"
    },
    "Claude": {
      "role": "架构审查者",
      "tasks": [
        "审查 Repository 接口设计（确认组合模式）",
        "审查目录结构（确认符合架构意图）",
        "审查 tsconfig 配置（确认严格模式和路径别名）",
        "审查依赖版本选择（确认无已知安全漏洞）"
      ],
      "estimated_effort": "1-2h"
    }
  },
  "handoff_protocol": {
    "GLM_delivers": "可运行的空项目 + 已配置的工具链 + Repository接口定义",
    "Claude_verifies": [
      "pnpm dev 启动正常",
      "pnpm build 构建成功",
      "pnpm lint 无报错",
      "Repository 接口支持组合模式",
      "类型定义覆盖所有方案中提到的字段"
    ],
    "after_approval": "GLM可开始 T002（任务CRUD实现）"
  }
}
```

---

## 📌 关键提醒

### 1. T001-5（Repository 接口）是整个初始化中最重要的环节

这不是"写个 interface 就行"，它需要**把前面三轮讨论中所有架构决策固化成代码**：

```
讨论结论                              → 代码体现
组合模式（非简单切换）                 → TodoService 包含 localRepo + remoteRepo
字段级时间戳（冲突解决）              → Todo 类型中 titleUpdatedAt 等字段
sort_order（手动排序）               → Todo 类型中 sortOrder 字段
completed_at（非 boolean）           → Todo 类型中 completedAt 字段
软删除                                → Todo 类型中 deletedAt 字段
离线队列                              → SyncQueue 类型定义
数据迁移                              → MigrationResult 类型定义
```

**如果这步没做好，后面每个功能都会回来改类型定义，影响面巨大。**

### 2. 建议的执行节奏

```
上午（4h）：
  T001-1 + T001-2 + T001-3 + T001-4
  → 完成后先提交一次，确保 pnpm dev 能跑

下午（3-4h）：
  T001-5 + T001-6
  → 完成后提交，标记 T001 完成
  → 通知 Claude 进行架构审查
```

### 3. 一个容易忽略的配置

```jsonc
// tsconfig.json 中必须加的
{
  "compilerOptions": {
    "strict": true,              // 严格模式，不要关
    "paths": {
      "@/*": ["./src/*"]         // 路径别名
    },
    "types": ["vitest/globals"]  // 测试框架类型
  }
}

// vite.config.ts 中对应的
{
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src')  // 必须和 tsconfig 同步
    }
  }
}
```

这两个配置**必须保持一致**，否则会出现"IDE不报错但构建失败"或"构建成功但IDE标红"的诡异问题。这是新手最常踩的坑之一。

---

**准备好了吗？确认后我可以立即开始执行 T001。**