# AIQE 测试管理平台 · 后端服务

基于 FastAPI + SQLAlchemy 2 + MySQL 的后端工程，为前端提供登录认证、用户管理、项目管理、工作空间文件、测试环境与动态函数等接口。

- 接口统一前缀 `/api/v1`，统一响应 `{ code, message, data }`
- 默认监听 `http://127.0.0.1:8000`，接口文档 `/docs`
- 开发规范见 [BACKEND_PROJECT.md](BACKEND_PROJECT.md)

## 技术栈

| 分类 | 技术 | 说明 |
| --- | --- | --- |
| 运行环境 | Python 3.11 | 代码统一 4 空格缩进、完整类型标注 |
| Web 框架 | FastAPI 0.115 + Uvicorn | 自动生成 OpenAPI 文档 |
| ORM | SQLAlchemy 2.0 | `select` 2.0 写法，未引入 Alembic |
| 数据库 | MySQL 5.7（utf8mb4 / PyMySQL） | 业务库 `aiqe_project`，测试库 `aiqe_project_test` |
| 校验 | Pydantic v2 + pydantic-settings | 出入参校验、`.env` 配置加载 |
| 认证 | PyJWT（HS256）+ bcrypt | Header Token 为主，HttpOnly Cookie 辅助内嵌资源鉴权 |
| 文件处理 | python-multipart + PyYAML | 文件上传、环境变量 YAML 落盘 |
| 测试 | pytest + httpx | 独立测试库，不污染业务数据 |

## 快速开始

环境要求：Python 3.11、MySQL 5.7（`127.0.0.1:3306`，账号 `root/root`）。

```bash
cd aiqe/backend
python run.py            # 自动使用 .venv，内部执行 uvicorn（reload 已开启）
```

- 首次启动自动建库、建表并写入种子账号，无需手工执行 SQL
- 启动日志写入 `aiqe/backend/log/<YYYY-MM-DD_HH-MM-SS>.txt`，每次启动新建一个文件
- 可用环境变量覆盖：`APP_HOST`、`APP_PORT`、`APP_RELOAD`、`WORKSPACE_ROOT`
- 配置只从 `app.core.config.settings` 读取，新增配置项需同步 `.env.example`

### 演示账号

| 账号 | 密码 | 角色 |
| --- | --- | --- |
| admin | 123456 | 系统管理员 |
| test | 123456 | 测试工程师 |

账号由管理员在「系统管理 / 用户管理」中创建，无注册接口。

## 目录结构

```text
aiqe/backend/
├── run.py                      # 本地启动入口：切换 .venv、加载配置、启动 uvicorn
├── requirements.txt
├── .env / .env.example         # 本地配置 / 模板（.env 不入库）
├── pytest.ini
├── BACKEND_PROJECT.md          # 后端开发规范（分层、命名、接口约定）
├── config/
│   └── workspace_template.json # 工作空间预置一级目录模板
├── app/
│   ├── main.py                 # 应用入口：路由注册、CORS、异常处理、启动初始化
│   ├── core/                   # 通用能力
│   │   ├── config.py           #   Settings：数据库、JWT、CORS、工作空间配置
│   │   ├── database.py         #   Engine / Session / 建库建表
│   │   ├── security.py         #   bcrypt 密码哈希、JWT 签发与解析
│   │   ├── deps.py             #   get_db、get_current_user（Header + Cookie）
│   │   ├── response.py         #   ok / page_response 统一响应
│   │   └── exceptions.py       #   AppError 与全局异常处理器
│   └── modules/                # 业务模块（每个模块自带 router/service/schemas）
│       ├── auth/               #   登录、当前用户、退出、会话 Cookie
│       ├── user/               #   用户增删改查、重置密码、启用/禁用、种子数据
│       ├── project/            #   项目管理与工作空间文件
│       │   ├── workspace.py    #     目录初始化、一级/二级目录扫描
│       │   ├── files.py        #     文件树、内容预览、原始字节
│       │   ├── operations.py   #     新建/保存/重命名/移动/删除/上传/下载
│       │   └── httptest.py     #     接口在线调试
│       ├── env/                #   测试环境与环境变量（YAML 落盘）
│       ├── dynfunc/            #   动态函数管理（代码文件落盘 + 安全校验 + 在线执行）
│       └── chat/               #   Agent 对话：AgentScope 最简一问一答
└── tests/                      # pytest 接口测试（conftest 负责测试库建表与清理）
```

## 架构说明

### 0. 架构总览

```mermaid
flowchart TB
    subgraph 接入层
        A[run.py] --> B[app/main.py]
        B --> C[CORS / 全局异常 / lifespan]
    end

    subgraph 通用能力
        B --> D[core: config / database / security / deps / response]
    end

    subgraph 业务模块
        B --> M1[auth 登录认证]
        B --> M2[user 用户管理]
        B --> M3[project 项目与工作空间]
        B --> M4[env 测试环境]
        B --> M5[dynfunc 动态函数]
    end

    subgraph 数据与存储
        M1 --> DB[(MySQL aiqe_project)]
        M2 --> DB
        M3 --> DB
        M3 --> FS[工作空间目录]
        M4 --> YAML[环境变量 YAML]
        M5 --> PY[函数 .py 文件]
    end
```

各层职责：

