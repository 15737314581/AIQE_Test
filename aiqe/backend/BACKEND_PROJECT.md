# BACKEND_PROJECT.md · 后端开发规范

> 本文件是 `aiqe/backend/` 目录的唯一后端规范来源。任何新增/修改的后端代码都必须遵守本规范。

## 1. 技术栈

- Python 3.11 + FastAPI 0.115 + Uvicorn
- SQLAlchemy 2.0（MySQL 5.7 / PostgreSQL 16 双支持，`DB_DIALECT` 切换；PyMySQL / psycopg）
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
│  │  ├─ plan/            # AI 自动化测试计划：router / service / schemas（计划 meta.yaml 落盘）
│  │  ├─ agent/           # 智能体中心：router / service / schemas / models（配置落库 + 工作空间目录）
│  │  └─ chat/            # Agent 对话：AgentScope 接入 router / service / schemas
└─ tests/                 # conftest + 接口测试
```

## 3. 启动与配置

```bash
cd aiqe/backend
python run.py             # 自动使用 .venv，默认 http://127.0.0.1:8000 ，/docs 查看接口文档
```

- 可用环境变量覆盖：`APP_HOST`、`APP_PORT`、`APP_RELOAD`
- 启动日志自动写入 `aiqe/backend/log/<YYYY-MM-DD_HH-MM-SS>.txt`：每次启动新建一个文件，同时记录启动过程与访问日志（控制台仍会输出）
- `run.py` 额外给根 logger 挂同一文件 handler（级别 INFO），因此 `app.*` 业务日志（如对话的「当前工作区」）同样落盘
- 配置只从 `app.core.config.settings` 读取；新增配置项必须同步 `.env.example`
- 首次启动自动建库、建表并写入种子账号（7 条），无需手工执行 SQL
- 数据库：`DB_DIALECT` 切换 `mysql`（默认）/ `postgresql`，其余连接参数共用
  - MySQL：`127.0.0.1:3306`（`DB_PORT` 留空即 3306），库 `aiqe_project`；测试库 `aiqe_project_test`
  - PostgreSQL：`127.0.0.1:5432`（`DB_PORT` 留空即 5432），库 `aiqe_project`，建库自动使用 `UTF8` 编码；测试库 `aiqe_project_test`
  - 切库示例：`DB_DIALECT=postgresql DB_USER=postgres DB_PASSWORD= python run.py`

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
- 双库兼容：业务代码只能写 SQLAlchemy 通用表达式，禁止 MySQL/PG 专有 SQL（如 `CREATE DATABASE IF NOT EXISTS`、`date_format`）
- 模糊搜索统一 `.ilike(...)`，保持 MySQL 与 PostgreSQL 的大小写行为一致；建库/删库的方言分支只允许出现在 `core/database.py` 与 `tests/conftest.py`
- 库名会拼进 DDL，必须经 `check_identifier` 白名单校验后才能使用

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
- 双库都要跑通：默认跑 MySQL；切 PG 用 `DB_DIALECT=postgresql DB_USER=postgres DB_PASSWORD= .venv/bin/python -m pytest -q`
- 至少覆盖：正常流程、参数校验（422）、未登录（401）、无权限/禁用（403）、不存在（404）、重复（409）
- 提交代码前必须全绿；修复缺陷时先补一条能复现的用例

## 11. 接口清单（/api/v1）

| 方法 | 路径 | 说明 | 鉴权 |
| --- | --- | --- | --- |
| POST | `/chat`（及 `/api/chat`） | 与 Agent 对话，支持 session_id 多轮与 project_id 工区绑定 | 是 |
| POST | `/chat/stream`（及 `/api/chat/stream`） | 与 Agent 对话，SSE 流式输出 | 是 |
| POST | `/agent-sessions` | 创建会话（确定 agent_id / acp_session_id / cwd） | 是 |
| GET | `/agent-sessions` | 会话列表（project_id / agent_id / limit 过滤） | 是 |
| GET | `/agent-sessions/{id}` | 会话详情 | 是 |
| GET | `/agent-sessions/{id}/messages` | 会话历史消息（仅用户/助手文本，limit 取最后 N 条） | 是 |
| POST | `/agent-sessions/{id}/stop` | 停止会话（reason 选填） | 是 |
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
| GET | `/models` | 模型列表（默认模型在前） | 是 |
| POST | `/models` | 新增模型（首条自动默认） | 是 |
| PUT | `/models/{id}` | 编辑模型（Key 留空不修改） | 是 |
| DELETE | `/models/{id}` | 删除模型 | 是 |
| POST | `/models/{id}/default` | 设为默认模型 | 是 |
| GET | `/prompts` | 提示词列表（更新时间倒序） | 是 |
| POST | `/prompts` | 新增提示词（名称/内容必填） | 是 |
| PUT | `/prompts/{id}` | 编辑提示词 | 是 |
| DELETE | `/prompts/{id}` | 删除提示词 | 是 |
| GET | `/knowledge` | 知识库目录列表（project_id + path） | 是 |
| GET | `/knowledge/tree` | 知识库文件夹树（仅目录） | 是 |
| GET | `/knowledge/search` | 按文件名搜索知识库（含子文件夹） | 是 |
| GET | `/knowledge/content` | 读取文件内容（文本正文 / 二进制标记） | 是 |
| GET | `/knowledge/download` | 下载知识库文件 | 是 |
| DELETE | `/knowledge` | 删除知识库文件或文件夹 | 是 |
| POST | `/knowledge/folders` | 新建知识库文件夹 | 是 |
| POST | `/knowledge/upload` | 上传文档（multipart：project_id + parent_path + files） | 是 |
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

Agent 对话（`modules/chat`）基于 AgentScope 2.x，支持流式输出、多轮会话与工作区工具：

- 依赖 `agentscope==2.0.12`，缺省模型为 DashScope `qwen-plus`；
  模型名由 `AI_CHAT_MODEL` 覆盖，密钥由 `DASHSCOPE_API_KEY` 提供（见 `.env.example`）
- 接口 `POST /api/chat`（等价别名 `/api/v1/chat`），入参
  `{ message, session_id?, project_id?, workspace?, model_id?, agent_id? }`，出参
  `{ code, message, data: { reply, session_id } }`；两个对话接口均需登录
- 智能体选择：传 `agent_id` 时读取智能体中心配置，用其绑定的模型、系统提示词、
  Skill 目录与 MCP 配置文件组装 Agent；智能体绑定的模型优先于请求里的 `model_id`，
  未绑定模型时回退到 `model_id` / 默认模型。智能体不存在返回 404；
  绑定的 Skill 目录或 MCP 配置缺失时跳过并打印告警，不阻断对话
- Skill / MCP：Skill 以目录路径交给 `Toolkit(skills_or_loaders=...)`，由 AgentScope
  自动注入技能说明并提供 Skill 查看工具；MCP 按配置构建 `MCPClient`，命令型（stdio）
  以长连接在对话期间保持、结束后关闭，HTTP 型按无状态调用；单个 MCP 连接失败只跳过
  该 MCP。未传 `agent_id` 时保持原有默认对话（仅工作区工具）
- 每条消息打印 `当前智能体：<名称>（id=...，模型=...，Skill n 个[...]，MCP n 个[...]）`
  与 `当前模型：...`，便于确认本次加载的能力
- 工作区上下文：`workspace` 为当前项目工作区路径（前端从当前选中项目带入），
  优先级为 会话记录 `cwd` > 本次 `workspace` > `project_id` 解析出的路径 >
  智能体所属项目 > 会话已保存的路径；
  收到后写入会话同目录的 `<session_id>.workspace.json`，后续未重复传入时自动复用；
  每条消息都会在日志中打印 `当前工作区：<路径>（session_id=...）`
- 模型选择：入参 `model_id` 指定模型中心里的模型，不传时取默认模型；都为空时回退到
  `.env` 的 DashScope 配置（Key 缺失返回 503）。模型按 `provider` 构建 AgentScope 客户端：
  `openai` / `moonshot` / `volcengine` / `gemini` / `xai` / `minimax` / `ollama` → `OpenAIChatModel`（OpenAI 兼容协议），`dashscope` → `DashScopeChatModel`，
  `deepseek` → `DeepSeekChatModel`，`anthropic` → `AnthropicChatModel`；
  `base_url` 未填时用各接口类型的默认值（DashScope 为
  `https://dashscope.aliyuncs.com/compatible-mode/v1`）
