# 在线待办事项应用 - 技术决策文档 (TDD)

**文档版本**: v3.0 Final  
**创建日期**: 2024年  
**决策参与方**: Claude (架构师) + GLM (技术评审)  
**决策状态**: ✅ 已确认

---

## 执行摘要

经过三轮深度技术评审，我们最终确定采用**渐进式 Serverless 架构**，以 React + Supabase Cloud 为核心技术栈，通过 Repository 组合模式实现离线优先的数据同步策略。该方案在开发速度、成本控制、技术风险之间取得了最佳平衡。

**核心决策**：
- ✅ 前端：React 18 + TypeScript + TailwindCSS + shadcn/ui
- ✅ 后端：Supabase Cloud（官方托管，非自建）
- ✅ 数据库：PostgreSQL 14+
- ✅ 架构模式：Repository 组合模式 + 离线优先
- ✅ 部署策略：Vercel (MVP) → 阿里云 OSS (标准版)

---

## 1. 最终技术栈

### 1.1 前端技术栈

| 类别 | 技术选型 | 版本 | 选择理由 |
|------|---------|------|---------|
| **包管理器** | pnpm | 8.x | 磁盘空间节省 50%+，中国开发者主流选择 |
| **构建工具** | Vite | 5.x | 开发体验优秀，HMR 速度快，构建产物小 |
| **前端框架** | React | 18.x | 生态最成熟，shadcn/ui 支持，招聘容易 |
| **类型系统** | TypeScript | 5.x | 类型安全，减少运行时错误 |
| **样式方案** | TailwindCSS | 3.x | 可定制性强，无运行时成本，开发效率高 |
| **组件库** | shadcn/ui | latest | 基于 Radix UI，可复制源码，完全可控 |
| **状态管理** | Zustand | 4.x | 轻量级（3KB），API 简洁，无 Provider 嵌套 |
| **数据获取** | TanStack Query | 5.x | 离线优先支持，乐观更新，自动重试 |
| **虚拟滚动** | TanStack Virtual | 3.x | 大列表性能优化（1000+ 任务） |
| **动画库** | Framer Motion | 11.x | 声明式动画，性能好，API 友好 |
| **表单处理** | React Hook Form | 7.x | 性能优秀，非受控组件，减少重渲染 |
| **日期处理** | date-fns | 3.x | 轻量级（相比 moment.js），Tree-shakable |
| **日期解析** | chrono-node | 2.x | 自然语言日期解析（"明天""下周一"） |
| **路由** | React Router | 6.x | 标准路由方案 |

### 1.2 后端技术栈

| 类别 | 技术选型 | 版本 | 选择理由 |
|------|---------|------|---------|
| **BaaS 平台** | Supabase Cloud | - | 官方托管，零运维，免费额度充足 |
| **数据库** | PostgreSQL | 14+ | 关系型数据模型，事务支持，成熟稳定 |
| **认证服务** | Supabase Auth (GoTrue) | - | 开箱即用，支持邮箱/手机号/OAuth |
| **实时同步** | Supabase Realtime | - | WebSocket 实时订阅，多设备同步 |
| **对象存储** | Supabase Storage | - | 用户头像、任务附件（标准版+） |
| **API 层** | PostgREST | - | 自动生成 REST API，Row Level Security |

### 1.3 开发工具链

| 类别 | 技术选型 | 版本 | 选择理由 |
|------|---------|------|---------|
| **单元测试** | Vitest | 1.x | Vite 原生支持，速度快，API 兼容 Jest |
| **组件测试** | Testing Library | 14.x | 用户行为驱动测试，最佳实践 |
| **E2E 测试** | Playwright | 1.x | 跨浏览器支持，录制功能强大 |
| **错误追踪** | Sentry | 7.x | 生产环境错误监控，国内可用 |
| **代码规范** | ESLint + Prettier | latest | 代码质量保证 |
| **提交规范** | commitlint + husky | latest | Git 提交规范，自动生成 changelog |
| **版本管理** | changesets | latest | 语义化版本管理 |

### 1.4 部署方案

| 阶段 | 前端部署 | 后端部署 | 月成本 |
|------|---------|---------|-------|
| **MVP** | Vercel 免费版 | 无后端 | ¥0 |
| **标准版初期** | Vercel 免费版 | Supabase Cloud 免费版 | ¥0 |
| **标准版中期** | 阿里云 OSS + CDN | Supabase Cloud Pro | ¥200-300 |
| **标准版后期** | 阿里云 OSS + CDN | Supabase Cloud Pro | ¥300-500 |
| **企业版** | 阿里云 OSS + CDN | Supabase 自建 (4核8G) | ¥1000+ |

