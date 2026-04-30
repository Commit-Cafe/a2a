# 网页版贪吃蛇 - 技术方案设计

基于 PRD 的要求，我提出以下 3 个候选技术方案：

---

## 方案一：原生 Canvas + 面向对象设计 ⭐ **推荐**

### 技术栈

| 层级 | 技术选型 | 说明 |
|------|---------|------|
| **标记语言** | HTML5 | 单页面，Canvas 元素 |
| **样式** | CSS3 | 响应式布局，动画效果 |
| **脚本** | 原生 JavaScript (ES6+) | 面向对象设计，类和模块 |
| **渲染引擎** | Canvas 2D API | 游戏画面绘制 |
| **游戏循环** | requestAnimationFrame | 高性能动画循环 |
| **数据存储** | LocalStorage | 保存最高分 |
| **构建工具** | 无 | 零构建，直接运行 |

### 架构模式

```
单文件架构（snake-game.html）
├─ HTML 结构
│  ├─ Canvas 画布
│  ├─ 分数显示区域
│  ├─ 游戏结束界面
│  └─ 重新开始按钮
│
├─ CSS 样式
│  ├─ 响应式布局
│  ├─ 动画效果（飘字、闪红、抖动）
│  └─ 移动端适配
│
└─ JavaScript 逻辑（面向对象）
   ├─ Game 类（游戏主控制器）
   │  ├─ init() - 初始化
   │  ├─ start() - 开始游戏
   │  ├─ update() - 更新游戏状态
   │  ├─ render() - 渲染画面
   │  └─ gameLoop() - 游戏循环
   │
   ├─ Snake 类（蛇对象）
   │  ├─ move() - 移动
   │  ├─ grow() - 生长
   │  ├─ checkCollision() - 碰撞检测
   │  └─ draw() - 绘制
   │
   ├─ Food 类（食物对象）
   │  ├─ generate() - 生成位置
   │  └─ draw() - 绘制
   │
   ├─ InputHandler 类（输入处理）
   │  ├─ handleKeyboard() - 键盘控制
   │  └─ handleTouch() - 触摸控制
   │
   └─ ScoreManager 类（分数管理）
      ├─ addScore() - 增加分数
      ├─ saveHighScore() - 保存最高分
      └─ showFloatingText() - 飘字动画
```

**核心设计模式**:
- **MVC 模式**: Game 类作为控制器，Snake/Food 作为模型，Canvas 作为视图
- **单例模式**: Game 类全局唯一实例
- **策略模式**: InputHandler 处理不同输入方式

### 代码组织示例

```javascript
// ========== Game 类（主控制器）==========
class Game {
  constructor(canvasId) {
    this.canvas = document.getElementById(canvasId);
    this.ctx = this.canvas.getContext('2d');
    this.snake = new Snake();
    this.food = new Food();
    this.inputHandler = new InputHandler(this);
    this.scoreManager = new ScoreManager();
    this.isRunning = false;
    this.speed = 150; // ms/格
  }
  
  init() {
    this.setupCanvas();
    this.inputHandler.init();
    this.scoreManager.loadHighScore();
  }
  
  start() {
    this.isRunning = true;
    this.gameLoop();
  }
  
  update() {
    this.snake.move();
    if (this.snake.checkCollision(this.food)) {
      this.snake.grow();
      this.scoreManager.addScore(10);
      this.food.generate(this.snake);
      this.updateSpeed();
    }
    if (this.snake.checkSelfCollision() || this.snake.checkWallCollision()) {
      this.gameOver();
    }
  }
  
  render() {
    this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
    this.snake.draw(this.ctx);
    this.food.draw(this.ctx);
  }
  
  gameLoop() {
    if (!this.isRunning) return;
    this.update();
    this.render();
    setTimeout(() => requestAnimationFrame(() => this.gameLoop()), this.speed);
  }
}

// ========== Snake 类 ==========
class Snake {
  constructor() {
    this.body = [
      { x: 5, y: 5 },
      { x: 4, y: 5 },
      { x: 3, y: 5 }
    ];
    this.direction = 'right';
  }
  
  move() { /* ... */ }
  grow() { /* ... */ }
  checkCollision(food) { /* ... */ }
  draw(ctx) { /* ... */ }
}

// ========== Food 类 ==========
class Food {
  constructor() {
    this.position = { x: 10, y: 10 };
  }
  
  generate(snake) { /* ... */ }
  draw(ctx) { /* ... */ }
}

// ========== InputHandler 类 ==========
class InputHandler {
  constructor(game) {
    this.game = game;
  }
  
  init() {
    this.handleKeyboard();
    this.handleTouch();
  }
  
  handleKeyboard() { /* ... */ }
  handleTouch() { /* ... */ }
}

// ========== ScoreManager 类 ==========
class ScoreManager {
  constructor() {
    this.score = 0;
    this.highScore = 0;
  }
  
  addScore(points) { /* ... */ }
  saveHighScore() { /* ... */ }
  showFloatingText(text) { /* ... */ }
}
```