- 每条消息打印 `当前模型：<名称>（id=...，provider/model_code，base_url=...）`，
  不打印 Key；`model_id` 不存在返回 404「模型不存在」
- 模型身份：在系统提示词末尾注入当前模型名称/代码/接口类型，并声明「历史对话中的旧模型描述作废，
  以本条为准」，避免同一会话切换模型后模型复述历史里的旧模型名；用户询问时要求如实回答
- 会话自愈：若模型上一轮只发出工具调用、未产生结果，会话状态会残留未完成调用，
  再次请求时 AgentScope 抛 `Agent is waiting for ... tool calls ... received no events`；
  服务端识别该异常后自动删除损坏的会话状态并重试一次（内存随之清空），
  避免用户被永久卡死；流式下仅在尚无文本输出时触发重试
- 会话状态：`session_id`（8-64 位字母数字下划线中划线，推荐 UUID）对应一份 AgentScope
  `AgentState`，落盘在 `CHAT_SESSION_DIR`（默认 `aiqe/backend/data/chat_sessions/`，
  已加入 .gitignore）。请求先恢复状态再执行、结束后原子写回，因此同一会话真正多轮；
  状态文件缺失或损坏时按新会话处理，同一会话的并发请求串行执行
- 工作区绑定：传 `workspace` 或 `project_id` 时解析工作区路径，用 `LocalBackend` 挂载
  `Read / Write / Edit / Bash / Glob / Grep` 六个工具（Bash 需显式传 `cwd` 才是工作区目录），
  系统提示词同时声明工作区根目录；项目不存在返回 404，不传则纯对话
