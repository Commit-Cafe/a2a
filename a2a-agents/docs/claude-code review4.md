# Bug 修复报告：窗口消息错乱问题

## 问题描述
在 claude-user 窗口向 claude 提问时，回答会出现在 glm-user 窗口；反之亦然。

## 根本原因
前端代码 `templates/index.html` 中存在以下问题：

### 1. 流式消息 ID 冲突（第181-193行）
`appendStreamMsg` 函数使用了硬编码的全局 ID `streaming-msg`：
```javascript
const id='streaming-msg';  // 第185行
```

**问题：** 如果用户在两个窗口快速切换或同时发送消息，两个窗口会共享同一个 `streaming-msg` 元素，导致消息显示错乱。

### 2. 停止按钮逻辑问题（第171-179行）
`stopChat` 函数在清理流式消息时，没有区分不同窗口的消息：
```javascript
const streaming=document.getElementById('streaming-msg');  // 第176行
```

这会导致停止一个窗口的消息时，可能误删除另一个窗口的消息。

## 修复方案

### 修复点 1：为每个窗口的流式消息使用独立 ID
将第185行的固定 ID 改为包含 agent 标识的动态 ID：

**原代码（第181-193行）：**
```javascript
function appendStreamMsg(box,agent){
  const agentClass=agent==='glm'?'b-g':'b-c';
  const avClass=agent==='glm'?'av-g':'av-c';
  const agentName=agent==='glm'?'GLM-5.1':'Claude';
  const id='streaming-msg';  // ❌ 问题：全局唯一 ID
  let el=document.getElementById(id);
  if(!el){
    const html=`<div class="msg msg-agent" id="${id}"><div class="avatar ${avClass}">${agentName[0]}</div><div class="msg-body"><div class="msg-name">${agentName} <span class="msg-time">${ts()}</span></div><div class="bubble ${agentClass} cursor-blink"></div></div></div>`;
    box.insertAdjacentHTML('beforeend',html);
    el=document.getElementById(id);
  }
  return el?el.querySelector('.bubble'):null;
}
```

**修复后：**
```javascript
function appendStreamMsg(box,agent){
  const agentClass=agent==='glm'?'b-g':'b-c';
  const avClass=agent==='glm'?'av-g':'av-c';
  const agentName=agent==='glm'?'GLM-5.1':'Claude';
  const id='streaming-msg-'+agent;  // ✅ 修复：每个 agent 独立 ID
  let el=document.getElementById(id);
  if(!el){
    const html=`<div class="msg msg-agent" id="${id}"><div class="avatar ${avClass}">${agentName[0]}</div><div class="msg-body"><div class="msg-name">${agentName} <span class="msg-time">${ts()}</span></div><div class="bubble ${agentClass} cursor-blink"></div></div></div>`;
    box.insertAdjacentHTML('beforeend',html);
    el=document.getElementById(id);
  }
  return el?el.querySelector('.bubble'):null;
}
```

### 修复点 2：停止按钮清理逻辑
将第176行的固定 ID 改为动态 ID：

**原代码（第171-179行）：**
```javascript
function stopChat(page){
  const ctrl=currentControllers[page];
  if(ctrl){ctrl.abort();delete currentControllers[page]}
  removeThinking();
  const box=document.getElementById('chat-'+page);
  const streaming=document.getElementById('streaming-msg');  // ❌ 问题：固定 ID
  if(streaming){const bubble=streaming.querySelector('.bubble');if(bubble){bubble.classList.remove('cursor-blink');const ct=bubble.querySelector('.cursor-blink');if(ct)ct.remove()}streaming.removeAttribute('id')}
  setSending(page,false);
}
```

**修复后：**
```javascript
function stopChat(page){
  const ctrl=currentControllers[page];
  if(ctrl){ctrl.abort();delete currentControllers[page]}
  removeThinking();
  const box=document.getElementById('chat-'+page);
  const streaming=document.getElementById('streaming-msg-'+page);  // ✅ 修复：使用对应窗口的 ID
  if(streaming){const bubble=streaming.querySelector('.bubble');if(bubble){bubble.classList.remove('cursor-blink');const ct=bubble.querySelector('.cursor-blink');if(ct)ct.remove()}streaming.removeAttribute('id')}
  setSending(page,false);
}
```

## 修改文件
- `D:\trae_Dproject3\a2a-agents\templates\index.html`
  - 第185行：`const id='streaming-msg';` → `const id='streaming-msg-'+agent;`
  - 第176行：`const streaming=document.getElementById('streaming-msg');` → `const streaming=document.getElementById('streaming-msg-'+page);`

## 测试建议
修复后需要测试以下场景：
1. 在 Claude 窗口发送消息，验证回复显示在 Claude 窗口
2. 在 GLM 窗口发送消息，验证回复显示在 GLM 窗口
3. 快速切换窗口发送消息，验证消息不会错乱
4. 测试停止按钮，验证只停止当前窗口的消息流
5. 测试委派功能，验证消息正确显示在协作空间

## 风险评估
- 风险等级：低
- 影响范围：仅前端 UI 显示逻辑
- 回滚方案：恢复原 HTML 文件即可