---

## 2. 架构设计

### 2.1 整体架构图

```
┌─────────────────────────────────────────────────────────┐
│                      用户浏览器                           │
│  ┌───────────────────────────────────────────────────┐  │
│  │   React SPA (PWA Lite)                            │  │
│  │  ┌─────────────────────────────────────────────┐  │  │
│  │  │  Presentation Layer (UI 层)                 │  │  │
│  │  │  - shadcn/ui Components                     │  │  │
│  │  │  - Framer Motion Animations                 │  │  │
│  │  │  - Responsive Layout (Mobile First)         │  │  │
│  │  └─────────────────────────────────────────────┘  │  │
│  │  ┌─────────────────────────────────────────────┐  │  │
│  │  │  State Management Layer (状态层)            │  │  │
│  │  │  - Zustand (Global State)                   │  │  │
│  │  │  - TanStack Query (Server State)            │  │  │
│  │  │  - React Hook Form (Form State)             │  │  │
│  │  └─────────────────────────────────────────────┘  │  │
│  │  ┌─────────────────────────────────────────────┐  │  │
│  │  │  Business Logic Layer (业务层)              │  │  │
│  │  │  ┌─────────────────────────────────────┐    │  │  │
│  │  │  │  TodoService (组合模式) ⭐           │    │  │  │
│  │  │  │  ┌──────────┐  ┌──────────┐         │    │  │  │
│  │  │  │  │ Local    │  │ Remote   │         │    │  │  │
│  │  │  │  │ Repo     │  │ Repo     │         │    │  │  │
│  │  │  │  └──────────┘  └──────────┘         │    │  │  │
│  │  │  │  ┌──────────────────────┐           │    │  │  │
│  │  │  │  │  SyncQueue           │           │    │  │  │
│  │  │  │  │  - 离线队列           │           │    │  │  │
│  │  │  │  │  - 冲突解决           │           │    │  │  │
│  │  │  │  │  - 自动重试           │           │    │  │  │
│  │  │  │  └──────────────────────┘           │    │  │  │
│  │  │  └─────────────────────────────────────┘    │  │  │
│  │  │  ┌─────────────────────────────────────┐    │  │  │
│  │  │  │  DataMigration (数据迁移)           │    │  │  │
│  │  │  └─────────────────────────────────────┘    │  │  │
│  │  └─────────────────────────────────────────────┘  │  │
│  │  ┌─────────────────────────────────────────────┐  │  │
│  │  │  Data Layer (数据层)                        │  │  │
│  │  │  - IndexedDB (Dexie.js)                     │  │  │
│  │  │  - localStorage (配置/偏好)                 │  │  │
│  │  └─────────────────────────────────────────────┘  │  │
│  └───────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────┘
         ↓ HTTPS (标准版起)
┌─────────────────────────────────────────────────────────┐
│          Supabase Cloud (官方托管) ⭐                     │
│  ┌───────────────────────────────────────────────────┐  │
│  │  Kong API Gateway                                 │  │
│  └───────────────────────────────────────────────────┘  │
│  ┌───────────────────────────────────────────────────┐  │
│  │  GoTrue (认证服务)                                │  │
│  │  - 邮箱/手机号登录                                │  │
│  │  - JWT Token 管理                                 │  │
│  │  - Session 管理                                   │  │
│  └───────────────────────────────────────────────────┘  │
│  ┌───────────────────────────────────────────────────┐  │
│  │  PostgREST (自动生成 REST API)                    │  │
│  │  - Row Level Security (RLS)                       │  │
│  │  - 自动 CRUD API                                  │  │
│  └───────────────────────────────────────────────────┘  │
│  ┌───────────────────────────────────────────────────┐  │
│  │  Realtime (实时订阅)                              │  │
│  │  - WebSocket 连接                                 │  │
│  │  - 多设备实时同步                                 │  │
│  │  - Presence (在线状态)                            │  │
│  └───────────────────────────────────────────────────┘  │
│  ┌───────────────────────────────────────────────────┐  │
│  │  PostgreSQL 14+                                   │  │
│  │  - todos 表                                       │  │
│  │  - tags 表                                        │  │
│  │  - todo_tags 表 (M:N)                            │  │
│  │  - users 表                                       │  │
│  └───────────────────────────────────────────────────┘  │
│  ┌───────────────────────────────────────────────────┐  │
│  │  Storage (对象存储)                               │  │
│  │  - 用户头像                                       │  │
│  │  - 任务附件 (标准版+)                            │  │
│  └───────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────┘
         ↓
┌─────────────────────────────────────────────────────────┐
│              第三方服务（按需接入）                       │
│  - 节假日 API (timor.tech)                              │
│  - 短信服务（阿里云 SMS）                                │
│  - 错误追踪 (Sentry)                                    │
│  - 用户分析 (百度统计/51.la)                            │
└─────────────────────────────────────────────────────────┘
```

