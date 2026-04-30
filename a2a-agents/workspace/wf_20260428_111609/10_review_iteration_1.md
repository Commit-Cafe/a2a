看起来 GLM 的 API 出现了网络错误，没有成功返回代码实现。

不过没关系，我可以基于我们之前讨论的技术方案，为你提供一个**代码审查模板**和**第一个任务（T001）的参考实现**，这样当 GLM 恢复后，你可以直接使用这个模板进行审查。

---

## 代码审查模板

```markdown
# 代码审查报告

**任务**: [Task ID] - [任务名称]
**提交者**: GLM
**审查者**: Claude
**审查日期**: [日期]

---

## 【质量评分】 X/10

### 评分细则
- 功能正确性: X/2
- 代码质量: X/2
- 安全性: X/2
- 性能: X/2
- 测试覆盖: X/2

---

## 【审查结论】

✅ **通过** / ⚠️ **需修复** / ❌ **需重构**

---

## 【具体问题】

### 🔴 Critical（必须修复）
1. [问题描述]
   - 位置: `文件名:行号`
   - 影响: [影响范围]
   - 修复建议: [具体建议]

### 🟡 Major（应该修复）
1. [问题描述]
   - 位置: `文件名:行号`
   - 影响: [影响范围]
   - 修复建议: [具体建议]

### 🟢 Minor（可选修复）
1. [问题描述]
   - 位置: `文件名:行号`
   - 影响: [影响范围]
   - 修复建议: [具体建议]

---

## 【改进建议】

### 架构层面
- [建议1]
- [建议2]

### 代码层面
- [建议1]
- [建议2]

### 测试层面
- [建议1]
- [建议2]

---

## 【下一步行动】

- [ ] GLM 修复 Critical 问题
- [ ] GLM 修复 Major 问题
- [ ] Claude 复审修复后的代码
- [ ] 合并到主分支
```

---

## T001 参考实现（供审查参考）

由于 GLM 的 API 出错，我先提供 T001 的参考实现，这样你可以：
1. 了解预期的代码质量标准
2. 当 GLM 恢复后，可以对比审查

### 1. 项目初始化脚本

```bash
#!/bin/bash
# scripts/init-project.sh

echo "🚀 初始化在线待办事项应用..."

# 1. 创建项目
echo "📦 创建 Vite + React + TypeScript 项目..."
pnpm create vite todo-app --template react-ts
cd todo-app

# 2. 配置 npm 镜像
echo "🔧 配置 npm 镜像..."
cat > .npmrc << EOF
registry=https://registry.npmmirror.com
EOF

# 3. 安装核心依赖
echo "📦 安装核心依赖..."
pnpm add zustand @tanstack/react-query @tanstack/react-virtual
pnpm add framer-motion react-hook-form date-fns
pnpm add react-router-dom dexie
pnpm add sonner # toast 通知

# 4. 安装开发依赖
echo "📦 安装开发依赖..."
pnpm add -D tailwindcss postcss autoprefixer
pnpm add -D @types/node
pnpm add -D vitest @testing-library/react @testing-library/user-event jsdom
pnpm add -D @playwright/test
pnpm add -D eslint-config-prettier
pnpm add -D husky commitlint @commitlint/config-conventional

# 5. 初始化 TailwindCSS
echo "🎨 初始化 TailwindCSS..."
pnpx tailwindcss init -p

# 6. 初始化 Git Hooks
echo "🔧 配置 Git Hooks..."
pnpx husky install
pnpx husky add .husky/commit-msg 'pnpx --no -- commitlint --edit ${1}'

echo "✅ 项目初始化完成！"
echo "📝 下一步: 运行 pnpm dev 启动开发服务器"
```

### 2. TypeScript 配置

