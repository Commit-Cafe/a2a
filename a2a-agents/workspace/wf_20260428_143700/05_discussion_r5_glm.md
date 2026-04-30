已修复落盘。实际改动 3 处：

| 修复 | 改动 |
|------|------|
| 飘字定位 | `canvas.offsetLeft` → `canvas.getBoundingClientRect()` + `position: fixed` |
| 死代码 | 删除 `renderFloatingTexts()` 空函数及其在 gameLoop 中的调用 |
| 未使用变量 | 删除 `floatingTexts = []` 和 `flashTimer = 0` |

文件大小从 15.5 KB → **15.2 KB**（改小了）。

最终磁盘状态：

```
projects/todo-app/todo-app.html      — 15.7 KB ✅
projects/snake-game/snake-game.html  — 15.2 KB ✅（已修复）
```

两个项目均已完成。浏览器打开即用。