### 2.2 核心模块设计

#### 2.2.1 TodoService（组合模式）⭐

**关键设计决策**：不是"选择"本地或远端 Repository，而是**组合使用**，实现离线优先。

```typescript
// src/services/TodoService.ts

export class TodoService {
  constructor(
    private localRepo: LocalStorageRepository,      // 始终存在
    private remoteRepo: SupabaseRepository | null,  // 标准版才有
    private syncQueue: SyncQueue                    // 同步队列
  ) {}

  // 读取：本地优先，后台同步
  async getAll(userId: string): Promise<Todo[]> {
    // 1. 立即返回本地数据（0 延迟）
    const localTodos = await this.localRepo.getAll(userId);
    
    // 2. 如果有远端且在线，后台同步（不阻塞 UI）
    if (this.remoteRepo && navigator.onLine) {
      this.syncInBackground(userId).catch(err => {
        console.error('Background sync failed:', err);
      });
    }
    
    return localTodos;
  }

  // 写入：本地优先，队列同步
  async create(todo: CreateTodoDto): Promise<Todo> {
    // 1. 先写本地（保证不丢失）
    const created = await this.localRepo.create({
      ...todo,
      syncStatus: 'pending', // 标记为待同步
    });
    
    // 2. 加入同步队列（后台处理）
    if (this.remoteRepo) {
      this.syncQueue.enqueue({
        action: 'create',
        entity: 'todo',
        data: created,
        retryCount: 0,
        maxRetries: 3,
      });
    }
    
    return created;
  }

  // 后台同步逻辑
  private async syncInBackground(userId: string): Promise<void> {
    if (!this.remoteRepo) return;
    
    // 1. 拉取远端更新
    const remoteTodos = await this.remoteRepo.getAll(userId);
    const localTodos = await this.localRepo.getAll(userId);
    
    // 2. 三向合并（本地、远端、上次同步点）
    const merged = this.mergeChanges(localTodos, remoteTodos);
    
    // 3. 更新本地
    await this.localRepo.batchUpdate(merged.toUpdate);
    
    // 4. 推送本地未同步的更改
    const pendingChanges = localTodos.filter(t => t.syncStatus === 'pending');
    for (const change of pendingChanges) {
      await this.remoteRepo.upsert(change);
      await this.localRepo.update(change.id, { syncStatus: 'synced' });
    }
  }

  // 字段级冲突解决
  private mergeChanges(local: Todo[], remote: Todo[]): MergeResult {
    // 实现字段级 Last-Write-Wins 策略
    // 详见 2.2.3 节
  }
}
```

#### 2.2.2 Repository 接口

```typescript
// src/repositories/TodoRepository.ts

export interface Todo {
  id: string;
  userId: string;
  parentId: string | null;
  title: string;
  notes: string;
  priority: 0 | 1 | 2; // 低/中/高
  sortOrder: number;
  dueDate: Date | null;
  completedAt: Date | null;
  deletedAt: Date | null;
  createdAt: Date;
  updatedAt: Date;
  
  // 字段级时间戳（用于冲突解决）
  titleUpdatedAt: Date;
  notesUpdatedAt: Date;
  completedAtUpdatedAt: Date;
  
  // 同步状态
  syncStatus: 'synced' | 'pending' | 'conflict';
}

export interface TodoRepository {
  // 查询
  getAll(userId: string): Promise<Todo[]>;
  getById(id: string): Promise<Todo | null>;
  getByDate(userId: string, date: Date): Promise<Todo[]>;
  
  // 写入
  create(todo: Omit<Todo, 'id' | 'createdAt' | 'updatedAt'>): Promise<Todo>;
  update(id: string, data: Partial<Todo>): Promise<Todo>;
  delete(id: string): Promise<void>;
  
  // 批量操作
  batchUpdate(updates: Array<{ id: string; data: Partial<Todo> }>): Promise<void>;
  batchUpsert(todos: Todo[]): Promise<void>;
  
  // 排序
  reorder(userId: string, todoIds: string[]): Promise<void>;
}
```

#### 2.2.3 冲突解决策略

