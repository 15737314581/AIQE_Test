# BACKEND_PROJECT.md · 后端开发规范

> 本文件是 `aiqe/backend/` 目录的唯一后端规范来源。任何新增/修改的后端代码都必须遵守本规范。

## 1. 技术栈

- Python 3.11 + FastAPI 0.115 + Uvicorn
- SQLAlchemy 2.0（MySQL 5.7 / utf8mb4 / PyMySQL）
- Pydantic v2（出入参与校验）、pydantic-settings（配置）
- PyJWT（HS256）+ bcrypt（密码哈希）
- python-multipart（工作空间文件上传的 multipart 解析）
- pytest + httpx（接口测试）

## 2. 目录结构

```
aiqe/backend/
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
│  │  ├─ dynfunc/         # 动态函数：router / service / schemas / codegen（代码文件落盘）
│  │  ├─ testcase/        # 自动化测试用例索引读取 + 手工用例同步：router / service / schemas
│  │  ├─ flow/            # 自动化流程编排：router / service / schemas（编排 YAML 落盘）
│  │  └─ plan/            # AI 自动化测试计划：router / service / schemas（计划 meta.yaml 落盘）
└─ tests/                 # conftest + 接口测试
```

## 3. 启动与配置

```bash
cd aiqe/backend
python run.py             # 自动使用 .venv，默认 http://127.0.0.1:8000 ，/docs 查看接口文档
```

- 可用环境变量覆盖：`APP_HOST`、`APP_PORT`、`APP_RELOAD`
- 启动日志自动写入 `aiqe/backend/log/<YYYY-MM-DD_HH-MM-SS>.txt`：每次启动新建一个文件，同时记录启动过程与访问日志（控制台仍会输出）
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
cd aiqe/backend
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
| GET | `/projects/{id}/test-cases/types` | 用例类型列表（读取 `AI-自动化测试用例/*/_index.yaml` 数量） | 是 |
| GET | `/projects/{id}/test-cases?type={类型}` | 指定类型下的用例列表（标题/模块/优先级/输入参数） | 是 |
| GET | `/projects/{id}/test-cases/{case_type}/{case_id}/yaml` | 用例 YAML 原文 | 是 |
| POST | `/projects/{id}/test-cases/sync` | 手工用例同步到自动化用例（按类型/平台落盘并覆盖更新索引） | 是 |
| GET | `/projects/{id}/automation-flows` | 编排列表（名称/说明/优先级/标签/节点数/更新时间） | 是 |
| POST | `/projects/{id}/automation-flows` | 新增编排 `{ name, description?, priority? }` | 是 |
| GET | `/projects/{id}/automation-flows/{flow_id}` | 编排详情（摘要 + 节点列表） | 是 |
| PUT | `/projects/{id}/automation-flows/{flow_id}` | 编辑编排 `{ name, description?, priority?, case_flows? }` | 是 |
| POST | `/projects/{id}/automation-flows/{flow_id}/copy` | 复制编排（新 ID，名称加「-副本」） | 是 |
| DELETE | `/projects/{id}/automation-flows/{flow_id}` | 删除编排（移除 YAML 文件） | 是 |
| GET | `/projects/{id}/automation-plans` | 计划列表（名称/说明/编排数/执行环境/执行策略/更新时间） | 是 |
| POST | `/projects/{id}/automation-plans` | 新增计划 `{ name, description? }` | 是 |
| GET | `/projects/{id}/automation-plans/{plan_key}` | 计划详情（摘要 + `flows` 编排 UUID 列表 + `notification`） | 是 |
| PUT | `/projects/{id}/automation-plans/{plan_key}` | 编辑计划 `{ name, description?, priority?, flows?, environment_key?, execution_strategy?, notification? }` | 是 |
| POST | `/projects/{id}/automation-plans/{plan_key}/copy` | 复制计划（新目录名作为 ID，名称加「-副本」） | 是 |
| POST | `/projects/{id}/automation-plans/{plan_key}/run` | 立即执行 `{ skills_dir?, system_prompt? }`，返回 `{ run_id, status, started_at, command }` | 是 |
| GET | `/projects/{id}/automation-plans/{plan_key}/run/{run_id}?offset=0` | 执行状态与增量日志（`logs` 从 `offset` 行开始） | 是 |
| GET | `/projects/{id}/automation-plans/{plan_key}/runs` | 当前计划的执行记录（最新 50 条，含每个编排状态与日志尾部） | 是 |
| DELETE | `/projects/{id}/automation-plans/{plan_key}` | 删除计划（移除计划目录） | 是 |
| GET | `/projects/{id}/automation-reports` | 报告计划汇总（`plan_id / run_count / total_cases / passed_cases / failed_cases / skipped_cases / pass_rate / fail_rate`） | 是 |
| GET | `/projects/{id}/automation-reports/{plan_id}` | 单计划汇总 + 每次执行（`report_id / executed_at / total / passed / failed / skipped / duration_ms / duration_text`） | 是 |
| GET | `/projects/{id}/automation-reports/{plan_id}/{report_id}/detail` | 单次执行完整详情（用例、步骤、附件内容、环境、前置/后置），供前端弹窗渲染 | 是 |
| GET | `/projects/{id}/automation-reports/{plan_id}/{report_id}/download` | 单次执行目录打包下载 zip | 是 |
| DELETE | `/projects/{id}/automation-reports/{plan_id}/{report_id}` | 删除单次执行的时间戳目录 | 是 |
| GET | `/projects/{id}/dashboard` | 全局数据报表：手工用例分布 + 自动化执行汇总（见下方说明） | 是 |
| PUT | `/projects/{id}` | 编辑项目（默认项目禁止） | 是 |
| DELETE | `/projects/{id}` | 删除项目（软删除，默认项目禁止） | 是 |

