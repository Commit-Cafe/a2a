```json
[
  {
    "task_id": "T001",
    "title": "搭建 HTML 基础结构和 Canvas 初始化",
    "description": "创建 snake-game.html 文件，完成 HTML5 文档结构、Canvas 元素、分数显示区域、游戏结束界面。\
\
交付物：\
- <!DOCTYPE html> 声明\
- <html lang=\\"zh-CN\\">\
- <head> 包含 charset、viewport、title\
- <body> 包含：\
  - Canvas 画布 (#gameCanvas)\
  - 分数显示区域 (#scoreDisplay)\
  - 游戏结束界面 (#gameOverScreen，默认隐藏）\
  - 重新开始按钮 (#restartBtn)\
\
验收标准：\
- 文件可在浏览器中打开\
- Canvas 元素正常显示\
- 页面标题为「贪吃蛇」",
    "dependencies": [],
    "category": "frontend",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T002",
    "title": "编写 CSS 全局样式和响应式布局",
    "description": "在 <style> 标签中实现全局样式、响应式布局、动画效果。\
\
实现内容：\
- CSS Reset（* { margin: 0; padding: 0; box-sizing: border-box; }）\
- body 样式（字体、背景色、居中布局）\
- Canvas 样式（边框、阴影、居中）\
- 分数显示样式（字体大小、颜色、位置）\
- 游戏结束界面样式（居中、半透明背景）\
- 响应式媒体查询（@media (max-width: 768px)）\
- 动画效果（@keyframes shake、fadeIn、floatingText）\
\
验收标准：\
- 页面在桌面端（≥800px）和移动端（320-767px）显示正常\
- Canvas 居中显示，有边框和阴影\
- 游戏结束界面默认隐藏，显示时居中",
    "dependencies": ["T001"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T003",
    "title": "实现全局状态和画布初始化",
    "description": "在 <script> 标签中实现全局状态对象和画布初始化函数。\
\
实现内容：\
```javascript\
const state = {\
  snake: [{ x: 5, y: 5 }, { x: 4, y: 5 }, { x: 3, y: 5 }],\
  food: { x: 10, y: 10 },\
  direction: 'right',\
  score: 0,\
  highScore: 0,\
  isRunning: false,\
  isGameOver: false,\
  speed: 150,\
  lastMoveTime: 0,\
  gridSize: 20,\
  cols: 20,\
  rows: 20\
};\
\
let directionQueue = [];\
\
function setupCanvas() {\
  // 画布自适应屏幕\
  // 计算 cols 和 rows\
  // 设置 canvas.width 和 canvas.height\
}\
```\
\
验收标准：\
- state 对象包含所有必要字段\
- setupCanvas() 正确计算画布尺寸\
- 画布宽度不超过屏幕宽度\
- 移动端和桌面端都能正常显示",
    "dependencies": ["T001"],
    "category": "frontend",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T004",
    "title": "实现游戏循环和渲染函数",
    "description": "实现基于 requestAnimationFrame 的游戏循环和 Canvas 渲染函数。\
\
实现内容：\
```javascript\
let lastMoveTime = 0;\
\
function gameLoop(timestamp) {\
  if (!state.isRunning) return;\
  \
  // 使用累计时间控制移动频率\
  if (timestamp - lastMoveTime >= state.speed) {\
    update();\
    lastMoveTime = timestamp;\
  }\
  \
  // 每帧都渲染\
  render();\
  \
  requestAnimationFrame(gameLoop);\
}\
\
function render() {\
  // 清空画布\
  // 绘制蛇（蛇头和身体颜色不同）\
  // 绘制食物（圆形）\
}\
\
function update() {\
  moveSnake();\
  checkCollision();\
}\
```\
\
验收标准：\
- 游戏循环使用 requestAnimationFrame\
- 使用累计时间控制移动频率\
- 蛇和食物正确绘制在 Canvas 上\
- 蛇头颜色与身体不同\
- 食物为圆形",
    "dependencies": ["T003"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T005",
    "title": "实现蛇的移动和生长逻辑",
    "description": "实现蛇的移动、方向控制、吃食物生长逻辑。\
\
实现内容：\
```javascript\
function moveSnake() {\
  // 从输入队列消费一个方向\
  if (directionQueue.length > 0) {\
    state.direction = directionQueue.shift();\
  }\
  \
  const head = { ...state.snake[0] };\
  \
  switch (state.direction) {\
    case 'up': head.y--; break;\
    case 'down': head.y++; break;\
    case 'left': head.x--; break;\
    case 'right': head.x++; break;\
  }\
  \
  state.snake.unshift(head);\
  \
  // 吃到食物 → 不删尾巴（蛇就变长了）\
  if (head.x === state.food.x && head.y === state.food.y) {\
    state.score += 10;\
    generateFood();\
    updateSpeed();\
    showFloatingText('+10');\
    checkMilestone();\
  } else {\
    // 没吃到 → 删尾巴\
    state.snake.pop();\
  }\
}\
```\
\
验收标准：\
- 蛇持续向当前方向移动\
- 吃到食物后身体增长 1 格\
- 身体跟随蛇头移动\
- 身体不会断开\
- 吃到食物后分数增加 10",
    "dependencies": ["T004"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T006",
    "title": "实现食物生成和碰撞检测",
    "description": "实现食物随机生成和碰撞检测（撞墙、撞自己）。\
\
实现内容：\
```javascript\
function generateFood() {\
  let newFood;\
  do {\
    newFood = {\
      x: Math.floor(Math.random() * state.cols),\
      y: Math.floor(Math.random() * state.rows)\
    };\
  } while (state.snake.some(seg => seg.x === newFood.x && seg.y === newFood.y));\
  \
  state.food = newFood;\
}\
\
function checkCollision() {\
  const head = state.snake[0];\
  \
  // 撞墙\
  if (head.x < 0 || head.x >= state.cols || head.y < 0 || head.y >= state.rows) {\
    gameOver();\
    return;\
  }\
  \
  // 撞自己\
  for (let i = 1; i < state.snake.length; i++) {\
    if (head.x === state.snake[i].x && head.y === state.snake[i].y) {\
      gameOver();\
      return;\
    }\
  }\
}\
```\
\
验收标准：\
- 食物随机出现在空白格子\
- 食物不与蛇身重叠\
- 蛇吃到食物后立即消失并重新生成\
- 撞墙游戏结束\
- 撞到自己身体游戏结束\
- 碰撞检测准确无误",
    "dependencies": ["T005"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T007",
    "title": "实现键盘输入处理和输入队列",
    "description": "实现键盘控制（方向键 + WASD）和输入队列（防止同一帧多次改方向）。\
\
实现内容：\
```javascript\
function handleKeyboard() {\
  document.addEventListener('keydown', (e) => {\
    const map = {\
      ArrowUp: 'up', ArrowDown: 'down',\
      ArrowLeft: 'left', ArrowRight: 'right',\
      w: 'up', s: 'down', a: 'left', d: 'right'\
    };\
    \
    const newDir = map[e.key];\
    if (!newDir) return;\
    \
    // 获取队列中最后一个方向，或当前方向\
    const lastDir = directionQueue.length > 0 \
      ? directionQueue[directionQueue.length - 1] \
      : state.direction;\
    \
    // 防止反向移动\
    const opposites = { up: 'down', down: 'up', left: 'right', right: 'left' };\
    if (newDir !== opposites[lastDir] && newDir !== lastDir) {\
      directionQueue.push(newDir);\
    }\
    \
    // 开始游戏\
    if (!state.isRunning && !state.isGameOver) {\
      startGame();\
    }\
  });\
}\
```\
\
验收标准：\
- 支持方向键（↑↓←→）控制\
- 支持 WASD 键控制\
- 不能 180° 掉头\
- 防止同一帧多次改方向\
- 按任意方向键开始游戏",
    "dependencies": ["T005"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T008",
    "title": "实现分数系统和自动加速",
    "description": "实现分数显示、自动加速、里程碑提示功能。\
\
实现内容：\
```javascript\
function updateScore() {\
  document.getElementById('scoreDisplay').textContent = `分数: ${state.score}`;\
}\
\
function updateSpeed() {\
  // 每 50 分加速一次\
  const speedLevel = Math.floor(state.score / 50);\
  state.speed = Math.max(50, 150 - speedLevel * 10);\
}\
\
function checkMilestone() {\
  if (state.score % 100 === 0 && state.score > 0) {\
    showFloatingText(`${state.score} 分！`);\
  }\
}\
```\
\
验收标准：\
- 吃到食物 +10 分\
- 分数实时显示\
- 初始速度 150ms/格\
- 每 50 分加速一次（-10ms/格）\
- 最高速度 50ms/格\
- 每到 100 分有里程碑提示",
    "dependencies": ["T006"],
    "category": "frontend",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T009",
    "title": "实现触摸控制和禁止页面滚动",
    "description": "实现移动端触摸滑动控制和禁止页面滚动。\
\
实现内容：\
```javascript\
function handleTouch() {\
  const canvas = document.getElementById('gameCanvas');\
  let touchStartX, touchStartY;\
  \
  canvas.addEventListener('touchstart', (e) => {\
    touchStartX = e.touches[0].clientX;\
    touchStartY = e.touches[0].clientY;\
  });\
  \
  canvas.addEventListener('touchend', (e) => {\
    const dx = e.changedTouches[0].clientX - touchStartX;\
    const dy = e.changedTouches[0].clientY - touchStartY;\
    \
    let newDir;\
    if (Math.abs(dx) > Math.abs(dy)) {\
      newDir = dx > 0 ? 'right' : 'left';\
    } else {\
      newDir = dy > 0 ? 'down' : 'up';\
    }\
    \
    // 使用输入队列\
    const lastDir = directionQueue.length > 0 \
      ? directionQueue[directionQueue.length - 1] \
      : state.direction;\
    \
    const opposites = { up: 'down', down: 'up', left: 'right', right: 'left' };\
    if (newDir !== opposites[lastDir] && newDir !== lastDir) {\
      directionQueue.push(newDir);\
    }\
    \
    if (!state.isRunning && !state.isGameOver) {\
      startGame();\
    }\
  });\
  \
  // 禁止页面滚动\
  document.addEventListener('touchmove', (e) => e.preventDefault(), { passive: false });\
}\
```\
\
验收标准：\
- 上滑：蛇向上\
- 下滑：蛇向下\
- 左滑：蛇向左\
- 右滑：蛇向右\
- 触摸时页面不滚动\
- 滑动控制灵敏",
    "dependencies": ["T007"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T010",
    "title": "实现飘字动画和视觉反馈",
    "description": "实现吃食物时的飘字动画（+10）和里程碑提示。\
\
实现内容：\
```javascript\
function showFloatingText(text) {\
  const floatingText = document.createElement('div');\
  floatingText.className = 'floating-text';\
  floatingText.textContent = text;\
  floatingText.style.left = `${state.food.x * state.gridSize}px`;\
  floatingText.style.top = `${state.food.y * state.gridSize}px`;\
  \
  document.body.appendChild(floatingText);\
  \
  setTimeout(() => {\
    floatingText.remove();\
  }, 1000);\
}\
```\
\
CSS 动画：\
```css\
.floating-text {\
  position: absolute;\
  color: #4ade80;\
  font-size: 20px;\
  font-weight: bold;\
  animation: floatUp 1s ease-out;\
  pointer-events: none;\
}\
\
@keyframes floatUp {\
  from { transform: translateY(0); opacity: 1; }\
  to { transform: translateY(-50px); opacity: 0; }\
}\
```\
\
验收标准：\
- 吃到食物时有 +10 飘字动画\
- 飘字从食物位置向上飘动\
- 动画持续 1 秒后消失\
- 每到 100 分有里程碑提示",
    "dependencies": ["T008"],
    "category": "frontend",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T011",
    "title": "实现游戏结束界面和最高分保存",
    "description": "实现游戏结束逻辑、闪红抖动效果、最高分保存和显示。\
\
实现内容：\
```javascript\
function gameOver() {\
  state.isRunning = false;\
  state.isGameOver = true;\
  \
  // 闪红 + 抖动效果\
  const canvas = document.getElementById('gameCanvas');\
  canvas.classList.add('shake');\
  setTimeout(() => canvas.classList.remove('shake'), 300);\
  \
  // 保存最高分\
  if (state.score > state.highScore) {\
    state.highScore = state.score;\
    try {\
      localStorage.setItem('snake_high_score', state.highScore);\
    } catch (e) {\
      console.error('无法保存最高分', e);\
    }\
    showGameOverScreen(true);\
  } else {\
    showGameOverScreen(false);\
  }\
}\
\
function showGameOverScreen(isNewRecord) {\
  const screen = document.getElementById('gameOverScreen');\
  screen.style.display = 'flex';\
  \
  const scoreText = document.getElementById('finalScore');\
  scoreText.textContent = `本局分数: ${state.score}`;\
  \
  const highScoreText = document.getElementById('highScoreDisplay');\
  highScoreText.textContent = `最高分: ${state.highScore}`;\
  \
  if (isNewRecord) {\
    const recordText = document.getElementById('newRecordText');\
    recordText.style.display = 'block';\
    recordText.textContent = '🎉 新纪录！';\
  }\
}\
\
function restartGame() {\
  state.snake = [{ x: 5, y: 5 }, { x: 4, y: 5 }, { x: 3, y: 5 }];\
  state.direction = 'right';\
  state.score = 0;\
  state.speed = 150;\
  state.lastMoveTime = 0;\
  state.isGameOver = false;\
  directionQueue = [];\
  generateFood();\
  hideGameOverScreen();\
  startGame();\
}\
```\
\
验收标准：\
- 碰撞时蛇闪红 + 抖动（0.3 秒）\
- 显示本局分数和历史最高分\
- 打破最高分时显示"新纪录！"\
- 使用 LocalStorage 保存最高分\
- 点击"重新开始"按钮立即重启\
- 无确认弹窗",
    "dependencies": ["T006", "T008"],
    "category": "frontend",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T012",
    "title": "实现初始化和游戏启动逻辑",
    "description": "实现应用初始化、游戏启动、加载最高分等功能。\
\
实现内容：\
```javascript\
function init() {\
  setupCanvas();\
  handleKeyboard();\
  handleTouch();\
  \
  // 加载最高分\
  try {\
    state.highScore = parseInt(localStorage.getItem('snake_high_score') || '0');\
  } catch (e) {\
    console.error('无法加载最高分', e);\
  }\
  \
  generateFood();\
  render();\
  \
  // 绑定重新开始按钮\
  document.getElementById('restartBtn').addEventListener('click', restartGame);\
  \
  // 显示开始提示\
  showStartHint();\
}\
\
function startGame() {\
  state.isRunning = true;\
  state.lastMoveTime = performance.now();\
  requestAnimationFrame(gameLoop);\
  hideStartHint();\
}\
\
function showStartHint() {\
  // 显示"按任意方向键开始"提示\
}\
\
function hideStartHint() {\
  // 隐藏开始提示\
}\
\
document.addEventListener('DOMContentLoaded', init);\
```\
\
验收标准：\
- 页面加载后自动初始化\
- 画布自适应屏幕\
- 从 LocalStorage 加载最高分\
- 显示"按任意方向键开始"提示\
- 按任意方向键开始游戏\
- 重新开始按钮正常工作",
    "dependencies": ["T011"],
    "category": "frontend",
    "estimated_complexity": "low"
  },
  {
    "task_id": "T013",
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
- 键盘控制正常\
- 触摸控制正常\
- 动画流畅\
- LocalStorage 正常工作\
- 响应式布局\
\
验收标准：\
- 所有目标浏览器测试通过\
- 移动端触摸操作流畅\
- 无明显样式差异\
- 无控制台报错",
    "dependencies": ["T012"],
    "category": "test",
    "estimated_complexity": "medium"
  },
  {
    "task_id": "T014",
    "title": "性能优化和最终验收",
    "description": "优化应用性能，确保满足性能指标，进行最终验收。\
\
优化内容：\
- 使用 requestAnimationFrame 优化动画\
- 减少不必要的 DOM 操作\
- 优化 Canvas 绘制性能\
- 检查内存泄漏\
\
性能测试：\
- 游戏帧率（目标 ≥ 30 FPS）\
- 按键/触摸响应延迟（目标 < 50ms）\
- 页面加载时间（目标 < 2 秒）\
- 内存占用（目标 < 50 MB）\
- 文件大小（目标 < 50 KB）\
\
最终验收：\
- 所有 P0 功能完整实现\
- 移动端触摸控制流畅\
- 游戏帧率 ≥ 30 FPS\
- 页面加载时间 < 2 秒\
- 用户可以立即上手，无需教程\
- 分数反馈有成就感\
\
验收标准：\
- 所有性能指标达标\
- Chrome DevTools Performance 分析无明显瓶颈\
- 所有 P0 功能验收标准通过",
    "dependencies": ["T013"],
    "category": "test",
    "estimated_complexity": "medium"
  }
]
```