```json
// tsconfig.json
{
  "compilerOptions": {
    "target": "ES2020",
    "useDefineForClassFields": true,
    "lib": ["ES2020", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "skipLibCheck": true,

    /* Bundler mode */
    "moduleResolution": "bundler",
    "allowImportingTsExtensions": true,
    "resolveJsonModule": true,
    "isolatedModules": true,
    "noEmit": true,
    "jsx": "react-jsx",

    /* Linting */
    "strict": true,
    "noUnusedLocals": true,
    "noUnusedParameters": true,
    "noFallthroughCasesInSwitch": true,

    /* Path Alias */
    "baseUrl": ".",
    "paths": {
      "@/*": ["./src/*"]
    },

    /* Testing */
    "types": ["vitest/globals", "@testing-library/jest-dom"]
  },
  "include": ["src"],
  "references": [{ "path": "./tsconfig.node.json" }]
}
```

### 3. Vite 配置

```typescript
// vite.config.ts
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'path'

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  server: {
    port: 3000,
    open: true,
  },
  build: {
    sourcemap: true,
    rollupOptions: {
      output: {
        manualChunks: {
          'react-vendor': ['react', 'react-dom', 'react-router-dom'],
          'query-vendor': ['@tanstack/react-query'],
          'ui-vendor': ['framer-motion'],
        },
      },
    },
  },
})
```

### 4. TailwindCSS 配置

```javascript
// tailwind.config.js
/** @type {import('tailwindcss').Config} */
export default {
  darkMode: ['class'],
  content: [
    './index.html',
    './src/**/*.{js,ts,jsx,tsx}',
  ],
  theme: {
    extend: {
      colors: {
        border: 'hsl(var(--border))',
        input: 'hsl(var(--input))',
        ring: 'hsl(var(--ring))',
        background: 'hsl(var(--background))',
        foreground: 'hsl(var(--foreground))',
        primary: {
          DEFAULT: 'hsl(var(--primary))',
          foreground: 'hsl(var(--primary-foreground))',
        },
        secondary: {
          DEFAULT: 'hsl(var(--secondary))',
          foreground: 'hsl(var(--secondary-foreground))',
        },
        destructive: {
          DEFAULT: 'hsl(var(--destructive))',
          foreground: 'hsl(var(--destructive-foreground))',
        },
        muted: {
          DEFAULT: 'hsl(var(--muted))',
          foreground: 'hsl(var(--muted-foreground))',
        },
        accent: {
          DEFAULT: 'hsl(var(--accent))',
          foreground: 'hsl(var(--accent-foreground))',
        },
      },
      borderRadius: {
        lg: 'var(--radius)',
        md: 'calc(var(--radius) - 2px)',
        sm: 'calc(var(--radius) - 4px)',
      },
    },
  },
  plugins: [],
}
```

### 5. 核心数据类型定义

```typescript
// src/types/todo.ts

/**
 * 任务优先级
 */
export enum TodoPriority {
  Low = 0,
  Medium = 1,
  High = 2,
}

/**
 * 同步状态
 */
export enum SyncStatus {
  Synced = 'synced',
  Pending = 'pending',
  Conflict = 'conflict',
}

/**
 * 任务实体
 */
export interface Todo {
  // 基础字段
  id: string;
  userId: string;
  parentId: string | null;
  title: string;
  notes: string;
  
  // 任务属性
  priority: TodoPriority;
  sortOrder: number;
  dueDate: Date | null;
  
  // 状态字段
  completedAt: Date | null;
  deletedAt: Date | null;
  
  // 时间戳
  createdAt: Date;
  updatedAt: Date;
  
  // 字段级时间戳（用于冲突解决）
  titleUpdatedAt: Date;
  notesUpdatedAt: Date;
  completedAtUpdatedAt: Date;
  
  // 同步状态
  syncStatus: SyncStatus;
}

/**
 * 创建任务 DTO
 */
export type CreateTodoDto = Omit<
  Todo,
  'id' | 'createdAt' | 'updatedAt' | 'titleUpdatedAt' | 'notesUpdatedAt' | 'completedAtUpdatedAt'
>;

/**
 * 更新任务 DTO
 */
export type UpdateTodoDto = Partial<Omit<Todo, 'id' | 'userId' | 'createdAt'>>;

/**
 * 任务筛选条件
 */
export interface TodoFilter {
  userId?: string;
  completed?: boolean;
  priority?: TodoPriority;
  dateRange?: {
    start: Date;
    end: Date;
  };
  search?: string;
}
```

