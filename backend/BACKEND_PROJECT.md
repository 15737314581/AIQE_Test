# BACKEND_PROJECT.md · 后端开发规范

> 本文件是 `backend/` 目录的唯一后端规范来源。任何新增/修改的后端代码都必须遵守本规范。

## 1. 技术栈

- Python 3.11 + FastAPI 0.115 + Uvicorn
- SQLAlchemy 2.0（MySQL 5.7 / utf8mb4 / PyMySQL）
- Pydantic v2（出入参与校验）、pydantic-settings（配置）
- PyJWT（HS256）+ bcrypt（密码哈希）
- python-multipart（工作空间文件上传的 multipart 解析）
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
│  ├─ modules/
│  │  ├─ auth/            # 登录认证：router / service / schemas
│  │  ├─ user/            # 用户管理：router / service / schemas / models / seed
│  │  ├─ project/         # 项目管理：router / service / schemas / models / seed / 文件操作
│  │  ├─ env/             # 测试环境与环境变量：router / service / schemas（YAML 落盘）
│  │  └─ dynfunc/         # 动态函数：router / service / schemas / codegen（代码文件落盘）
└─ tests/                 # conftest + 接口测试
```

## 3. 启动与配置

```bash
cd backend
python run.py             # 自动使用 .venv，默认 http://127.0.0.1:8000 ，/docs 查看接口文档
```

- 可用环境变量覆盖：`APP_HOST`、`APP_PORT`、`APP_RELOAD`
- 启动日志自动写入 `backend/log/<YYYY-MM-DD_HH-MM-SS>.txt`：每次启动新建一个文件，同时记录启动过程与访问日志（控制台仍会输出）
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
| POST | `/auth/session` | 同步内嵌请求鉴权 Cookie（已有 Header 登录态） | 是 |
| GET | `/auth/me` | 当前登录用户 | 是 |
| POST | `/auth/logout` | 退出登录 | 是 |
| GET | `/users` | 分页查询（keyword/role/status/page/size） | 是 |
| POST | `/users` | 新增用户 | 是 |
| GET | `/users/{id}` | 用户详情 | 是 |
| PUT | `/users/{id}` | 编辑用户（不含密码） | 是 |
| DELETE | `/users/{id}` | 删除用户 | 是 |
| POST | `/users/{id}/reset-password` | 重置密码（默认 123456） | 是 |
| POST | `/users/{id}/toggle-status` | 启用/禁用 | 是 |
| GET | `/projects` | 项目列表（仅启用、未删除） | 是 |
| POST | `/projects` | 新建项目 | 是 |
| GET | `/projects/{id}` | 项目详情 | 是 |
| GET | `/projects/{id}/workspace` | 扫描工作空间一、二级目录 | 是 |
| POST | `/projects/{id}/workspace/init` | 初始化/补齐工作空间预置目录 | 是 |
| GET | `/projects/{id}/files?path=` | 递归文件树（相对路径，空为根） | 是 |
| GET | `/projects/{id}/files/content?path=` | 文件内容预览（≤512KB，文本） | 是 |
| POST | `/projects/{id}/files/mkdir` | 新建文件夹 `{ parent_path?, name }` | 是 |
| POST | `/projects/{id}/files/create` | 新建文件 `{ parent_path?, name, content? }` | 是 |
| PUT | `/projects/{id}/files/content` | 保存文本内容 `{ path, content }` | 是 |
| POST | `/projects/{id}/files/rename` | 重命名 `{ path, new_name }` | 是 |
| POST | `/projects/{id}/files/move` | 移动 `{ path, target_dir }` | 是 |
| DELETE | `/projects/{id}/files?path=` | 删除文件/文件夹（预置一级目录 403） | 是 |
| POST | `/projects/{id}/files/upload` | multipart：`parent_path` + `files` 多文件 | 是 |
| GET | `/projects/{id}/files/download?path=` | 文件直下 / 目录打包 zip | 是 |
| GET | `/projects/{id}/files/raw/{path}` | 原始字节（图片 / HTML 预览，内联） | 是 |
| GET | `/projects/{id}/envs` | 环境列表（自动保障 default 默认环境） | 是 |
| POST | `/projects/{id}/envs` | 新增环境 `{ key, name, description }` | 是 |
| PUT | `/projects/{id}/envs/{env_key}` | 更新环境 `{ name, description, enabled? }` | 是 |
| DELETE | `/projects/{id}/envs/{env_key}` | 删除环境（默认环境 403） | 是 |
| POST | `/projects/{id}/envs/{env_key}/default` | 设为默认（清除其他默认标记） | 是 |
| POST | `/projects/{id}/envs/{env_key}/toggle` | 切换启用/禁用（默认环境 403） | 是 |
| GET | `/projects/{id}/envs/{env_key}/variables` | 环境变量列表 | 是 |
| POST | `/projects/{id}/envs/{env_key}/variables` | 新增变量（同步 Key 到其他环境） | 是 |
| POST | `/projects/{id}/envs/{env_key}/variables/batch` | 批量新增变量 `{ variables: [...] }` | 是 |
| POST | `/projects/{id}/envs/{env_key}/variables/reload` | 重新从磁盘加载变量 | 是 |
| PUT | `/projects/{id}/envs/{env_key}/variables/{var_key}` | 更新变量（值只改当前环境） | 是 |
| DELETE | `/projects/{id}/envs/{env_key}/variables/{var_key}` | 删除变量（同步所有环境） | 是 |
| GET | `/projects/{id}/envs/{env_key}/context` | 变量上下文 `{ env_key, context }` | 是 |
| GET | `/projects/{id}/function-types` | 动态函数类型列表（首次自动初始化预置类型） | 是 |
| POST | `/projects/{id}/function-types` | 新增函数类型 `{ name }` | 是 |
| PUT | `/projects/{id}/function-types/{type_name}` | 重命名函数类型 `{ name }` | 是 |
| DELETE | `/projects/{id}/function-types/{type_name}` | 删除函数类型（类型下有函数时 400） | 是 |
| GET | `/projects/{id}/functions?keyword=&type=&include_disabled=` | 动态函数列表（支持关键字/类型/含禁用筛选） | 是 |
| POST | `/projects/{id}/functions` | 新增动态函数 | 是 |
| GET | `/projects/{id}/functions/{func_code}` | 动态函数详情 | 是 |
| PUT | `/projects/{id}/functions/{func_code}` | 更新动态函数（类型变更时移动文件） | 是 |
| DELETE | `/projects/{id}/functions/{func_code}` | 删除动态函数 | 是 |
| POST | `/projects/{id}/functions/{func_code}/toggle` | 切换启用/禁用（禁用返回 `{ enabled }`） | 是 |
| POST | `/projects/{id}/functions/{func_code}/run` | 测试执行 `{ env_key?, params? }` | 是 |
| PUT | `/projects/{id}` | 编辑项目（默认项目禁止） | 是 |
| DELETE | `/projects/{id}` | 删除项目（软删除，默认项目禁止） | 是 |

字段说明：`user` 出参为 `{ id, username, nickname, phone, role, status, created_at }`，
`role ∈ {admin, tester, dev, guest}`，`status ∈ {active, disabled}`。

`project` 出参为
`{ id, name, description, workspace_path, is_active, is_default, created_at, updated_at }`。
新建入参 `{ name, workspace_path?, description? }`：目录为空时落库为
`~/.huace_data/workspace/{项目名称}` 的绝对路径（可用 `WORKSPACE_ROOT` 覆盖根目录）；
填写了则使用填写路径（相对路径按用户主目录解析），新建时自动创建物理目录，
并按 `backend/config/workspace_template.json` 中 `directories` 列表初始化预置一级目录，
增删预置目录只需修改该配置文件。编辑入参 `{ name, workspace_path?, description?, is_active? }`；
删除只置软删除标记 `is_deleted`。`workspace_path` 与本地真实目录一一对应，
后续文件操作均以该目录为根。

扫描接口返回 `{ project_id, workspace_path, workspace_root, directories }`，其中
`workspace_root` 为默认工作空间根目录，`directories` 为一级目录数组，
节点结构 `{ name, path, children }`，`children` 为二级目录，
不返回文件与三级及更深的目录；目录不存在时返回 404。
默认项目（`is_default=true`）编辑与删除均返回 403；项目名称在未删除范围内唯一，冲突返回 400。

文件树接口返回 `{ project_id, workspace_path, workspace_root, preset_dirs, tree }`，
`preset_dirs` 为 `workspace_template.json` 中的预置一级目录名；`tree` 为递归节点：
`{ name, type, extension, path, rel_path, parent_path, size, modified_at, children }`，
`modified_at` 为毫秒时间戳；`type ∈ {directory, file}`；文件夹在前、文件在后，同层按名称排序；
隐藏项（`.` 开头）与符号链接不返回。
`path` 参数为工作空间内相对路径，空表示根目录；绝对路径、`..` 越界一律返回 400，目标不存在返回 404。
文件内容接口返回 `{ name, path, rel_path, extension, size, modified_at, encoding, is_binary, content }`，
`encoding` 为实际解码使用的编码（`utf-8` / `gbk`），二进制文件 `content=null` 且 `encoding=""`；
超过 512KB 返回 413，目录或越界路径返回 400，缺失文件返回 404。
初始化预置目录接口按 `workspace_template.json` 补齐缺失目录，已存在的目录不受影响。

文件操作接口由 `modules/project/operations.py` 实现，统一先经 `resolve_safe_path` 校验：

- 名称：必填、≤100 字符、不含 `/` `\`，禁止 `.` / `..` 与 `.` 开头的隐藏名
- 新建文件：无扩展名自动补 `.md`，内容为空生成 `# {文件名}`
- 保存：仅普通文件，上限 512KB（与预览一致），超限 413；重名、冲突一律 400
- 移动后路径 = 目标目录 / 原名；目录不能移动到自身或子孙；不能操作根目录（400）
- 删除：预置一级目录返回 403；目录用 `shutil.rmtree`
- 上传：同名自动改名 `name (1).ext`，单文件上限 20MB；`python-multipart` 解析
- 下载目录：标准库 `zipfile` 打包到临时目录，`FileResponse` + `BackgroundTask` 清理
- `raw`：路径形式 `/files/raw/{path}`，上限 20MB，`Content-Disposition: inline`；
  供 `<img>` / `<iframe>` 使用，路径形式可让 HTML 内的相对资源按同目录解析