- 长期记忆：传入 `agent_id` 时，把该智能体创建时落库的工作目录作为稳定 workdir，
  挂载 AgentScope `AgenticMemoryMiddleware`（默认 LocalBackend，`memory_dir="Memory"`），
  并在系统提示词末尾追加「长期记忆使用约定」；首次对话自动创建 `Memory/MEMORY.md`，
  记忆以本地 Markdown 文件保存，同一智能体跨会话复用、不同智能体目录互相隔离。
  Memory 目录同时加入 `permission_context.working_directories`，对话 Agent 使用 BYPASS 权限，
  保证 Write / Edit 写入记忆不会被拒；不引入向量数据库或额外服务
- 模型客户端在进程内复用；未配置 Key 返回 503，模型调用异常返回 502，均为中文提示
- 流式接口 `POST /api/chat/stream`（别名 `/api/v1/chat/stream`）返回
  `text/event-stream`，事件四种：`delta`（`{ delta }` 增量文本）、
  `status`（`{ phase, tool?, text }`，思考 / 工具调用阶段提示，`phase` 取
  `thinking` / `tool`）、`error`（`{ message }`，流中途异常只能以事件下发）、
  `done`（`{}` 结束标记）；构建模型失败仍在响应开始前按统一 JSON 结构返回（如 503），
  结束时同样保存会话状态
- 流式保活与卡死兜底：没有事件时按 `HEARTBEAT_INTERVAL`（15 秒）下发 SSE 注释帧
  `: ping`，连续空闲超过 `IDLE_TIMEOUT`（900 秒，需大于 Bash 工具 10 分钟上限）
  以 `error` 事件下发「响应超时」并结束，避免前端永久停在「思考中」；
  思考正文与工具输出不下发，只给阶段提示

模型中心（`modules/model`，表 `ai_models`）：维护平台可用的模型配置，供后续对话模型选择使用。

- 字段：名称（必填，1-100 位）、接口类型（必填）、模型代码（必填，1-100 位）、
  `base_url`（选填，留空用接口默认地址）、Key（选填，本地模型可不填）、
  是否默认、创建/更新时间
- 接口类型取值：`openai` / `anthropic` / `deepseek` / `dashscope` / `moonshot` /
  `volcengine` / `gemini` / `xai` / `minimax` / `ollama`