字段说明：`user` 出参为 `{ id, username, nickname, phone, role, status, created_at }`，
`role ∈ {admin, tester, dev, guest}`，`status ∈ {active, disabled}`。

AI 自动化测试报告数据来自项目工作空间，不落数据库：
`AI-自动化测试报告/<测试计划ID>/<时间戳>/allure-results/*-result.json`。
用例总数按 `*-result.json` 数量统计，`status` 为 `passed` 计入成功，
`failed` / `broken` 计入失败，其余计入跳过；通过率 = 成功数 / 用例总数，
失败率 = 失败数 / 用例总数（保留 4 位小数）；单次耗时取 `max(stop) - min(start)`，
目录名解析失败时退回目录修改时间。`plan_id` / `report_id` 会做路径穿越校验，
非法标识返回 400，目录不存在返回 404。

`/detail` 返回结构：`plan_id / report_id / executed_at / duration_text /
stats{total,passed,failed,skipped} / environment[{key,value}] /
containers[{title,steps}] / cases[{name,status,status_label,status_class,suite,
duration_text,description_html,message,trace,steps,attachments}]`；步骤递归包含
`steps`，附件为 `{name,type,kind,html|code|data_uri}`，其中文本附件由后端按
轻量 Markdown 子集（标题/列表/代码块/行内样式）转成 HTML，图片转 data URI，
JSON 原样保留为代码块。

步骤状态取值：allure 的步骤 `status` 只表示执行时是否抛异常，编排任务失败但流程继续时
仍为 `passed`。因此后端会额外解析步骤附件中名为 `Output` 的 JSON 任务结果，
其 `status ∈ {FAIL, FAILED, ERROR, BROKEN}` 时该步骤判定为失败（`status_class=fail`），
其余情况沿用 allure 状态。

全局数据报表（`modules/dashboard`）只读聚合当前项目工作空间，不落数据库：

- 手工用例读取 `AI-测试用例/` 下全部 `*.md`，以二级标题（`## `）切分用例，
  仅统计包含「用例名称 / 优先级」信息表格的段落；模块取 `AI-测试用例/` 下的一级目录，
  根目录文件归入「根目录」；优先级从表格值中提取 `P0` / `P1` / `P2` / `P3`，缺失记「未标注」
- 自动化统计复用编排、计划与报告模块：编排数取 `AI-自动化测试编排/*.yaml|*.yml` 文件数，
  计划数取 `AI-自动化测试计划/` 下含 `meta.yaml` 的目录数；
  执行次数、累计用例数、整体通过率与最近 10 次通过率趋势来自 `AI-自动化测试报告/` 全部时间戳目录