### 优势

| 优势 | 说明 |
|------|------|
| ✅ **代码结构清晰** | 面向对象设计，职责分明 |
| ✅ **易于维护** | 每个类独立，修改不影响其他部分 |
| ✅ **易于扩展** | 添加新功能只需新增类或方法 |
| ✅ **性能优秀** | 原生 Canvas，无框架开销 |
| ✅ **零依赖** | 无需 npm、构建工具 |
| ✅ **调试友好** | Chrome DevTools 直接调试 |
| ✅ **文件体积小** | 预估 15-20 KB |

### 劣势和风险

| 劣势/风险 | 影响 | 缓解措施 |
|----------|------|---------|
| ⚠️ **代码量较大** | 约 500-600 行 | 模块化设计，清晰注释 |
| ⚠️ **需要手动管理状态** | 状态管理复杂 | 使用类属性集中管理 |
| ⚠️ **Canvas 兼容性** | 老旧浏览器不支持 | 目标浏览器都支持，风险低 |

### 预估开发周期

| 阶段 | 工作内容 | 时间 |
|------|---------|------|
| **Day 1 上午** | HTML/CSS 结构 + Game 类框架 | 2h |
| **Day 1 下午** | Snake 类 + Food 类 + 基础游戏循环 | 3h |
| **Day 1 晚上** | InputHandler 类 + 碰撞检测 | 2h |
| **Day 2 上午** | ScoreManager 类 + 飘字动画 | 2h |
| **Day 2 下午** | 移动端适配 + 触摸控制 | 2h |
| **Day 2 晚上** | 测试和优化 | 2h |
| **总计** | - | **13 小时（约 1.5 天）** |

---

## 方案二：原生 Canvas + 函数式设计

### 技术栈

| 层级 | 技术选型 | 说明 |
|------|---------|------|
| **标记语言** | HTML5 | 单页面，Canvas 元素 |
| **样式** | CSS3 | 响应式布局，动画效果 |
| **脚本** | 原生 JavaScript (ES6+) | 函数式编程，纯函数 |
| **渲染引擎** | Canvas 2D API | 游戏画面绘制 |
| **游戏循环** | requestAnimationFrame | 高性能动画循环 |
| **数据存储** | LocalStorage | 保存最高分 |

### 架构模式

```
单文件架构（snake-game.html）
├─ HTML 结构
├─ CSS 样式
└─ JavaScript 逻辑（函数式）
   ├─ 全局状态对象（gameState）
   ├─ 纯函数模块
   │  ├─ moveSnake(state)
   │  ├─ growSnake(state)
   │  ├─ generateFood(state)
   │  ├─ checkCollision(state)
   │  ├─ updateScore(state, points)
   │  └─ render(state, ctx)
   │
   ├─ 副作用函数
   │  ├─ handleInput()
   │  ├─ saveHighScore()
   │  └─ showFloatingText()
   │
   └─ 游戏循环
      └─ gameLoop()
```