环境管理（`modules/env`）按项目隔离，文件落在
`{workspace_path}/AI-环境变量/{环境key}/`：

- `meta.yaml`：`{ name, description, enabled, is_default }` 四个字段
- `env_var.yaml`：`{ 变量Key: { description, value } }`，保持写入顺序
- 环境 Key 仅允许英文字母（`^[A-Za-z]+$`），直接作为文件夹名，项目内唯一且大小写不敏感
- 环境列表接口会自动创建并保障 `default` 默认环境存在；默认标记始终唯一
- 默认环境不能禁用、不能删除；设为默认时会自动启用目标环境
- 新增环境的 `env_var.yaml` 初始为空，不继承其他环境的变量 Key
- 新增变量时同步 Key 到其他所有环境（值留空）；删除变量时从所有环境移除
- 更新变量时 `value` 只改当前环境，`description` 同步到其他环境，保证变量结构一致
- 用例执行通过 `GET .../context` 取 `{ 变量Key: 值 }` 统一注入，前端以 `{{变量Key}}` 占位符替换
- YAML 读写使用 `PyYAML`（`requirements.txt` 已声明），写入采用临时文件 + `os.replace`

动态函数管理（`modules/dynfunc`）按项目隔离，一个函数一个文件，落在
`{workspace_path}/AI-自动化测试/AI-动态函数管理/{类型}/{函数代码}.py`：