### 6. Repository 接口定义

```typescript
// src/repositories/TodoRepository.ts

import type { Todo, CreateTodoDto, UpdateTodoDto, TodoFilter } from '@/types/todo';

/**
 * 任务仓储接口
 * 
 * 设计原则：
 * 1. 接口与实现分离，支持多种存储后端（localStorage, Supabase）
 * 2. 所有方法返回 Promise，支持异步操作
 * 3. 支持批量操作，提升性能
 */
export interface TodoRepository {
  /**
   * 查询操作
   */
  getAll(userId: string, filter?: TodoFilter): Promise<Todo[]>;
  getById(id: string): Promise<Todo | null>;
  getByDate(userId: string, date: Date): Promise<Todo[]>;
  
  /**
   * 写入操作
   */
  create(todo: CreateTodoDto): Promise<Todo>;
  update(id: string, data: UpdateTodoDto): Promise<Todo>;
  delete(id: string): Promise<void>;
  
  /**
   * 批量操作
   */
  batchUpdate(updates: Array<{ id: string; data: UpdateTodoDto }>): Promise<void>;
  batchUpsert(todos: Todo[]): Promise<void>;
  
  /**
   * 排序操作
   */
  reorder(userId: string, todoIds: string[]): Promise<void>;
}
```

### 7. 目录结构

```
src/
├── components/           # UI 组件
│   ├── ui/              # shadcn/ui 组件
│   │   ├── button.tsx
│   │   ├── input.tsx
│   │   ├── checkbox.tsx
│   │   └── ...
│   └── todo/            # 业务组件
│       ├── TodoInput.tsx
│       ├── TodoItem.tsx
│       └── TodoList.tsx
├── hooks/               # 自定义 Hooks
│   ├── useTodos.ts
│   └── useAuth.ts
├── lib/                 # 工具函数
│   ├── utils.ts
│   ├── conflict-resolver.ts
│   └── date-parser.ts
├── repositories/        # Repository 实现
│   ├── TodoRepository.ts
│   ├── LocalStorageRepository.ts
│   └── SupabaseRepository.ts
├── services/            # 业务服务
│   └── TodoService.ts
├── stores/              # Zustand Stores
│   └── useAppStore.ts
├── types/               # TypeScript 类型
│   ├── todo.ts
│   └── user.ts
├── pages/               # 页面组件
│   ├── TodayView.tsx
│   ├── AllTodosView.tsx
│   └── SettingsView.tsx
├── styles/              # 全局样式
│   └── globals.css
├── App.tsx
└── main.tsx
```

---

## 审查标准（供参考）

当 GLM 提交代码后，我会按以下标准审查：

### 1. 功能正确性（2分）
- ✅ 所有功能按需求实现
- ✅ 边界情况处理正确
- ✅ 错误处理完善

### 2. 代码质量（2分）
- ✅ 代码结构清晰，模块化好
- ✅ 命名规范，易读易维护
- ✅ 无重复代码
- ✅ 注释充分

### 3. 安全性（2分）
- ✅ 无 XSS/CSRF 漏洞
- ✅ 输入验证完善
- ✅ 敏感信息不泄露

### 4. 性能（2分）
- ✅ 无性能瓶颈
- ✅ 合理使用缓存
- ✅ 避免不必要的重渲染

### 5. 测试覆盖（2分）
- ✅ 单元测试覆盖率 ≥ 70%
- ✅ 关键路径有测试
- ✅ 边界情况有测试

---

## 下一步

等 GLM 的 API 恢复后，请让 GLM：

1. **执行 T001**: 按照上面的参考实现初始化项目
2. **提交代码**: 将代码提交到 Git 仓库
3. **请求审查**: 将代码发给我审查

我会按照上面的模板给出详细的审查报告。

**需要我现在开始执行 T001 吗？** 或者你想等 GLM 恢复后再开始？