# Cloudflare 域名批量管理工具

这是一个简单的 Web 管理页面，用于批量向 Cloudflare 添加域名。

## 功能
- 批量添加域名（每行一个）
- 查看当前账户下的所有域名及其状态
- 自动扫描 DNS 记录 (jump_start)

## 项目结构
- `backend/`: 使用 FastAPI 编写的后端 API
- `frontend/`: 使用 Vue 3 + Tailwind CSS 编写的前端页面

## 快速开始

### 1. 配置环境变量
在项目根目录创建 `.env` 文件，内容如下：

```env
CF_API_TOKEN=你的_Cloudflare_API_令牌
CF_ACCOUNT_ID=你的_Cloudflare_账户_ID
```

> **如何获取？**
> - **API Token**: [My Profile > API Tokens](https://dash.cloudflare.com/profile/api-tokens). 使用 "Edit zone DNS" 模板或自定义权限。
> - **Account ID**: 在 Cloudflare 仪表板选择一个域名，在右侧边栏可以看到 Account ID。

### 2. 安装依赖并启动后端
```bash
cd backend
pip install -r requirements.txt
python main.py
```
后端将运行在 `http://localhost:8000`。

### 3. 访问前端
直接在浏览器中打开 `frontend/index.html` 文件即可，或者使用任意静态服务器托管。

## 注意事项
- 确保后端服务已启动且配置了正确的 API Token。
- 前端通过后端根路径 `/` 访问；API 默认端口为 `8010`。
- 切勿将 `.env` 提交到版本库。


## 部署说明

1. 复制环境变量模板：`cp .env.example .env`，并填写 Cloudflare 与管理员配置。
2. 安装依赖：`cd backend && pip install -r requirements.txt`
3. 启动服务：`python main.py`（默认监听 `0.0.0.0:8010`）
4. 浏览器访问 `http://服务器IP:8010/` 即可使用（后端同时托管前端静态页）

生产环境建议使用 `systemd` 或 `supervisor` 守护进程，并用 Nginx 反向代理并配置 HTTPS。
