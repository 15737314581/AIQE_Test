# AIQE 后端开发计划（Python + FastAPI + MySQL + ORM）

## 1. 目标与范围

在仓库下新建 `backend/` 目录，实现独立后端服务，覆盖 web 项目已有的两块业务能力：

1. 登录：账号密码登录、获取当前登录用户、退出登录
2. 用户管理：分页查询（关键词/角色/状态筛选）、新增、编辑、删除、重置密码、启用/禁用

约束：

- 数据库：本地 MySQL `127.0.0.1:3306`，账号 `root/root`，库名 `aiqe_project`
- 技术栈：Python 3.11 + FastAPI + SQLAlchemy 2.0（ORM）+ MySQL（PyMySQL 驱动）
- 按业务模块划分，新增功能只加目录 + 一行注册，尽量不改已有模块
- 接口开发完成后编写接口功能测试脚本，并实际跑通
- **本次不改动 `web/` 前端**（用户已确认：仅开发后端，前端继续使用 localStorage）

## 2. 现状分析（Phase 1 探查结论）

### 2.1 环境

- Python：`/usr/local/bin/python3.11` → 3.11.9
- MySQL：`/usr/local/mysql/bin/mysql` 5.7.22，`mysqld is alive`，`root/root` 可连接
- 仓库当前只有 `web/`，无 `backend/`

### 2.2 web 端参考实现（后端要对齐的业务规则）

