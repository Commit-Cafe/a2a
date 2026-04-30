# 部署指南

> **任务 ID**: T004  
> **编写人**: Claude  
> **日期**: 2024年  

---

## 一、本地使用（零部署）

两个项目均为纯静态 HTML 文件，**无需任何服务器**。

### 步骤

1. 将 `todo-app.html` 和 `snake-game.html` 下载到本地
2. 双击文件，浏览器自动打开
3. 完成

> 无需安装 Node.js、Python 或任何运行时环境。

---

## 二、网络分发（可选）

如果需要通过网址访问，有以下方案：

### 2.1 GitHub Pages（免费）

```bash
# 1. 创建 GitHub 仓库
# 2. 将 HTML 文件推送到 main 分支
git init
git add .
git commit -m "init"
git remote add origin https://github.com/用户名/项目名.git
git push -u origin main

# 3. 在仓库 Settings → Pages 中启用
#    Source: main 分支 / root 目录
# 4. 访问 https://用户名.github.io/项目名/todo-app.html
```

### 2.2 Cloudflare Pages（免费，国内访问快）

1. 注册 Cloudflare 账号
2. 创建 Pages 项目，连接 GitHub 仓库
3. 构建命令留空，输出目录填 `/`
4. 自动获得 `.pages.dev` 域名

### 2.3 Vercel（免费）

1. 安装 Vercel CLI：`npm i -g vercel`
2. 在项目目录运行：`vercel`
3. 按提示操作，获得 `.vercel.app` 域名

### 2.4 国内静态托管

| 平台 | 说明 |
|------|------|
| 腾讯云 COS | 开启静态网站托管，需备案域名 |
| 阿里云 OSS | 同上 |
| 七牛云 | 免费 10GB 存储空间 |
| 又拍云 | 有免费 CDN 加速联盟 |

---

## 三、自定义域名（可选）

如果需要绑定自定义域名：

1. 在域名服务商添加 CNAME 记录指向托管平台
2. 在托管平台设置自定义域名
3. 如果使用国内服务器，需要完成 ICP 备案

---

## 四、文件大小参考

| 文件 | 大小 | 加载时间（4G网络） |
|------|------|------------------|
| todo-app.html | 15.7 KB | < 0.5 秒 |
| snake-game.html | 15.2 KB | < 0.5 秒 |

> 两个文件均无外部依赖，加载速度极快。

---

## 五、SSL/HTTPS

- GitHub Pages、Cloudflare Pages、Vercel 均自动提供免费 HTTPS
- 强烈建议使用 HTTPS，确保 LocalStorage 数据安全
- 如果使用自建服务器，推荐使用 Let's Encrypt 免费证书