**核心设计模式**:
- **函数式编程**: 纯函数，不可变数据
- **状态管理**: 单一状态对象，函数返回新状态

### 优势

| 优势 | 说明 |
|------|------|
| ✅ **代码简洁** | 函数式编程，代码量少 |
| ✅ **易于测试** | 纯函数，输入输出明确 |
| ✅ **状态可预测** | 不可变数据，状态变化清晰 |
| ✅ **文件体积更小** | 预估 12-15 KB |

### 劣势和风险

| 劣势/风险 | 影响 | 缓解措施 |
|----------|------|---------|
| ❌ **扩展性差** | 添加新功能需要修改多处 | 适合 MVP，后续重构 |
| ❌ **状态管理复杂** | 全局状态对象难以维护 | 严格控制状态修改 |
| ❌ **不符合 OOP 习惯** | 大多数开发者习惯 OOP | 需要适应函数式思维 |

### 预估开发周期

**总计**: **10 小时（约 1.2 天）**

---

## 方案三：Canvas + 轻量级游戏引擎（Phaser.js）

### 技术栈

| 层级 | 技术选型 | 说明 |
|------|---------|------|
| **游戏引擎** | Phaser 3 (CDN) | 轻量级 2D 游戏引擎 |
| **标记语言** | HTML5 | 单页面 |
| **样式** | CSS3 | 响应式布局 |
| **脚本** | JavaScript (ES6+) | Phaser 场景和对象 |

### 架构模式

```
单文件架构（snake-game.html）
├─ HTML 结构
├─ CSS 样式
└─ JavaScript 逻辑（Phaser）
   ├─ Phaser 配置
   ├─ MainScene（主场景）
   │  ├─ preload() - 预加载
   │  ├─ create() - 创建对象
   │  └─ update() - 更新逻辑
   │
   └─ 游戏对象
      ├─ Snake（精灵对象）
      └─ Food（精灵对象）
```

### 优势

| 优势 | 说明 |
|------|------|
| ✅ **开发速度快** | 引擎提供现成功能 |
| ✅ **功能丰富** | 物理引擎、粒子系统、音效管理 |
| ✅ **社区支持** | 文档完善，示例丰富 |

### 劣势和风险

| 劣势/风险 | 影响 | 缓解措施 |
|----------|------|---------|
| ❌ **违反零依赖约束** | 需要引入 Phaser.js（~1 MB） | 无法缓解 |
| ❌ **文件体积大** | 总体积 > 1 MB | 无法缓解 |
| ❌ **学习成本** | 需要学习 Phaser API | 查阅文档 |
| ❌ **过度设计** | 简单游戏不需要引擎 | 无法缓解 |

### 预估开发周期

**总计**: **8 小时（约 1 天）**

---

## 方案对比矩阵

| 维度 | 方案一：OOP | 方案二：函数式 | 方案三：Phaser |
|------|-----------|--------------|--------------|
| **符合 PRD 约束** | ✅ 完全符合 | ✅ 完全符合 | ❌ 违反零依赖 |
| **文件大小** | ✅ 15-20 KB | ✅ 12-15 KB | ❌ > 1 MB |
| **开发速度** | ⚠️ 1.5 天 | ✅ 1.2 天 | ✅ 1 天 |
| **代码可维护性** | ✅ 优秀 | ⚠️ 中等 | ✅ 优秀 |
| **扩展性** | ✅ 优秀 | ❌ 差 | ✅ 优秀 |
| **性能** | ✅ 优秀 | ✅ 优秀 | ⚠️ 中等 |
| **学习成本** | ✅ 低 | ⚠️ 中等 | ⚠️ 中等 |
| **团队熟悉度** | ✅ 高 | ⚠️ 中等 | ❌ 低 |
| **风险** | ✅ 低 | ⚠️ 中等 | ❌ 高 |

---

## 最终推荐：方案一（原生 Canvas + 面向对象设计）⭐

### 推荐理由

#### 1. **完全符合 PRD 所有约束**

PRD 明确要求：
- ✅ "纯前端实现，零依赖"
- ✅ "文件大小 < 50 KB"
- ✅ "单文件或少量文件交付"