- 账号/登录：[accountService.js](file:///Users/jijianfeng/Desktop/code/AIQE_Test/web/src/modules/auth/services/accountService.js)
  - 种子账号 `admin/123456`（超级管理员）、`test/123456`（测试工程师）
  - 登录失败文案「账号或密码错误」；登录成功后本地保存 token + user
- 用户管理：[userService.js](file:///Users/jijianfeng/Desktop/code/AIQE_Test/web/src/modules/system/services/userService.js)
  - 字段：`id / username / nickname / phone / role / status / createdAt`，新增用户额外含密码
  - 查询：`keyword`（账号/姓名/手机号模糊）、`role`、`status`、`page`、`size`，返回 `{ items, total, page, size }`
  - 校验：账号唯一、手机号唯一（新增与编辑都校验，编辑时排除自身）
  - 重置密码：默认 `123456`，弹窗可改新密码（6–20 位）
  - 启用/禁用：`active` ↔ `disabled`，删除后按 id 移除
  - 新建用户插入到列表最前（列表按创建时间倒序更合理）
- 角色字典：[dict.js](file:///Users/jijianfeng/Desktop/code/AIQE_Test/web/src/core/dict.js)
  - `admin` 超级管理员、`tester` 测试工程师、`dev` 开发工程师、`guest` 只读用户
- 表单校验（前端）：账号必填、姓名必填、手机号 11 位 `^1\d{10}$`、密码 6–20 位

### 2.3 结论

后端以 web 的业务规则为准，但数据源改为 MySQL；接口风格、错误文案、字段命名尽量与前端一致，便于后续接入。

## 3. 目录与文件设计

```
backend/
├── .env                      # 本地实际配置（不入库语义，demo 直接写入）
├── .env.example              # 配置模板
├── requirements.txt
├── pytest.ini
├── app/
│   ├── __init__.py
│   ├── main.py               # 创建 app、注册模块路由、启动初始化
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py         # pydantic-settings 读取 .env
│   │   ├── database.py       # 引擎/会话/Base/get_db/ensure_database
│   │   ├── security.py       # bcrypt 加密校验 + JWT 签发解析
│   │   ├── response.py       # 统一响应体 ok()/page()
│   │   ├── exceptions.py     # AppError + 全局异常处理
│   │   └── deps.py           # get_current_user 依赖
│   └── modules/
│       ├── __init__.py
│       ├── auth/
│       │   ├── __init__.py
│       │   ├── router.py
│       │   ├── schemas.py
│       │   └── service.py
│       └── user/
│           ├── __init__.py
│           ├── models.py     # User ORM 模型
│           ├── schemas.py
│           ├── service.py
│           ├── seed.py       # 演示数据
│           └── router.py
└── tests/
    ├── __init__.py
    ├── conftest.py           # 测试库建库建表、TestClient、登录 token
    ├── test_auth.py
    └── test_user.py
```

模块注册方式（对应 web 的 `modules.js` 思路）：`main.py` 中维护

```python
MODULE_ROUTERS = [auth.router.router, user.router.router]
```

新增业务模块只需新建 `app/modules/<name>/` 并把 router 加进该列表，不改动既有模块。

## 4. 核心实现约定

### 4.1 配置（app/core/config.py）

- 依赖 `pydantic-settings`，从 `backend/.env` 读取
- 关键项与默认值：
  - `APP_NAME=AIQE 测试管理平台 API`
  - `API_PREFIX=/api/v1`
  - `DB_HOST=127.0.0.1`、`DB_PORT=3306`、`DB_USER=root`、`DB_PASSWORD=root`、`DB_NAME=aiqe_project`
  - `JWT_SECRET=aiqe-demo-secret-change-me`、`JWT_ALGORITHM=HS256`、`JWT_EXPIRE_MINUTES=480`
  - `CORS_ORIGINS=http://localhost:5175,http://127.0.0.1:5175`
- 提供 `database_url` 与 `server_url`（无库名，用于建库）两个派生属性
- 测试通过环境变量 `DB_NAME=aiqe_project_test` 覆盖

### 4.2 数据库（app/core/database.py）

- `create_engine(database_url, pool_pre_ping=True, pool_recycle=3600)`，MySQL 5.7 + PyMySQL，`charset=utf8mb4`
- `ensure_database()`：用 `server_url` 连 MySQL 执行 `CREATE DATABASE IF NOT EXISTS aiqe_project CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci`
- `SessionLocal`、`Base(DeclarativeBase)`、`get_db()` 依赖（yield + finally close）
- 不使用 Alembic，启动时 `Base.metadata.create_all()`（表结构简单，符合“不过度设计”）

### 4.3 安全（app/core/security.py）

- 直接用 `bcrypt` 库：`hash_password / verify_password`（不引入 passlib，避免与 bcrypt 4.x 的兼容告警）
- JWT 用 `PyJWT`：`create_access_token(user)` 载荷 `sub`(用户 id 字符串)、`username`、`role`、`exp`
- `decode_token` 失败抛 `AppError(401, "登录已失效，请重新登录")`

### 4.4 统一响应与异常

- 成功：`{"code": 0, "message": "ok", "data": ...}`
- 分页：`data = {"items": [...], "total": n, "page": p, "size": s}`
- 失败：HTTP 状态码 + `{"code": <http状态码>, "message": "错误文案", "data": null}`
- `AppError(status_code, message)`，全局 handler 统一转换；`RequestValidationError` 返回 422 并给出首条字段错误中文提示（如「手机号格式不正确」）

### 4.5 数据模型（app/modules/user/models.py）

表 `users`：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | BigInteger PK autoincrement | 主键 |
| username | String(32) unique index | 登录账号 |
| nickname | String(32) | 姓名 |
| phone | String(20) unique index | 手机号 |
| password_hash | String(128) | bcrypt 哈希，不出参 |
| role | String(16) | admin/tester/dev/guest |
| status | String(16) default active | active/disabled |
| created_at | DateTime default now | 创建时间 |
| updated_at | DateTime onupdate now | 更新时间 |

### 4.6 登录模块（app/modules/auth）

接口：

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/v1/auth/login` | 入参 `{username, password}`，返回 `{token, tokenType, expiresIn, user}` |
| GET | `/api/v1/auth/me` | 需 Bearer token，返回当前用户信息 |
| POST | `/api/v1/auth/logout` | 需 token，无状态实现，返回 `data: null`（前端丢弃 token 即可） |

业务规则：

- 账号不存在或密码错误：401「账号或密码错误」
- 状态为 `disabled`：403「该账号已被禁用，请联系管理员」
- 登录成功返回用户信息不含 `password_hash`，`created_at` 输出格式 `YYYY-MM-DD HH:MM`
- `/auth/me`：token 无效 401；用户已删除 401；已禁用 403

### 4.7 用户管理模块（app/modules/user）

接口（均需 Bearer token）：

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/v1/users` | query：`keyword`、`role`、`status`、`page=1`、`size=10`（1–100） |
| POST | `/api/v1/users` | 入参 `{username, nickname, phone, password, role, status}` |
| GET | `/api/v1/users/{user_id}` | 详情，不存在 404「用户不存在或已被删除」 |
| PUT | `/api/v1/users/{user_id}` | 入参 `{username, nickname, phone, role, status}`，不含密码 |
| DELETE | `/api/v1/users/{user_id}` | 删除，不存在 404 |
| POST | `/api/v1/users/{user_id}/reset-password` | 入参 `{password}`（默认 123456，6–20 位），写回新哈希 |
| POST | `/api/v1/users/{user_id}/toggle-status` | 切换 active/disabled，返回更新后的用户 |

校验规则（Pydantic + service 双层）：

- `username`：3–20 位，`^[A-Za-z0-9_]+$`，全局唯一 → 冲突 400「该账号已存在」
- `nickname`：2–20 位
- `phone`：`^1\d{10}$`，全局唯一 → 冲突 400「该手机号已被使用」
- `password`：6–20 位
- `role`：枚举四值；`status`：枚举 active/disabled
- 编辑时唯一性校验排除自身
- 列表排序：`created_at DESC, id DESC`
- 关键词匹配账号/姓名/手机号（`LIKE %kw%`），`role`、`status` 精确过滤
- 允许删除任意用户（与 web 行为一致，不加额外限制）

### 4.8 演示数据（app/modules/user/seed.py）

首次启动若 `users` 表为空则写入（密码统一 `123456`）：

| username | nickname | phone | role |
| --- | --- | --- | --- |
| admin | 超级管理员 | 13800000001 | admin |
| test | 测试工程师 | 13800000002 | tester |
| test1 | 张三 | 13800000003 | tester |
| test2 | 李四 | 13800000004 | tester |
| dev1 | 王五 | 13800000005 | dev |
| viewer1 | 赵六 | 13800000006 | guest |
| tester3 | 钱七 | 13800000007 | tester |

（web 种子里 `test` 与 `test1` 手机号重复，后端有唯一约束，故顺延编号。）

### 4.9 应用入口（app/main.py）

- 创建 `FastAPI(title=..., description=..., version="1.0.0")`
- 注册 CORS（便于后续前端接入，白名单见 4.1）
- 注册全局异常处理器
- `lifespan` 启动流程：`ensure_database()` → `create_all()` → `seed_users()`
- 循环注册 `MODULE_ROUTERS`，路由前缀 `/api/v1`
- 根路径 `GET /` 返回服务名与文档地址

### 4.10 依赖（requirements.txt）

```
fastapi==0.115.6
uvicorn[standard]==0.32.1
SQLAlchemy==2.0.36
PyMySQL==1.1.1
pydantic==2.10.4
pydantic-settings==2.7.0
bcrypt==4.2.1
PyJWT==2.10.1
pytest==8.3.4
httpx==0.28.1
```

安装方式：`python3.11 -m venv .venv && .venv/bin/pip install -r requirements.txt`

## 5. 接口测试（必做）

`tests/conftest.py`：

- 环境变量 `DB_NAME=aiqe_project_test`，启动前用 `ensure_database()` 建测试库
- session 级 fixture：`create_all` → `seed_users` 写入 admin；测试结束 `drop_all` 并删除测试库（保留生产库不受影响）
- function 级 fixture：每个用例前清空 users 表并重新 seed，保证用例互不影响
- `client`：`TestClient(app)`；`auth_headers`：用 admin 登录拿 token
- 覆盖全局 `get_db` 依赖指向测试会话

用例清单：

`tests/test_auth.py`
1. 登录成功：返回 token、user 不含密码、角色正确
2. 密码错误 → 401「账号或密码错误」
3. 账号不存在 → 401
4. 账号被禁用 → 403
5. 缺少字段 / 空密码 → 422
6. `/auth/me` 带 token 成功、无 token 401、伪造 token 401
7. 重置密码后用新密码登录成功、旧密码失败

`tests/test_user.py`
8. 列表默认分页：total/items/page/size 正确，按创建时间倒序
9. keyword 命中账号/姓名/手机号；role、status 过滤
10. page/size 边界（page 超出归一到最后一页、size=0 或 >100 → 422）
11. 新增用户成功，返回体不含密码；新用户可用其密码登录
12. 新增重复账号 → 400「该账号已存在」
13. 新增重复手机号 → 400「该手机号已被使用」
14. 新增非法手机号/短密码/非法角色 → 422
15. 详情：存在返回、不存在 404
16. 编辑成功；编辑为他人已占用账号/手机号 → 400；不存在 404
17. 删除成功后再查 404
18. 重置密码（默认、自定义）后旧密码失效
19. 启用/禁用切换后状态变化，禁用用户登录被拒
20. 未携带 token 访问 `/users` → 401

运行：`cd backend && .venv/bin/python -m pytest -q`，要求全部通过。

## 6. 验证步骤

1. `cd backend && python3.11 -m venv .venv && .venv/bin/pip install -r requirements.txt`
2. `mysql -h127.0.0.1 -uroot -proot -e "show databases like 'aiqe_project'"`（首次由服务自动建库）
3. `.venv/bin/uvicorn app.main:app --reload --port 8000`，打开 `http://127.0.0.1:8000/docs` 确认接口齐全
4. curl 冒烟：登录 admin/123456 → 带 token 拉取 `/api/v1/users` → 新增 → 编辑 → 重置密码 → 切换状态 → 删除
5. `.venv/bin/python -m pytest -q` 全绿
6. `mysql -h127.0.0.1 -uroot -proot aiqe_project -e "select id,username,nickname,role,status from users"` 确认数据落库

## 7. 决策与假设

- 仅后端，不改 `web/`（用户确认）
- 认证用无状态 JWT（HS256，8 小时），退出登录由前端丢弃 token；不建会话表
- 密码 bcrypt 哈希存储，演示初始密码统一 `123456`
- 用户主键使用自增整数（web 的 `u001` 是前端展示用；后续接入时前端把 id 当字符串处理即可）
- 不引入 Alembic / Redis / Docker，保持最小可运行
- 不新增 README 文档；启动方式与接口说明写在 `.env.example` 注释与本计划中