- 函数类型即一级子目录，预置 `数据生成`、`时间处理`、`通用工具`；
  类型目录首次访问时初始化，用户删除后不再自动重建
- 类型下有函数时禁止删除，需先移走或删除函数（400）
- 函数代码仅允许 `^[A-Za-z0-9_]+$`，作为文件名，项目内唯一且大小写不敏感
- 文件头 `# AIQE-META: {json}` 保存元数据：
  `{ code, name, description, enabled, params, outputs }`，
  业务代码位于 `AIQE-BODY-BEGIN/END` 之间，参数注入位于 `AIQE-PARAMS-BEGIN/END` 之间
- 标准执行入口 `execute(env_context="{}", params=None)`：把 `env_context` JSON 字符串解析为
  `context` 字典，再按输入参数配置从 `params` 取值、按类型转换并注入同名变量，最后执行代码体
- 参数对象 `{ code, name, type, required, default, description, test_value }`，
  `type ∈ {string, integer, number, boolean, array, object}`；
  输出对象 `{ code, name, type, description }`，`type` 额外支持 `any`
- 保存前做 AST 语法校验与安全校验：禁止 `os/sys/subprocess/socket/shutil/importlib` 等模块，
  禁止 `eval/exec/open/compile/__import__/input` 等调用，禁止魔术属性（`__class__` 等）
- 执行接口先校验函数启用状态（禁用 403）与必填参数（缺失 400），
  指定 `env_key` 时取该环境变量上下文并以 JSON 字符串传入，返回 `{ result, env_context, duration_ms }`

登录成功时同时下发 HttpOnly Cookie `aiqe_token`（`path=/api`、`samesite=lax`），
`get_current_user` 优先取 `Authorization: Bearer`，缺失时回退 Cookie；
浏览器内嵌请求（图片 / iframe）无法自定义请求头，依赖该 Cookie 鉴权，
退出登录时清除。前端仍以 Header 为主，测试与脚本无需改动。