- 目录缺失或不可读时返回零值，不抛出异常，保证报表页始终可打开
- 返回结构：
  `{ project_id, generated_at, manual{total,file_count,modules[{name,count}],priorities[{name,count}]},
  automation{flow_count,plan_count,run_count,case_count,pass_rate,trend[{executed_at,plan_id,total,
  passed,pass_rate}]} }`；`file_count` 为包含有效用例的 Markdown 文件数；
  通过率为 0-1 小数，趋势按执行时间升序、最多 10 条

`project` 出参为
`{ id, name, description, workspace_path, is_active, is_default, created_at, updated_at }`。
新建入参 `{ name, workspace_path?, description? }`：目录为空时落库为
`~/.huace_data/workspace/{项目名称}` 的绝对路径（可用 `WORKSPACE_ROOT` 覆盖根目录）；
填写了则使用填写路径（相对路径按用户主目录解析），新建时自动创建物理目录，
并按 `aiqe/backend/config/workspace_template.json` 中 `directories` 列表初始化预置一级目录，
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
`{workspace_path}/AI-动态函数管理/{类型}/{函数代码}.py`，
旧数据位于 `{workspace_path}/AI-自动化测试/AI-动态函数管理`，读取时自动兼容：

- 函数类型即一级子目录，预置 `数据生成`、`时间处理`、`通用工具`；
  类型目录首次访问时初始化，用户删除后不再自动重建
- 类型下有函数时禁止删除，需先移走或删除函数（400）
- 函数代码仅允许 `^[A-Za-z0-9_]+$`，作为文件名，项目内唯一且大小写不敏感
- 文件头 `# AIQE-META: {json}` 保存元数据：
  `{ code, name, description, enabled, params, outputs }`，
  业务代码位于 `AIQE-BODY-BEGIN/END` 之间，参数注入位于 `AIQE-PARAMS-BEGIN/END` 之间；
  同时兼容 `# AIQE_DYNAMIC_FUNCTION_META {json}` 旧标记（字段 `function_code/function_name/value_type`）
- 标准执行入口 `execute(env_context="{}", params=None)`：把 `env_context` JSON 字符串解析为
  `context` 字典，再按输入参数配置从 `params` 取值、按类型转换并注入同名变量，最后执行代码体
- 参数对象 `{ code, name, type, required, default, description, test_value }`，
  `type ∈ {string, integer, number, boolean, array, object}`；
  输出对象 `{ code, name, type, description }`，`type` 额外支持 `any`
- 保存前做 AST 语法校验与安全校验：禁止 `os/sys/subprocess/socket/shutil/importlib` 等模块，
  禁止 `eval/exec/open/compile/__import__/input` 等调用，禁止魔术属性（`__class__` 等）
- 执行接口先校验函数启用状态（禁用 403）与必填参数（缺失 400），
  指定 `env_key` 时取该环境变量上下文并以 JSON 字符串传入，返回 `{ result, env_context, duration_ms }`

自动化测试用例只读接口（`modules/testcase`）数据来源为
`{workspace_path}/AI-自动化测试用例/{类型}/_index.yaml`，索引结构
`{case_id: {case_path: 模块/文件.yaml}}`，`case_path` 相对于类型目录：

- 类型列表：目录不存在返回空数组；索引格式错误返回 400 中文提示；按名称排序
- 用例列表：读取用例 YAML 的 `case_title`、`case_priority`、`case_content.steps`，
  从步骤中按出现顺序去重提取 `{{变量}}` 作为 `inputs`；文件缺失/解析失败时标题降级为
  `{case_id}（用例文件缺失或解析失败）`，不阻塞列表；按模块、标题排序
- 用例 YAML 原文：先经索引解析 `case_path`，并校验目标必须位于类型目录内（路径穿越 400），
  返回 `{ case_id, case_type, case_path, content }`