- Key 仅在数据库内保存，出参统一为脱敏值 `key_masked`（保留前 3 位与后 4 位），
  编辑接口 `api_key` 留空表示沿用原值
- 默认模型全局唯一：平台第一条记录自动设为默认；`POST /models/{id}/default`
  会先清空其他记录的默认标记再设置当前记录
- 接口：`GET/POST /models`、`PUT/DELETE /models/{id}`、`POST /models/{id}/default`，
  均需登录；模型不存在返回 404，参数不合法返回 422

提示词中心（`modules/prompt`，表 `ai_prompts`）：维护平台常用的系统提示词，供 AI 对话与
自动化场景复用。

- 字段：名称（必填，1-100 位）、内容（必填，≤20000 位）、创建/更新时间
- 列表按 `updated_at` 倒序返回，响应含完整 `content`，页面自行截取摘要展示
- 接口：`GET/POST /prompts`、`PUT/DELETE /prompts/{id}`，均需登录；
  提示词不存在返回 404，名称/内容为空返回 422

知识库（`modules/knowledge`）：维护项目工作空间下的 `AI-知识库/` 目录，
所有接口路径均相对于知识库根目录（空字符串表示根目录）。

- 根目录不存在时首次访问自动创建；同时已加入 `config/workspace_template.json`
  预置目录，新建项目初始化时一并创建
- 目录列表：`GET /knowledge?project_id=&path=` 返回
  `{path, breadcrumbs, folders, files}`，文件夹在前、文件在后；
  `path` 不存在返回 404，目标不是文件夹返回 400
- 文件夹树：`GET /knowledge/tree?project_id=` 返回含根节点（name=AI-知识库、path="")
  的纯文件夹递归树，文件不参与
- 新建文件夹：`POST /knowledge/folders`，入参 `{project_id, parent_path, name}`；
  名称校验与工作空间文件规则一致（非空、≤100、禁止路径分隔符与 . 开头），同名返回 400
- 上传：`POST /knowledge/upload`（multipart：`project_id` + `parent_path` + `files`），
  单文件上限 20MB，同名文件自动追加 (1)、(2) 序号
- 搜索：`GET /knowledge/search?project_id=&keyword=` 按文件名递归匹配（不区分大小写），
  只返回文件，按修改时间倒序，最多 200 条；关键字为空返回空数组
- 预览：`GET /knowledge/content?project_id=&path=` 复用工作空间读取逻辑，
  文本返回正文与编码，二进制返回 `is_binary=true`、`content=null`，超过 512KB 返回 413
- 下载：`GET /knowledge/download?project_id=&path=` 返回附件；文件夹返回 400
- 删除：`DELETE /knowledge?project_id=&path=` 支持文件与文件夹，删除根目录返回 400，
  不存在返回 404；统一经 `resolve_safe_path` 拦截越界路径
- 目录穿越（如 `../`）统一返回 400；复用工作空间文件工具的 `resolve_safe_path` 校验

Skill 中心（`modules/skill`）：管理当前项目工作空间下的 `.aiqe/skills/` 目录，
每个 Skill 是一个独立子目录，目录内包含 `SKILL.md`。

- 列表：`GET /skills?project_id=`，只扫描该项目工作空间的 `.aiqe/skills/`，
  返回 `{total, items}`，按 SKILL.md 更新时间倒序；目录不存在时返回空列表
- 新增：`POST /skills`，入参 `{project_id, name, description, content}`；
  `name` 作为目录名（1-64 位，允许中文/字母/数字/空格/`_`/`.`/`-`，禁止路径分隔符与 `..`），
  生成 `SKILL.md`：`---` front matter 写 `name` / `description`，正文为 `content`；
  目录已存在返回 409
- 详情：`GET /skills/{name}?project_id=` 返回名称、说明与 Markdown 正文
- 编辑：`PUT /skills/{name}`，入参 `{project_id, content, description?}`；改写正文，
  名称（目录名）不可变，传 `description` 时同步更新 front matter，不传则保留原值；
  写入后 SKILL.md 的 mtime 即新的更新时间；不存在返回 404
