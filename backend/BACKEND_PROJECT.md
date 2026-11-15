# BACKEND_PROJECT.md · 后端开发规范

> 本文件是 `backend/` 目录的唯一后端规范来源。任何新增/修改的后端代码都必须遵守本规范。

## 1. 技术栈

- Python 3.11 + FastAPI 0.115 + Uvicorn
- SQLAlchemy 2.0（MySQL 5.7 / utf8mb4 / PyMySQL）
- Pydantic v2（出入参与校验）、pydantic-settings（配置）
- PyJWT（HS256）+ bcrypt（密码哈希）
- pytest + httpx（接口测试）

## 2. 目录结构

```
backend/
├─ run.py                 # 本地启动入口（自动切 .venv，默认 127.0.0.1:8000）
├─ requirements.txt
├─ .env / .env.example    # 本地配置 / 模板（.env 不入库）
├─ pytest.ini
├─ app/
│  ├─ main.py             # 应用入口：路由注册、CORS、异常处理、启动初始化
│  ├─ core/               # 通用能力：config、database、security、deps、response、exceptions
│  └─ modules/
│     ├─ auth/            # 登录认证：router / service / schemas
│     └─ user/            # 用户管理：router / service / schemas / models / seed
└─ tests/                 # conftest + 接口测试
```

## 3. 启动与配置

```bash
cd backend
python run.py             # 自动使用 .venv，默认 http://127.0.0.1:8000 ，/docs 查看接口文档
```

- 可用环境变量覆盖：`APP_HOST`、`APP_PORT`、`APP_RELOAD`
- 配置只从 `app.core.config.settings` 读取；新增配置项必须同步 `.env.example`
- 首次启动自动建库、建表并写入种子账号（7 条），无需手工执行 SQL
- 数据库：`127.0.0.1:3306`，库 `aiqe_project`；测试库 `aiqe_project_test`

## 4. 分层职责

| 层 | 文件 | 职责 | 禁止 |
| --- | --- | --- | --- |
| 路由 | `router.py` | 声明路径、入参、依赖注入、组装响应 | 写业务逻辑、直接操作 Session 事务细节 |
| 业务 | `service.py` | 业务规则、查询、事务提交、抛 `AppError` | 构造 HTTP 响应、依赖 FastAPI 对象 |
| 模型 | `models.py` | ORM 表结构 | 写业务判断 |
| 出入参 | `schemas.py` | Pydantic 校验、字段序列化 | 访问数据库 |

## 5. 统一响应与异常

- 成功：`ok(data, message)` → `{ "code": 0, "message": "...", "data": ... }`
- 分页：`page_response(items, total, page, size)` → `data = { items, total, page, size }`
- 失败：HTTP 非 2xx + `{ "code": <HTTP 状态码>, "message": "...", "data": null }`
- 业务异常一律 `raise AppError(status_code, "中文提示")`，由全局处理器转换；
  **禁止**在 router/service 里直接 `return JSONResponse(...)`
- 参数校验失败（422）由全局处理器翻译为单条中文提示，例如「手机号格式不正确」

常用状态码：400 参数业务不合法、401 未登录/凭证错误、403 无权限/已禁用、404 不存在、
409 唯一性冲突、422 校验失败。

## 6. 认证与权限

- 登录成功后签发 JWT（HS256，默认 8 小时），返回
  `{ token, tokenType: "Bearer", expiresIn, user }`
- 需要登录的接口统一 `Depends(get_current_user)`，通过 `Authorization: Bearer <token>` 鉴权
- 账号不存在或密码错误返回 401；账号被禁用返回 403
- 退出登录为无状态实现（前端丢弃 token），后端只返回成功
- 密码只存 bcrypt 哈希，任何出参（`UserOut`）都不得包含 `password_hash`

## 7. 数据库规范

- 统一使用 SQLAlchemy 2.0 写法：`db.scalar(select(User).where(...))`、`db.scalars(...)`
- 每个请求通过 `Depends(get_db)` 获取独立 Session，用完自动关闭
- 写操作在 service 内 `db.commit()` 后 `db.refresh(instance)`
- 表结构由 `Base.metadata.create_all` 维护（未引入 Alembic）；新增/修改字段时要在说明中标注
- 唯一约束：`username`、`phone`；冲突时捕获 `IntegrityError` 并转 `AppError(409, ...)`
- 时间字段统一 `datetime`，出参格式化为 `YYYY-MM-DD HH:MM`

## 8. 新增业务模块步骤

1. 新建 `app/modules/<name>/`，按需添加 `models.py`、`schemas.py`、`service.py`、`router.py`
2. `router.py` 中声明 `APIRouter(prefix="/<name>", tags=["..."])`，每个接口写 `summary`
3. 在 `app/main.py` 的 `MODULE_ROUTERS` 追加一行完成注册
4. 有新模型时在 `app/core/database.py` 的 `init_database()` 中导入，确保建表
5. 需要初始化数据时新增 `seed.py`，在 `lifespan` 中调用（需保证幂等）
6. 补充 `tests/test_<name>.py`，覆盖正常、边界与异常分支

## 9. 编码规范

- 所有模块、类、函数写中文 docstring；关键逻辑写中文注释解释原因
- 完整类型标注（入参、返回值、`Session`），遵循 PEP8、4 空格缩进
- 命名：模块/函数/变量 `snake_case`，类 `PascalCase`，常量 `UPPER_CASE`
- 禁止硬编码数据库口令、JWT 密钥、前端地址，一律走 `settings`
- 查询参数用 `Query(..., ge=..., le=...)` 限定范围；出参模型使用 `from_attributes=True`
- 不在代码中打印敏感信息（密码、token）

## 10. 测试规范

```bash
cd backend
.venv/bin/python -m pytest -q
```

- 使用独立测试库 `aiqe_project_test`（`conftest.py` 负责建库/建表/清理），不污染业务库
- 至少覆盖：正常流程、参数校验（422）、未登录（401）、无权限/禁用（403）、不存在（404）、重复（409）
- 提交代码前必须全绿；修复缺陷时先补一条能复现的用例

## 11. 接口清单（/api/v1）

| 方法 | 路径 | 说明 | 鉴权 |
| --- | --- | --- | --- |
| POST | `/auth/login` | 账号密码登录 | 否 |
| GET | `/auth/me` | 当前登录用户 | 是 |
| POST | `/auth/logout` | 退出登录 | 是 |
| GET | `/users` | 分页查询（keyword/role/status/page/size） | 是 |
| POST | `/users` | 新增用户 | 是 |
| GET | `/users/{id}` | 用户详情 | 是 |
| PUT | `/users/{id}` | 编辑用户（不含密码） | 是 |
| DELETE | `/users/{id}` | 删除用户 | 是 |
| POST | `/users/{id}/reset-password` | 重置密码（默认 123456） | 是 |
| POST | `/users/{id}/toggle-status` | 启用/禁用 | 是 |

字段说明：`user` 出参为 `{ id, username, nickname, phone, role, status, created_at }`，
`role ∈ {admin, tester, dev, guest}`，`status ∈ {active, disabled}`。