- 类型参数非法（含 `/`、`\`、`.`、`..`）返回 400，索引/用例文件缺失返回 404

手工用例同步（`POST /projects/{id}/test-cases/sync`）请求体：
`{ source_path, case_type, case_title, case_id?, case_priority?, case_precondition?,
platform?, steps?, expected?, request? }`，其中 `case_type ∈ {apitest, uitest}`：

- `source_path` 必须是工作空间 `AI-测试用例/` 下的文件，模块名取该文件的直接父目录名，
  根目录文件归入「默认」；路径越界或文件不存在返回 400/404
- 目录路由：`apitest → api`；`uitest` 的平台含「安卓/android」→ `app`、
  含「浏览器/web」→ `web`、无平台 → `ui`
- `case_id` 为 32 位十六进制时直接使用，否则按 `source_path + 标题` 生成稳定 MD5，
  保证同一用例重复同步命中同一条索引
- 写入 `AI-自动化测试用例/{目标类型}/{模块}/{case_id}.yaml`，字段为
  `case_id / case_type / case_priority / case_title / case_precondition /
  case_content{...} / updated_at`
- `case_content` 结构按目标类型区分：
  - `api`：`{ request{url,method,headers,urlParams,bodyParams}, expected }`，
    其中 `headers / urlParams / bodyParams` 均为 `[{name,value,desc}]`；
    `request.url` 中的 `{{ URL }}` 由前端统一转换为 `{{api_project_url}}`
  - 其它类型：`{ steps, expected }`
- 索引 `{目标类型}/_index.yaml` 按 `case_id` 覆盖更新
  `{case_id, case_title, case_path, case_type, case_priority, updated_at}`，
  已存在时返回 `updated=true`，不重复追加；模块目录与索引不存在时自动创建
- 返回 `{ case_id, case_type, case_path, target_dir, updated }`，
  `target_dir` 形如 `AI-自动化测试用例/app/个人中心`，供前端成功提示直接展示

自动化流程编排（`modules/flow`）按项目隔离，一个编排对应一个 YAML 文件，落在
`{workspace_path}/AI-自动化测试编排/{编排ID}.yaml`：

- 编排 ID 为 UUID v4，文件名即 ID；路径参数校验 `^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$`，
  防止路径穿越；目录不存在时自动创建
- 文件字段与参考系统一致：`{ name, priority, tags, description, case_flows }`；
  新增时 `priority` 默认 `medium`、`tags` 与 `case_flows` 为空数组，
  不落盘 `id` 与更新时间，ID 取文件名、更新时间取文件修改时间
- 字段校验：编排名称 1-200 位、说明不超过 5000 位、
  用例等级仅允许 `high / medium / low`，非法值返回 422 中文提示
- `case_flows` 为扁平节点数组，数组顺序即执行顺序，支持两类节点：
  动态函数 `{ title, type: dynamic-function, source_id, input_datas, output_datas }`、
  测试用例 `{ title, type: test-case, source_id, case_type, case_path, input_datas, output_datas }`；
  参数项为 `{ name, value }`
- 列表按更新时间倒序，仅返回 `node_count`（即 `case_flows` 长度）不返回节点内容；
  兼容早期生成的 `nodes` 字段，内容无法解析时按文件名兜底，不阻塞列表
- 新增由后端生成 UUID；复制生成新 UUID、名称追加「-副本」、`case_flows` 深拷贝；
  编辑整体写回名称、说明、用例等级与 `case_flows`（未传 `case_flows` / `priority` 时保留原值），
  `tags` 沿用原文件，文件修改时间即更新时间；删除仅移除对应 YAML 文件
- YAML 读写使用 `PyYAML`，写入采用临时文件 + `os.replace`

AI 自动化测试计划（`modules/plan`）按项目隔离，一个计划对应一个目录，落在
`{workspace_path}/AI-自动化测试计划/plan-{YYYYMMDD}-{HHMMSS}-{计划名称}/meta.yaml`：

- 计划 ID 与目录名一致，写入 `meta.yaml` 的 `id` 字段（如 `plan-20261120-120523-测试一下`）；
  目录名由创建时间与名称组成，非法字符替换为 `-`、超长截断，创建后不随改名变化；
  同名同秒创建时追加短 ID 防冲突
- `meta.yaml` 字段顺序固定：`{ id, name, description, priority, environmentKey,
  executionStrategy, flows, notification, created_at }`；`priority ∈ {high, medium, low}`（默认 `medium`），
  `environmentKey` 未配置时为 `null`，`executionStrategy ∈ {serial, parallel}`（新增默认 `serial`）
- `flows` 为编排摘要对象数组（顺序即执行顺序），每项固定为
  `{ sourceFlowId, sourceFlowFile, name, priority, tags }`；写入时从编排文件实时读取名称、优先级、标签与文件名
- `notification` 为 `{ channels: [email|wecom|feishu], recipients: 逗号分隔字符串 }`
- 字段校验：计划名称 1-200 位、说明不超过 5000 位、接收人不超过 1000 位，
  非法值返回 422 中文提示；`flows` 最多 200 个并自动去重
- 列表读取目录下所有包含 `meta.yaml` 的子目录，按 `meta.yaml` 文件修改时间倒序；仅返回编排数量 `flow_count`；
  详情接口额外返回规范化后的编排 ID 列表 `flows` 与 `notification` 供编辑页回显
- 路径参数 `plan_key` 兼容计划 ID 与目录名（禁止 `/`、`\`、`.` 开头），均未命中返回 404
- 编辑整体写回名称、说明、优先级、编排摘要列表、执行环境、执行策略与通知配置，并保留 `created_at`；
  未传的字段保留原值；传入 `flows` 时校验每个编排仍存在于 `AI-自动化测试编排/`，缺失返回 400
- 复制生成新目录名作为 ID、名称追加「-副本」，其余字段深拷贝（历史字符串或 dict 编排会规范化为摘要对象）；
  删除使用 `shutil.rmtree` 移除整个计划目录
- `created_at` 写入时间格式为 `YYYY-MM-DD HH:MM:SS`；更新时间不落盘，统一取 `meta.yaml` 文件修改时间
- YAML 读写使用 `PyYAML`，写入采用临时文件 + `os.replace`

立即执行与执行记录（`modules/plan/execution.py`）：

- 执行命令：`huace-test-runner test --project-dir <工作空间> --plan-id <计划ID>
  --skills-dir <skills目录> --system-prompt <系统提示词>`；
  执行器存在两种 CLI 形态（带 `test` 子命令的 pytest 集成版、直接传参的 agent 调度版），
  后端通过 `test --help` 的 usage 行自动判断，无需额外配置；
  执行器由 `settings.test_runner_bin` 指定（默认 `huace-test-runner`，可用 `aiqe/backend/.env` 的
  `TEST_RUNNER_BIN` 覆盖），支持 PATH 中的命令或绝对路径，找不到返回 400
- `skills_dir` 默认 `.aiqe/skills`，相对路径按项目工作空间解析；`system_prompt` 默认提示词为
  「task 类型 api 结合 huace-api-cli，web 结合 huace-web-cli」，最长 8000 位
- 执行器进程环境 = 后端进程环境 + 计划所选 `environmentKey` 在
  `AI-环境变量/{环境key}/env_var.yaml` 中的非空变量；界面「环境配置」里的
  `AGENT_AI_API_KEY` 等变量会直接注入执行器，无需再维护项目根 `.env`
- 计划没有编排时返回 400；同一计划运行中再次启动返回 409；串行/并行由执行器读取 `meta.yaml` 自行处理
- 执行记录落在 `{workspace_path}/AI-自动化测试记录/{plan_id}/{run_id}/`：
  `record.json` + `run.log`，`run_id` 形如 `YYYYMMDD-HHMMSS-{8位随机}`；
  `record.json` 字段为
  `{ runId, planId, planName, status, strategy, environmentKey, command, startedAt,
  finishedAt, exitCode, flows }`，`flows` 每项为
  `{ flowId, name, status, startedAt, finishedAt, durationMs, log }`
- 编排状态来源优先级：执行器日志关键词 → `AI-自动化测试报告/{plan_id}/{run_id}/allure-results`
  → 退出码兜底；退出码 0 为成功，非 0 为失败，失败后未完成的编排记为 `skipped`
- 计划列表与详情额外返回 `run_status`、`last_run_id`：优先取进程内运行状态，其次最新执行记录；
  进程重启后运行状态以执行记录为准
- 通知尚未接入：执行结束后后端控制台打印「将通知 {接收人}（渠道：…）」占位

登录成功时同时下发 HttpOnly Cookie `aiqe_token`（`path=/api`、`samesite=lax`），
`get_current_user` 优先取 `Authorization: Bearer`，缺失时回退 Cookie；
浏览器内嵌请求（图片 / iframe）无法自定义请求头，依赖该 Cookie 鉴权，
退出登录时清除。前端仍以 Header 为主，测试与脚本无需改动。