- 删除：`DELETE /skills/{name}?project_id=` 删除整个 Skill 目录，不存在返回 404
- 上传：`POST /skills/upload?project_id=`（multipart `file`），仅接受 `.zip` 且不超过 20MB；
  解压到 `.aiqe/skills/`，跳过 `__MACOSX` 与根目录散文件，校验路径穿越（含 `..` 直接 400）；
  顶层目录必须包含 `SKILL.md`，否则清理并 400；与已有 Skill 同名返回 409
- Skill 严格按项目隔离，所有接口均需登录

MCP 中心（`modules/mcp`）：管理当前项目工作空间下的 `.aiqe/mcp/` 目录，
每个 MCP 对应一个 JSON 配置文件（`<名称>.json`），结构为
`{"mcpServers": {"<名称>": {...}}}`。

- 列表：`GET /mcps?project_id=`，只扫描该项目 `.aiqe/mcp/*.json`，返回 `{total, items}`，
  每项含 `name`（文件名去扩展名）、`type`（有 `command` 为 command，有 `url` 为 http，
  否则 unknown）、`description`、`updated_at`；解析失败的配置以 `unknown` 占位不报错
- 名称规则：1-100 位，允许中文 / 字母 / 数字 / 空格 / `_` / `.` / `-`，禁止 `..` 与路径分隔符
- 表单新增：`POST /mcps`，入参
  `{project_id, name, type, target, env, description}`；`type=command` 时 `target` 按空白拆分，
  第一个写 `command`、其余写 `args`（数组）；`type=http` 写 `url`，`env` 为键值对象；
  重名返回 409，非法名称 422
- JSON 新增：`POST /mcps/json`，入参 `{project_id, content}`；校验 `mcpServers` 为非空对象
  且仅含一个 MCP，文件名取该 key；JSON 非法或结构不符返回 400
- 查看：`GET /mcps/{name}?project_id=` 返回结构化字段
  `{name, type, command, args, url, env, description, updated_at, content}`，
  其中 `content` 为格式化后的 JSON 全文
- 保存：`PUT /mcps/{name}?project_id`（`project_id` 也可放在 body），入参
  `{project_id, name, type, command, args, url, env, description}`；
  `type=command` 写 `command` 与 `args` 并清除 `url`，`type=http` 写 `url` 并清除
  `command`/`args`；在原配置上合并，保留 `headers` 等表单外字段；
  名称变化时同步重命名文件，目标已存在返回 409，不存在返回 404，缺少命令/地址返回 422
- 按 JSON 原文保存：`PUT /mcps/{name}/json`，入参 `{project_id, content}`；
  校验 JSON 合法、`mcpServers` 非空且仅含一个对象，按该 key 写盘；
  key 与文件名不同时同步重命名，目标已存在返回 409，原配置不存在返回 404
- 删除：`DELETE /mcps/{name}?project_id=` 删除对应配置文件，不存在返回 404
- MCP 严格按项目隔离，所有接口均需登录

智能体中心（`modules/agent`）：配置存 `agent_configs` 表，新增时为每个智能体在项目
工作空间下创建 `.aiqe/agents/agent_时间戳/` 目录，并把相对路径写入 `workspace_path`。
表字段：`id / name / description / system_prompt / model / skills(JSON) / mcp(JSON) /
workspace_path / project_id / enabled / created_at / updated_at`，
`(project_id, name)` 唯一；`model` 存模型 ID 文本，`skills` 存 Skill 目录名数组，
`mcp` 存 MCP 名称数组。

- 列表：`GET /agents?project_id=`，按更新时间倒序返回 `{total, items}`，
  每项含 `id`、`name`、`description`、`model`（绑定的模型名称，未绑定为空串）、
  `model_id`、`skill_count`、`mcp_count`、`workspace_path`、`project_id`、
  `enabled`、`created_at`、`updated_at`；模型名称按 `model` 中的 ID 关联 `models` 表解析
- 名称规则：1-100 位，允许中文 / 字母 / 数字 / 空格 / `_` / `.` / `-`，禁止 `..` 与路径分隔符
- 新增：`POST /agents`，入参 `{project_id, name, system_prompt, description,
  model_id, skills, mcp}`；创建 `agent_YYYYMMDDHHMMSS` 目录（同名目录追加序号）后插入记录，
  入库失败回滚目录；同项目重名 409，非法名称 422，项目/工作空间不存在 404，
  绑定的模型不存在 404；绑定项去空去重后落库
