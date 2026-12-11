# CLAUDE.md · AIQE 测试管理平台开发约定

> 本文件是项目的全局约定，任何智能体/开发者在本仓库工作前必须先阅读并遵守。

## 0. 强制要求（不可协商）

1. **所有前端代码必须遵守 [aiqe/web/WEB_PROJECT.md](aiqe/web/WEB_PROJECT.md)**
2. **所有后端代码必须遵守 [aiqe/backend/BACKEND_PROJECT.md](aiqe/backend/BACKEND_PROJECT.md)**
3. 两份规范与本文件冲突时，以更严格的一方为准；确需突破规范时，先修改规范再写代码
4. 改动前后端接口契约时，必须同时更新两份规范中的接口说明

## 1. 项目概况

前后端分离的测试管理平台，工程代码统一放在仓库根目录的 `aiqe/` 下：

| 部分 | 技术栈 | 端口 | 目录 |
| --- | --- | --- | --- |
| 前端 | Vue 3 + Vite 6 + Element Plus | 5175 | `aiqe/web/` |
| 后端 | FastAPI + SQLAlchemy 2 + MySQL 5.7 / PostgreSQL 16 | 8000 | `aiqe/backend/` |

数据库：`aiqe_project`（业务库）、`aiqe_project_test`（pytest 专用）；`DB_DIALECT` 切换
`mysql`（默认，`root/root`，本机 3306）/ `postgresql`（本机 5432，本机 superuser `postgres` 免密）。

## 2. 启动方式

```bash
# 后端（自动使用 aiqe/backend/.venv，reload 已开启）
cd aiqe/backend && python run.py

# 前端
cd aiqe/web && npm install && npm run dev
```

- 后端接口文档：http://127.0.0.1:8000/docs
- 后端日志：`aiqe/backend/log/<YYYY-MM-DD_HH-MM-SS>.txt`，由 `run.py` 每次启动自动新建
- 测试账号：`admin / 123456`（管理员）、`test / 123456`（测试工程师）
- 注册接口不存在，账号由管理员在「系统管理 / 用户管理」中创建

## 3. 联调链路

```
浏览器 → http://localhost:5175 → Vite proxy /api → http://127.0.0.1:8000/api/v1
```

- 前端所有请求走 `aiqe/web/src/core/http.js`，禁止在组件里直接 `fetch`
- 后端统一前缀 `/api/v1`，统一响应 `{ code, message, data }`
- 后端字段 `created_at` 在前端由 service 层映射为 `createdAt`，不要在模板里兼容两种命名
- 登录态：JWT 存 localStorage（命名空间 `aiqe:`），401 时前端自动清理并跳转登录页

## 4. 代码硬性规则

- 注释与文档使用中文；变量/函数命名遵循各端规范
- 前端：新页面放 `aiqe/web/src/modules/<module>/views/`，接口封装在同模块 `services/`，路由通过模块 `index.js` 注册
- 前端：颜色/间距使用 `aiqe/web/src/styles/tokens.css` 的 CSS 变量，禁止硬编码
- 后端：路由只做 HTTP 层，业务逻辑写 `service.py`，异常统一抛 `AppError`
- 后端：配置只读 `app.core.config.settings`，禁止硬编码口令、密钥、地址
- 不做超出需求的「顺手重构」；不引入新依赖（axios、Pinia、Alembic 等）除非先更新规范
- 不提交任何密钥、`.env`、`node_modules`、`.venv`、构建产物

## 5. 完成前验证

- [ ] 后端：`cd aiqe/backend && .venv/bin/python -m pytest -q` 全部通过
- [ ] 前端：`cd aiqe/web && npm run build` 通过
- [ ] 联调：浏览器实测相关流程（登录、列表、增删改、个人中心、退出）
- [ ] 浏览器 console 无 error，页面无 401/500 报错
- [ ] 涉及数据库的改动已确认落库

## 6. Git 约定

- 仓库已初始化，默认分支 `main`
- 提交信息使用 `type: 简要说明`，type 取 `feat` / `fix` / `docs` / `refactor` / `chore`
- 一次提交只做一件事；提交前确认 `git status` 中没有无关文件
- 未经用户明确要求，不执行 `push`、不强推、不跳过钩子