| 层次 | 位置 | 职责 |
| --- | --- | --- |
| 入口层 | `run.py`、`app/main.py` | 启动服务、注册路由、CORS、异常处理、初始化数据 |
| 通用层 | `app/core` | 配置、数据库会话、鉴权、统一响应与异常 |
| 路由层 | `modules/*/router.py` | 声明路径、入参与依赖注入，只做 HTTP 层 |
| 业务层 | `modules/*/service.py` | 业务规则、查询、事务提交，异常统一抛 `AppError` |
| 数据层 | `modules/*/models.py`、`schemas.py` | ORM 表结构与出入参校验 |

### 1. 请求链路

```text
前端 / 脚本 → /api/v1/* → router.py → service.py → SQLAlchemy / 文件系统 → 统一响应
```

- 需要登录的接口统一 `Depends(get_current_user)`
- 业务失败一律 `raise AppError(status_code, "中文提示")`，由全局处理器转换为
  `{ code, message, data: null }`
- 每个请求通过 `Depends(get_db)` 获取独立 Session，结束后自动关闭

### 2. 模块注册

新增业务模块只需三步：新建 `app/modules/<name>/`，在 `app/main.py` 的 `MODULE_ROUTERS`
追加一行，若新增模型则在 `app/core/database.py` 的 `init_database()` 中导入建表。
需要初始化数据时新增 `seed.py` 并在 `lifespan` 中调用（需幂等）。

### 3. 工作空间

项目与本地目录一一对应，默认根目录 `~/.huace_data/workspace/{项目名称}`，
可用 `WORKSPACE_ROOT` 覆盖。新建项目时自动创建物理目录，并按
`config/workspace_template.json` 的 `directories` 初始化预置一级目录；
增删预置目录只需修改该 JSON 文件。

绑定到工作空间的模块：

| 模块 | 存储位置 | 说明 |
| --- | --- | --- |
| 项目管理 | MySQL `project` 表 | 软删除，默认项目禁止编辑/删除 |
| 文件操作 | `{workspace_path}/**` | 路径安全校验，禁止越界与隐藏项 |
| 测试环境 | `{workspace_path}/AI-环境变量/{env_key}/` | `meta.yaml` + `env_var.yaml` |
| 动态函数 | `{workspace_path}/AI-自动化测试/AI-动态函数管理/{类型}/` | 一个函数一个 `.py`，文件头存元数据 |

### 4. 认证

登录成功签发 JWT（默认 8 小时）并同时下发 HttpOnly Cookie `aiqe_token`。
`get_current_user` 优先读取 `Authorization: Bearer`，缺失时回退 Cookie，
供浏览器内嵌请求（图片 / iframe）使用。退出登录为无状态实现，前端丢弃令牌即可。

## 接口概览

完整接口与字段说明见 [BACKEND_PROJECT.md](BACKEND_PROJECT.md#11-接口清单apiv1)，
运行时可在 `http://127.0.0.1:8000/docs` 直接调试。

| 模块 | 前缀 | 主要能力 |
| --- | --- | --- |
| 认证 | `/api/v1/auth` | 登录、当前用户、会话 Cookie、退出 |
| 用户 | `/api/v1/users` | 列表、新增、编辑、删除、重置密码、启停 |
| 项目 | `/api/v1/projects` | 项目 CRUD、工作空间扫描与初始化 |
| 文件 | `/api/v1/projects/{id}/files` | 文件树、预览、新建、保存、重命名、移动、删除、上传、下载、原始字节 |
| 环境 | `/api/v1/projects/{id}/envs` | 环境 CRUD、变量增删改、批量新增、重载、上下文 |
| 动态函数 | `/api/v1/projects/{id}/functions` | 函数类型与函数 CRUD、启停、在线执行 |
| 智能对话 | `/api/chat`（等价 `/api/v1/chat`） | 接入 AgentScope，支持 session 多轮与 workspace 工作区上下文；`/api/chat/stream` 为 SSE 流式 |

## 测试

```bash
cd aiqe/backend
.venv/bin/python -m pytest -q
```

- 使用独立测试库 `aiqe_project_test`，`conftest.py` 负责建库、建表与清理
- 覆盖正常流程、参数校验（422）、未登录（401）、无权限/禁用（403）、
  不存在（404）、重复（409）等分支
- 提交代码前必须全部通过

## 部署

生产环境建议关闭 reload，并用 uvicorn 或 gunicorn 托管：

```bash
APP_RELOAD=false .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
```

- 必须配置 `APP_SECRET_KEY`（32 字节以上）、数据库连接与 `WORKSPACE_ROOT`
- 前端通过反向代理将 `/api` 转发到本服务，避免跨域
- `aiqe/backend/log/`、`.env`、`.venv` 不入库

## 常见问题

- **启动报数据库连接失败**：确认本机 MySQL 已启动，且 `root/root` 可登录
- **端口被占用**：通过 `APP_PORT` 指定其他端口，并同步修改前端代理
- **重启后换库表冲突**：同机多个后端项目共用 `root` 账号时，确认各自库名不同
- **上传返回 413**：单文件上限 20MB，文本预览/保存上限 512KB
- **接口 401**：检查请求头 `Authorization: Bearer <token>` 是否有效，令牌默认 8 小时过期