- 查看：`GET /agents/{id}` 返回列表字段 + `system_prompt` + `skills` + `mcp`（供弹窗回显）
- 保存：`PUT /agents/{id}`，入参同新增（不含 `project_id`）；
  名称 / 提示词 / 说明 / 模型 / Skill / MCP 整体覆盖，`workspace_path` 保持不变，
  `updated_at` 自动刷新；重名 409，记录/模型不存在 404
- 删除：`DELETE /agents/{id}` 同时删除数据库记录与工作空间目录，记录不存在 404
- 复制：`POST /agents/{id}/copy`，入参 `{project_id, name}`；将源智能体的说明、提示词、
  模型、启用状态复制到目标项目，新建 `.aiqe/agents/agent_时间戳/` 空目录（同名目录追加序号）；
  目标项目缺失的 Skill / MCP 绑定自动忽略，响应额外返回 `skipped_skills` / `skipped_mcp`；
  目标项目重名 409，记录 / 项目 / 工作空间不存在 404，非法名称 422
- 智能体严格按项目隔离，所有接口均需登录

智能体会话（`modules/agent_session`，表 `agent_sessions`）：对话页创建会话时即固定
`agent_id` 与工作空间目录 `cwd`，后续同一 `acp_session_id` 的对话复用该记录。
表字段：`id / agent_id(可空) / project_id(可空) / session_type / title / acp_session_id /
cwd / status / stop_reason / cancelled_at / created_at / updated_at`，
`acp_session_id` 唯一，`status` 取 `running` / `stopped`。

- 创建：`POST /agent-sessions`，入参 `{project_id?, agent_id?, session_type?, title?}`；
  未选智能体时 `cwd` 为项目工作空间根目录；选了智能体时项目取智能体所属项目，
  `cwd` 为该智能体的 `.aiqe/agents/agent_时间戳/` 目录（缺失时自动补建）；
  `acp_session_id` 由后端生成（UUID hex，32 位）；标题默认「新会话」，
  会话类型默认「WEB界面分析」，状态默认 `running`；智能体不存在 404、已停用 400
- 列表：`GET /agent-sessions?project_id=&agent_id=&limit=`，创建时间倒序，
  每项含 `agent_name`、`session_type`、`title`、`first_message`、`acp_session_id`、`cwd`、
  `status`、`stop_reason`、`cancelled_at`、`created_at`；`first_message` 为首条用户提问
  （空白折叠、超 120 字截断加省略号），用于历史列表预览，空会话为空串
- 详情：`GET /agent-sessions/{id}`，不存在 404
- 历史消息：`GET /agent-sessions/{id}/messages?limit=200`（`limit` 1–500，取最后 N 条），
  响应 `{total, items: [{role, content, created_at}]}`；从会话状态文件（`AgentState.context`）
  提取可回显内容，仅保留 `user` / `assistant` 的 `text` 块，跳过 thinking、tool_call、
  tool_result、hint 等块；同一轮被工具调用打断的连续助手文本合并为一个条目；
  状态文件不存在时返回空列表
- 停止：`POST /agent-sessions/{id}/stop`，入参 `{reason?}`；状态置 `stopped`，
  写入 `stop_reason`（缺省「用户手动停止」）与 `cancelled_at`
- 对话联动：`POST /chat` / `/chat/stream` 的 `session_id` 命中会话记录时，
  工作区固定用该会话 `cwd`（优先级高于 `workspace` 与 `project_id`），
  未显式传 `agent_id` 时自动按会话绑定的智能体加载模型 / Skill / MCP / 提示词；
  已停止的会话继续对话返回 409「会话已停止，请新建会话后继续」

登录成功时同时下发 HttpOnly Cookie `aiqe_token`（`path=/api`、`samesite=lax`），
`get_current_user` 优先取 `Authorization: Bearer`，缺失时回退 Cookie；
浏览器内嵌请求（图片 / iframe）无法自定义请求头，依赖该 Cookie 鉴权，
退出登录时清除。前端仍以 Header 为主，测试与脚本无需改动。