**方案一完全满足，方案三违反零依赖约束。**

#### 2. **代码可维护性和扩展性最佳**

| 方案 | 可维护性 | 扩展性 | 说明 |
|------|---------|--------|------|
| 方案一 | ✅ 优秀 | ✅ 优秀 | 面向对象，职责分明 |
| 方案二 | ⚠️ 中等 | ❌ 差 | 函数式，扩展困难 |
| 方案三 | ✅ 优秀 | ✅ 优秀 | 但违反约束 |

**方案一在符合约束的前提下，可维护性和扩展性最佳。**

#### 3. **团队熟悉度最高**

- 大多数前端开发者熟悉面向对象编程
- 类和对象的概念清晰易懂
- 无需学习新的编程范式或框架

**方案一学习成本最低，团队可以立即上手。**

#### 4. **性能优秀，无框架开销**

- 原生 Canvas 2D API，性能最优
- 无框架开销，内存占用小
- 游戏循环使用 requestAnimationFrame，流畅度高

**方案一性能与方案二相当，优于方案三。**

#### 5. **适合后续迭代**

PRD 中提到 P1、P2 功能：
- 暂停/继续：在 Game 类中添加 pause() 方法
- 游戏设置：新增 Settings 类
- 视觉优化：在 Snake/Food 类中修改 draw() 方法
- 音效：新增 AudioManager 类

**方案一的面向对象设计，非常适合后续功能扩展。**

#### 6. **开发周期可接受**

| 方案 | 开发周期 | 说明 |
|------|---------|------|
| 方案一 | 1.5 天 | 可接受 |
| 方案二 | 1.2 天 | 略快，但扩展性差 |
| 方案三 | 1 天 | 最快，但违反约束 |

**方案一开发周期 1.5 天，完全符合 PRD 的 1-2 天预期。**

---

## 实施建议

### 方案一的实施步骤

#### Day 1 上午（2h）：搭建基础框架

1. 创建 HTML 结构和 CSS 样式
2. 实现 Game 类框架
3. 实现 Canvas 初始化和响应式适配

#### Day 1 下午（3h）：核心游戏逻辑

1. 实现 Snake 类（移动、生长、绘制）
2. 实现 Food 类（生成、绘制）
3. 实现基础游戏循环

#### Day 1 晚上（2h）：输入和碰撞

1. 实现 InputHandler 类（键盘 + 触摸）
2. 实现碰撞检测（撞墙、撞自己、吃食物）
3. 实现游戏结束逻辑

#### Day 2 上午（2h）：分数和反馈

1. 实现 ScoreManager 类
2. 实现飘字动画
3. 实现里程碑提示
4. 实现最高分保存

#### Day 2 下午（2h）：移动端优化

1. 实现触摸滑动控制
2. 禁止页面滚动
3. 画布自适应屏幕
4. 测试竖屏和横屏

#### Day 2 晚上（2h）：测试和优化

1. 跨浏览器测试
2. 性能优化
3. 代码审查和注释
4. 最终验收

---

## 总结

| 维度 | 方案一 | 方案二 | 方案三 |
|------|--------|--------|--------|
| **推荐度** | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ | ⭐ |
| **符合 PRD** | ✅ | ✅ | ❌ |
| **可维护性** | ✅ | ⚠️ | ✅ |
| **扩展性** | ✅ | ❌ | ✅ |
| **团队熟悉度** | ✅ | ⚠️ | ❌ |
| **开发周期** | ✅ 1.5 天 | ✅ 1.2 天 | ✅ 1 天 |
| **风险** | ✅ 低 | ⚠️ 中 | ❌ 高 |

**最终决策**: 采用**方案一（原生 Canvas + 面向对象设计）**

**理由**: 完全符合 PRD 约束，代码可维护性和扩展性最佳，团队熟悉度高，开发周期可接受，风险最低。

---

**方案状态**: ✅ 已确定  
**下一步**: 立即开始开发，按照 Day 1 任务清单执行