```typescript
// src/lib/conflict-resolver.ts

export function mergeTodos(local: Todo, remote: Todo): Todo {
  return {
    id: local.id,
    userId: local.userId,
    
    // 每个字段取最新的版本（字段级 Last-Write-Wins）
    title: local.titleUpdatedAt > remote.titleUpdatedAt
      ? local.title
      : remote.title,
    
    notes: local.notesUpdatedAt > remote.notesUpdatedAt
      ? local.notes
      : remote.notes,
    
    completedAt: local.completedAtUpdatedAt > remote.completedAtUpdatedAt
      ? local.completedAt
      : remote.completedAt,
    
    // 优先级、截止日期等同理
    priority: local.updatedAt > remote.updatedAt ? local.priority : remote.priority,
    dueDate: local.updatedAt > remote.updatedAt ? local.dueDate : remote.dueDate,
    
    // 元数据取最新
    updatedAt: local.updatedAt > remote.updatedAt ? local.updatedAt : remote.updatedAt,
    createdAt: local.createdAt, // 创建时间不变
    
    // 同步状态
    syncStatus: 'synced',
  };
}
```

#### 2.2.4 数据迁移模块

```typescript
// src/lib/migration.ts

export class DataMigration {
  async migrateToCloud(userId: string): Promise<MigrationResult> {
    // 1. 检查是否已迁移
    if (localStorage.getItem('migration_status') === 'completed') {
      return { success: true, migratedCount: 0 };
    }

    // 2. 读取本地所有任务
    const localTodos = await this.localRepo.getAll('local-user');
    
    if (localTodos.length === 0) {
      this.markMigrationCompleted();
      return { success: true, migratedCount: 0 };
    }

    // 3. 转换数据格式（替换用户 ID）
    const todosToMigrate = localTodos.map(todo => ({
      ...todo,
      userId: userId,
      migratedFrom: 'localStorage',
      migratedAt: new Date().toISOString(),
    }));

    // 4. 批量写入云端（使用 upsert 避免重复）
    await this.remoteRepo.batchUpsert(todosToMigrate);

    // 5. 验证迁移完整性
    const remoteTodos = await this.remoteRepo.getAll(userId);
    if (remoteTodos.length < localTodos.length) {
      return { success: false, error: '迁移数量不匹配' };
    }

    // 6. 标记迁移完成（不删除本地数据，保留 30 天作为备份）
    this.markMigrationCompleted();
    
    return { success: true, migratedCount: localTodos.length };
  }

  private markMigrationCompleted(): void {
    localStorage.setItem('migration_status', 'completed');
    localStorage.setItem('migration_date', new Date().toISOString());
    localStorage.setItem('migration_backup_expires', 
      new Date(Date.now() + 30 * 24 * 60 * 60 * 1000).toISOString()
    );
  }
}
```

### 2.3 数据库设计

```sql
-- 用户表
CREATE TABLE users (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email VARCHAR(255) UNIQUE,
  phone VARCHAR(20) UNIQUE,
  nickname VARCHAR(100),
  avatar_url TEXT,
  settings JSONB DEFAULT '{}',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 任务表
CREATE TABLE todos (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  parent_id UUID REFERENCES todos(id) ON DELETE CASCADE,
  title VARCHAR(200) NOT NULL,
  notes TEXT,
  priority SMALLINT DEFAULT 1 CHECK (priority IN (0, 1, 2)),
  sort_order INTEGER NOT NULL DEFAULT 0,
  due_date TIMESTAMPTZ,
  completed_at TIMESTAMPTZ,
  deleted_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  
  -- 字段级时间戳（用于冲突解决）
  title_updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  notes_updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  completed_at_updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 标签表
CREATE TABLE tags (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  name VARCHAR(50) NOT NULL,
  color VARCHAR(7) DEFAULT '#3B82F6',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE(user_id, name)
);

-- 任务-标签关联表
CREATE TABLE todo_tags (
  todo_id UUID REFERENCES todos(id) ON DELETE CASCADE,
  tag_id UUID REFERENCES tags(id) ON DELETE CASCADE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  PRIMARY KEY (todo_id, tag_id)
);

-- 关键索引
CREATE INDEX idx_todos_user_id ON todos(user_id);
CREATE INDEX idx_todos_due_date ON todos(due_date) WHERE deleted_at IS NULL;
CREATE INDEX idx_todos_sort_order ON todos(user_id, sort_order);
CREATE INDEX idx_todos_parent_id ON todos(parent_id) WHERE parent_id IS NOT NULL;
CREATE INDEX idx_todos_completed_at ON todos(completed_at) WHERE completed_at IS NOT NULL;

-- Row Level Security (RLS)
ALTER TABLE todos ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can only see their own todos"
  ON todos FOR SELECT
  USING (auth.uid() = user_id);

CREATE POLICY "Users can only insert their own todos"
  ON todos FOR INSERT
  WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can only update their own todos"
  ON todos FOR UPDATE
  USING (auth.uid() = user_id);

CREATE POLICY "Users can only delete their own todos"
  ON todos FOR DELETE
  USING (auth.uid() = user_id);

-- 自动更新 updated_at
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = NOW();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER update_todos_updated_at
  BEFORE UPDATE ON todos
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();
```

---

## 3. 选择此方案的理由

### 3.1 技术决策对比

| 决策点 | 最终选择 | 备选方案 | 选择理由 |
|-------|---------|---------|---------|
| **前端框架** | React 18 | Vue 3 | 生态更成熟，shadcn/ui 只支持 React，招聘容易 |
| **后端方案** | Supabase Cloud | 腾讯云开发 / 自建 Supabase | 避免供应商锁定风险，零运维，免费额度充足 |
| **数据库** | PostgreSQL | MongoDB | 关系型数据模型更适合任务管理（1:N、M:N 关系） |
| **数据层架构** | Repository 组合模式 | 单一 Repository 切换 | 支持离线优先，平滑升级，用户体验好 |
| **PWA 策略** | 不做 PWA | 完整 PWA | iOS 支持差，投入产出比低 |
| **部署方案** | Vercel → 阿里云 OSS | 直接阿里云 | MVP 免备案快速上线，标准版迁移成本低 |

### 3.2 核心优势

#### 3.2.1 开发速度快

- ✅ **MVP 10-14 天交付**：纯前端 + localStorage，无需后端开发
- ✅ **标准版 4-6 周交付**：Supabase Cloud 开箱即用，无需运维
- ✅ **技术栈统一**：前后端都是 TypeScript，学习成本低

#### 3.2.2 成本可控

| 阶段 | 月成本 | 说明 |
|------|-------|------|
| MVP | ¥0 | Vercel 免费版 + 无后端 |
| 标准版初期 | ¥0 | Supabase Cloud 免费版（500MB 数据库 + 50K MAU） |
| 标准版中期 | ¥200-300 | Supabase Cloud Pro + 阿里云 OSS |
| 标准版后期 | ¥300-500 | 用户量增长，但仍在可控范围 |

#### 3.2.3 技术风险低

- ✅ **无供应商锁定**：Supabase 开源，随时可迁移
- ✅ **成熟技术栈**：React、PostgreSQL、TailwindCSS 都是业界标准
- ✅ **社区支持好**：遇到问题容易找到解决方案
- ✅ **人才易招聘**：React 开发者市场供应充足

#### 3.2.4 用户体验优秀

- ✅ **离线优先**：本地数据立即响应，后台同步不阻塞 UI
- ✅ **乐观更新**：操作即时反馈，无需等待服务器响应
- ✅ **冲突解决**：字段级合并，最大程度保留用户数据
- ✅ **平滑升级**：MVP → 标准版数据自动迁移，用户无感知

#### 3.2.5 可扩展性强

- ✅ **渐进式升级**：MVP → 标准版 → 企业版，无需重构
- ✅ **模块化设计**：Repository 模式易于扩展新功能
- ✅ **数据库灵活**：PostgreSQL 支持复杂查询和事务
- ✅ **API 开放**：Supabase 提供 REST API 和 GraphQL

---

## 4. 风险和缓解措施

### 4.1 技术风险

| 风险 | 影响 | 概率 | 缓解措施 |
|------|------|------|---------|
| **Supabase Cloud 国内访问慢** | 用户体验下降 | 中 | 1. 离线优先架构，本地数据立即响应<br>2. 前端部署在阿里云 OSS，只有 API 请求走 Supabase<br>3. 用户量大后迁移到自建 Supabase |
| **数据同步冲突** | 数据丢失或覆盖 | 中 | 1. 字段级冲突解决策略<br>2. 保留冲突记录，用户可手动解决<br>3. 完善的单元测试覆盖冲突场景 |
| **IndexedDB 浏览器兼容性** | 部分用户无法使用 | 低 | 1. 降级到 localStorage<br>2. 提示用户升级浏览器<br>3. 支持 Chrome 90+, Safari 14+, Edge 90+ |
| **数据迁移失败** | 用户数据丢失 | 低 | 1. 迁移前验证数据完整性<br>2. 保留本地备份 30 天<br>3. 提供手动导出