# WEB_PROJECT.md · 前端开发规范

> 本文件是 `aiqe/web/` 目录的唯一前端规范来源。任何新增/修改的前端代码都必须遵守本规范。

## 1. 技术栈

- Vue 3.5（`<script setup>`）+ Vite 6 + Vue Router 4 + Element Plus 2.8
- 不使用 TypeScript、不使用 Pinia，全局状态用轻量 `reactive` 单例
- 图标使用 `@element-plus/icons-vue`（已在 `main.js` 全量注册，模板里直接写组件名）
- 工作空间文件预览使用 `vditor`（Markdown 所见即所得）与 `highlight.js`（代码高亮），
  不在组件中直接引入其他编辑器（CodeMirror、Monaco 等）

## 2. 启动与构建

```bash
cd aiqe/web
npm install
npm run dev      # 开发环境，http://localhost:5175
npm run build    # 生产构建，产物在 dist/
```

- `vite.config.js` 中 `@` = `src`；跨目录引用统一用 `@/...`，同级模块内可用相对路径
- 开发环境 `/api` 由 Vite 代理到 `http://127.0.0.1:8000`，前端代码里不要写死后端域名

## 3. 目录职责

```
aiqe/web/
├─ src/
│  ├─ core/          # 与业务无关的基础能力：http、storage、dict、模块注册中心
│  ├─ modules/       # 业务模块（auth / system / dashboard / profile / settings / project / testenv / demo）
│  │  └─ <module>/
│  │     ├─ index.js     # 模块注册：标题、排序、路由、菜单、快捷入口
│  │     ├─ services/    # 接口层：封装后端请求与字段映射
│  │     └─ views/       # 页面组件
│  ├─ stores/        # 全局状态：app、settings、tabs
│  ├─ layouts/       # 主布局与布局内组件（顶栏、侧边栏、页签）
│  ├─ components/    # 跨模块复用的通用组件（PageHeader、BrandMark）
│  ├─ router/        # 路由装配、登录守卫
│  ├─ styles/        # 设计令牌与全局样式
│  └─ views/         # 全局页面（404）
```

约束：

- 业务页面必须放在 `modules/<module>/views/`，不得放进 `views/`
- 只有被两个及以上模块复用的组件才允许放 `components/`
- 不新增 `core/` 之外的全局工具文件

## 4. 模块自动注册

每个模块在 `src/modules/<module>/index.js` 默认导出：

```js
export default {
  name: 'system',
  title: '系统管理',
  order: 2,
  routes: [
    {
      path: '/system/user',
      name: 'SystemUser',
      component: () => import('./views/UserManageView.vue'),
      meta: { title: '用户管理', icon: 'UserFilled', breadcrumb: ['系统管理', '用户管理'] }
    }
  ],
  menus: [
    {
      key: 'system',
      title: '系统管理',
      icon: 'Setting',
      children: [{ key: 'system-user', title: '用户管理', route: '/system/user' }]
    }
  ],
  // publicRoutes：无需登录的路由；quickLinks：顶栏快捷入口，按需添加
}
```

新增模块只需新建目录与 `index.js`，**禁止**修改 `src/core/modules.js` 或手写路由表。

`meta.title` 必填（页签与 `document.title` 依赖它）；面包屑用 `meta.breadcrumb`。

## 5. 接口调用规范（重点）

1. 所有请求必须经过 `src/core/http.js`，**页面组件禁止直接使用 `fetch`/`XMLHttpRequest`**
2. 每个模块的接口统一封装在 `modules/<module>/services/*.js`，组件只调用 service
3. `http` 已处理：`/api/v1` 前缀、`Bearer` token、统一响应解包、错误抛出、401 跳登录
4. service 负责后端字段到前端字段的映射（如 `created_at` → `createdAt`）
5. 组件层必须处理失败：`try/catch` 或 `.catch`，用 `ElMessage.error(err.message)` 展示后端文案

```js
// core/http.js 提供的形态
http.get(path, params)   // params 自动过滤 undefined/'' 并拼查询串
http.post(path, body)
http.put(path, body)
http.delete(path)        // 均返回后端 data 字段
```

```js
// services/userService.js 示例：组件只关心业务字段
export async function queryUsers({ keyword = '', role = '', status = '', page = 1, size = 10 } = {}) {
  const data = await http.get('/users', { keyword, role, status, page, size })
  return { items: data.items.map(toUser), total: data.total, page: data.page, size: data.size }
}
```

后端约定：成功 `{ code: 0, message, data }`；失败为 HTTP 非 2xx + `{ code, message, data: null }`，
分页数据为 `{ items, total, page, size }`（`page` 从 1 开始）。

项目中心对接 `/projects`：列表直接返回数组 `data`，字段为
`{ id, name, description, workspace_path, is_active, is_default, created_at, updated_at }`，
其中 `workspace_path` 为后端返回的绝对目录路径；
service 负责映射为 `workspacePath` / `isDefault` / `isActive` / `createdAt` / `updatedAt`；
提交时再映射回 `workspace_path`。

工作空间扫描对接 `GET /projects/{id}/workspace`，返回
`{ project_id, workspace_path, workspace_root, directories }`，一级目录节点为
`{ name, path, children }`，`children` 为二级目录（结构相同、无更深层级）；service 映射为
`{ projectId, workspacePath, workspaceRoot, directories }`，供工作空间页目录树/下拉选择使用。

工作空间页对接 `GET /projects/{id}/files?path=`：接口返回
`{ project_id, workspace_path, workspace_root, preset_dirs, tree }`，递归节点为
`{ name, type, extension, path, rel_path, parent_path, size, modified_at, children }`，
service 映射为 `{ name, type, extension, path, relPath, parentPath, size, modifiedAt, children, presetDirs }`；
`path` 为空表示工作空间根，绝对路径与 `..` 越界由后端返回 400。
`presetDirs` 为平台预置一级目录名，前端用于高亮并隐藏预置目录的删除入口。
文件预览对接 `GET /projects/{id}/files/content?path=`，返回
`{ ..., size, modified_at, encoding, is_binary, content }`，映射为
`{ ..., size, modifiedAt, encoding, isBinary, content }`；二进制或超限文件不展示内容。
`POST /projects/{id}/workspace/init` 用于补齐预置目录，成功后需重新拉取文件树。

文件常用操作统一封装在 `modules/project/services/fileService.js`，组件不得直接 `fetch`：

| 方法 | 接口 | 说明 |
| --- | --- | --- |
| `mkdir` / `createFile` | `POST /files/mkdir`、`POST /files/create` | 新建文件夹 / 文件（无扩展名补 `.md`） |
| `saveFile` | `PUT /files/content` | 保存文本内容（≤512KB） |
| `renameEntry` / `moveEntry` | `POST /files/rename`、`POST /files/move` | 重命名 / 移动 |
| `deleteEntry` | `DELETE /files?path=` | 删除（预置一级目录 403） |
| `uploadFiles` | `POST /files/upload` | `FormData` 多文件，`http.postForm` 自动处理 boundary |
| `downloadEntry` | `GET /files/download?path=` | 单文件直下 / 目录 zip，走 `http.download` 取 `{ blob, filename }` |
| `rawFileUrl` | `GET /files/raw/{path}` | `<img>` / `<iframe>` 内嵌地址（路径形式，保证相对资源可解析），鉴权依赖登录 Cookie |

预览规则：`.md` 用 vditor 所见即所得编辑；代码文件 highlight.js 高亮 + 源码编辑；
图片走 raw 直出；HTML 用同源 iframe 预览（相对路径资源依赖登录 Cookie）；
其他文本只读。Markdown frontmatter 的 `convert: apidoc|apitest|uitest|mindmap`
切换到专属视图，保存时先经 `preview/convert/parser.js` 转回 Markdown 再写盘。

`FileViewer` 布局：顶部为文件名（含扩展名、convert、未保存标签）与操作区
（保存当前文件、下载、重命名、移动到...、删除、强制 MD / 强制源码 / 自动），
下方为元信息条（路径、大小、修改时间、编码、类型），再下方为渲染区。
「强制 MD 打开」使用 `MarkdownSplitView`：左源码右实时预览，支持分屏 / 源码 / 预览切换，
预览经 `Vditor.md2html` 渲染且隐藏 frontmatter；「强制源码」使用 `TextPreview` 只读展示原始文本。
`CodeEditor` 默认单栏高亮只读，编辑态左编辑右实时高亮，并显示语言、扩展名与保存状态。
文件树节点显示扩展名标签，预置一级目录名称高亮；支持从系统拖拽文件到树节点上传。
所有写操作成功后必须刷新文件树并恢复选中节点。

`convert: apitest|uitest` 用例视图（`ApiTestView` / `UiTestView`）支持
「同步到自动化用例」：详情右上角主按钮与左侧列表行的同步图标均可触发，
请求体由 `parser.js` 的 `buildCaseSyncPayload` 从「用例信息 / 测试步骤 / 预期结果」
小节提取，经 `services/projectService.js` 的 `syncManualCase` 调用
`POST /projects/{id}/test-cases/sync`。成功后按后端 `updated` 提示
「已更新同步：{target_dir}/」或「已同步到 {target_dir}/」；同步不修改手工用例文件。

`apitest` 用例额外从「请求信息 / 请求头 / URL参数 / 请求体参数」小节解析出
`request{url,method,headers,urlParams,bodyParams}`，参数行为 `{name,value,desc}`；
`request.url` 中的 `{{ URL }}` 统一转换为 `{{api_project_url}}`。
自动化用例文件结构：`api` 类型为 `case_content{request,expected}`，
`uitest` 类型仍为 `case_content{steps,expected}`。

AI-环境配置模块（`modules/testenv`，路由 `/testenv/config`）：

- 环境按项目隔离，切换「当前项目」后自动重新拉取；接口封装在 `services/envService.js`
- 页面以卡片展示环境名称、用途说明、Key，默认环境带「默认」标识；
  卡片操作为「设为默认 / 禁用（启用）/ 环境变量配置」，默认环境不可禁用
- 环境变量弹窗表格列为「变量 Key / 说明 / 变量值 / 操作」，提供「新增变量 / 批量新增 / 刷新」
- 新增、删除变量会自动同步到项目其他环境，前端提示文案需说明该行为；
  批量新增按「变量Key,说明,变量值」每行一条解析
- 接口调试弹窗（`HttpTestDialog`）加载项目环境并默认选中默认环境，
  发送前通过 `loadEnvContext` 取 `{ 变量Key: 值 }`，用 `renderWithContext` 替换
  URL / Base URL / Headers / Params / Body / Token 中的 `{{变量Key}}` 占位符

AI-动态函数模块（`modules/dynfunc`，路由 `/dynfunc/manage`，菜单名「AI-动态函数」）：

- 函数按类型分类，存储在后端工作空间，页面切换「当前项目」后自动重新拉取；
  接口封装在 `services/dynfuncService.js`（类型 CRUD、函数 CRUD、启停、测试执行）
- 页面为左右布局：左侧类型栏（全部函数 / 类型列表 / 类型下函数数，支持新增、改名、删除），
  右侧为函数表格（列：函数代码、函数名称、类型、更新时间、操作），
  顶部提供「刷新 / AI生成 / 新增函数」
- 函数编辑弹窗（`FunctionEditorDialog`）新增与编辑共用，Tab 为
  「输入参数 / 代码体 / 输出表 / 测试」：
  - 输入参数：参数代码、名称、类型、必填、默认值、说明、测试值
  - 代码体：`FunctionCodeEditor` 左编辑右实时高亮（`highlight.js/lib/common`），
    高亮语言按函数语言选择，滚动同步，Tab 键插入两个空格
  - 输出表：输出标识、名称、类型（常见类型 + any）、说明
  - 测试：选择环境后填测试值执行，展示结果 JSON 与耗时
- 保存时一次性提交函数代码、类型、名称、说明、启用状态、参数、输出与代码体；
  前端先校验参数代码格式与重复、输出标识重复、代码体非空，语法与安全校验由后端完成
- 「AI生成」按需求描述、函数名称、函数代码、函数类型生成带 TODO 的代码草稿并直接打开编辑弹窗

AI-自动化流程编排模块（`modules/flow`，路由 `/workspace/automation-flow-linear`）：

- 每个编排对应工作空间 `AI-自动化测试编排/{编排ID}.yaml`，切换「当前项目」后自动重新拉取；
  接口封装在 `services/flowService.js`（列表、详情、新增、编辑、复制、删除）
- 页面为列表表格，列为「编排名称 / 说明 / 节点数 / 更新时间 / 操作」，顶部提供「刷新 / 新增编排」；
  新增弹窗只填写编排名称（必填）与说明（选填），提交后直接进入同一路由下的编辑视图
- 操作列为「查看 / 编辑 / 复制 / 删除」：查看弹窗以表格式摘要展示编排名称、优先级、说明、标签、节点数、更新时间与 ID，
  底部提示节点编辑开发中，不在弹窗内嵌 YAML；复制会生成新 ID 且名称追加「-副本」；删除需二次确认并移除对应 YAML 文件
- 编辑视图不新增路由，由列表页切换，整体参照参考系统：
  顶部为「基础信息」卡片，包含「编排名称（必填，1-200 位，带字数统计）/ 用例等级（高 / 中 / 低，
  对应 high / medium / low）/ ID（只读，可复制）/ 说明（0-5000 位，带字数统计）」；
  右上角「保存」按页面当前顺序整体写回 YAML（含名称、说明、用例等级与完整节点列表），
  「返回列表」刷新后可见最新名称
- 基础信息下方为「节点 (n)」区，右上角「添加节点」，节点区左右分栏：
  左侧为按顺序排列的节点卡片，右侧为选中节点的内联配置面板，窄屏自动上下堆叠
- 节点卡片显示序号、类型标签、名称与次要信息（函数代码 / 用例类型与路径）；
  按类型区分样式：动态函数使用青色主强调，测试用例使用青柠色（`--lime*`），标签为「函数 / 用例」；
  卡片右上角为图标操作「上移 / 下移 / 删除（二次确认）」，非当前节点悬停时显示，
  排序与删除仅调整本地数组，保存时按当前顺序整体写回
- 右侧面板即节点编辑器（参考系统内联式，不再使用弹窗）：头部为类型标签、节点名称、
  `ID: source_id` 与复制按钮；下方为提示条「配置修改后即时生效，点击保存才写入 YAML」；
  Tab 为「配置 + 源码」：
  - 配置：输入参数 / 输出参数分区，可增删行、编辑名称与值；
    测试用例额外提供「识别变量」，从用例 YAML 步骤中提取 `{{变量}}` 并补齐输入参数；
    空分区展示「（暂无输入参数 / 输出参数）」虚线占位
  - Yaml 面板：仅测试用例显示，按 `case_type + source_id` 读取对应用例 YAML 原文，
    使用 `highlight.js` 做 YAML 语法高亮
  - py 脚本：仅动态函数显示，读取函数 `body`，使用 `highlight.js` 做 Python 语法高亮，
    两个源码面板配色均复用工作空间代码预览的 `fn-code-render` 主题
  - 两个源码面板均带行号，行号列横向滚动时固定；文件缺失/目录不存在等异常在面板内展示中文提示，
    不抛出堆栈
- 节点编辑弹窗 `EditNodeDialog.vue` 已移除
- 「添加节点」弹窗参照参考系统：顶部为「动态函数 / 测试用例」分段切换，右侧显示「数据源」路径；
  左侧为类型树（文件夹图标 + 数量徽标），右侧为搜索框、已选计数与数据表格，底部为分页，
  确定按钮显示已选数量 `确定 (n)`，未选择时禁用
  - 动态函数：表格列为「函数代码 / 函数名称 / 入参/出参 / 状态」，支持按代码、名称、描述搜索，
    支持跨类型跨页复选，确定后按勾选顺序追加节点，`input_datas` 为空，`output_datas` 取函数输出定义
  - 测试用例：数据来自 `services/testcaseService.js`（`AI-自动化测试用例/{类型}/_index.yaml`），
    表格列为「用例标题 / 优先级 / ID」，支持按标题、优先级、ID 搜索，支持多选（`全部` 类型会合并所有类型），
    确定后按勾选顺序追加节点，`input_datas` 由用例步骤中的 `{{变量}}` 预填为
    `{ name: 变量, value: '{{变量}}' }`
- 用例节点写入 `case_flows` 的结构为
  `{ title, type: test-case, source_id, case_type, case_path, input_datas, output_datas }`

AI 自动化测试计划模块（`modules/plan`）：

- 列表路由 `/workspace/automation-plan`，编辑路由 `/workspace/automation-plan/:planKey`（`planKey` 为目录名）；
  每个计划对应工作空间 `AI-自动化测试计划/plan-{时间戳}-{名称}/meta.yaml`，切换「当前项目」后自动重新拉取；
  接口封装在 `services/planService.js`（列表、详情、新增、编辑、复制、删除）
- 列表页以卡片网格展示，卡片包含计划名称、目录名、说明、编排数量、执行环境、执行策略、
  更新时间，操作按钮为「编辑计划 / 选择编排文件 / 复制 / 删除」；顶部提供「刷新 / 新增计划」
- 「选择编排文件」进入编辑页并自动打开选择弹窗；新增弹窗只填写计划名称（必填，1-200 位）与说明
- 编辑页不设独立页头，顶部为「基本信息」面板：头部整块可点击折叠/展开，右侧放「返回列表 / 保存」；
  面板内为计划名称（右侧展示计划 ID，即计划目录名）与说明
- 「执行设置」独立面板：计划优先级（高/中/低，默认中）、执行环境下拉（默认 default）、
  执行策略串行/并行单选（默认 serial）；下方为「执行范围 / 通知配置」两个 Tab
- 执行范围：弹窗读取 `AI-自动化测试编排/` 的编排，左侧按首个标签分组，右侧支持搜索、分页与复选；
  确认后按选择顺序回显为「序号 / 编排名称 / 节点数 / 移除」小表，保存后 `flows` 写入编排摘要对象
  （`sourceFlowId / sourceFlowFile / name / priority / tags`），执行环境未配置时写入 `null`
- 通知配置：渠道复选（邮件 `email` / 企业微信 `wecom` / 飞书 `feishu`）与接收人字符串（逗号分隔），
  渠道接入后续实现；保存时与名称、说明、编排列表、执行环境、执行策略一并写回 `meta.yaml`
- 复制生成新 ID 且名称追加「-副本」并带过其余字段；删除需二次确认，确认后移除计划目录与 `meta.yaml`
- 卡片字段命名映射：`dir_name → dirName`、`flow_count → flowCount`、
  `environment_key → environmentKey`、`execution_strategy → executionStrategy`、`updated_at → updatedAt`、
  `run_status → runStatus`、`last_run_id → lastRunId`
- 卡片操作按钮为「编辑计划 / 立即执行 / 执行记录 / 选择编排文件 / 复制 / 删除」；
  有执行记录时卡片头部展示「执行中 / 执行成功 / 执行失败」标签，运行中禁用「立即执行」，
  并每 3 秒刷新一次列表直到执行结束
- 「立即执行」弹窗（`RunPlanDialog.vue`）：先展示「将按当前配置执行 N 个编排文件，环境是 X，策略是 Y」，
  `--project-dir`（当前项目工作空间）与 `--plan-id` 只读，`--skills-dir` 默认 `.aiqe/skills`、
  `--system-prompt` 默认 api → huace-api-cli / web → huace-web-cli 文案，两者可修改；
  下方预览完整命令。确认后调用执行接口，弹窗切换为运行态，每 1.2 秒按 `offset` 增量拉取日志并自动滚动，
  显示 run-id 与 exit-code；运行中关闭弹窗不中断执行，结束后在 console 打印「将通知 …」占位
- 编辑页「基本信息」头部同样提供「立即执行」按钮，计划没有编排或正在执行时禁用
- 「执行记录」弹窗（`RunRecordsDialog.vue`）只读取当前计划 `AI-自动化测试记录/{计划ID}/` 的数据：
  左侧为执行批次列表（开始时间 / 状态 / run-id），右侧展示状态、策略、环境、退出码、起止时间，
  每个编排的名称 / 状态 / 开始时间 / 耗时，以及 `run.log` 尾部日志；存在运行中批次时每 3 秒刷新
- 执行相关接口同样封装在 `planService.js`：
  `runPlan`（启动执行）、`queryRun`（`offset` 为已消费日志行数，返回增量 `logs` 与 `nextOffset`）、
  `queryPlanRuns`（当前计划的执行记录列表）

AI 自动化测试报告模块（`modules/report`）：

- 路由 `/workspace/automation-report`，菜单标题「AI-自动化测试报告」；数据来自当前项目工作空间的
  `AI-自动化测试报告/<测试计划ID>/<时间戳>/allure-results/`，切换「当前项目」后自动重新拉取
- 接口封装在 `services/reportService.js`：`queryReportPlans`（计划汇总）、
  `queryPlanReport`（单计划汇总 + 执行明细）、`queryReportDetail`（单次执行详情）、
  `downloadReport`（zip）、`deleteReport`；字段映射 `plan_id → planId`（同时解析出 `title`）、`run_count → runCount`、
  `total_cases → totalCases`、`pass_rate → passRate`、`fail_rate → failRate`、
  `report_id → reportId`、`executed_at → executedAt`、`duration_ms → durationMs`
- 页面为左右布局：左侧为测试计划列表，主标题由目录名去掉
  `plan[-web]-YYYYMMDD-HHMMSS-` 前缀后的可读名称，第二行为原始计划 ID（等宽省略），
  右上角为执行次数徽标，选中态高亮；
  右侧顶部三张卡片为「执行次数 / 通过率 / 失败率」，下方表格列为
  「执行时间 / 报告 ID / 用例总数 / 耗时 / 成功 X 个 · 失败 X 个 / 操作」
- 「查看」不再新开页面，改为系统内 `ReportDetailDialog` 弹窗：顶部 4 张统计卡片 +
  通过/失败占比条，用例可展开查看步骤树；每个步骤显示通过/失败/跳过状态与耗时；
  步骤附件默认折叠，展开后文本按 Markdown 渲染（标题/列表/代码块/行内样式），
  JSON 用代码块、图片内联展示；底部为可折叠的「环境信息」；用例名称、数量等均来自
  `/detail` 接口
- 「下载」取 zip Blob 触发浏览器保存；「删除」需 `ElMessageBox.confirm` 二次确认，
  删除的是磁盘上的时间戳目录

仪表盘模块（`modules/dashboard`）：

- 路由 `/workspace/dashboard`，菜单标题「仪表盘」并置于左侧菜单最上方；按当前项目聚合工作空间数据，
  切换「当前项目」后自动重新拉取
- 接口封装在 `services/dashboardService.js` 的 `queryDashboard`，字段映射
  `flow_count → flowCount`、`plan_count → planCount`、`run_count → runCount`、
  `case_count → caseCount`、`pass_rate → passRate`、`executed_at → executedAt`、
  `file_count → fileCount`
- 页面自上而下四块：
  - 块 A：欢迎条（「欢迎回来，昵称」+ 平台说明），沿用全局 `.welcome` 样式
  - 块 B：常用功能入口（工作空间、AI-自动化流程编排、AI-自动化测试计划、AI-自动化测试报告）
  - 块 C：手工测试统计，顶部「用例总数 / P0 高优先级 / 覆盖模块数 / 用例文件数」四张卡片，
    下方按模块柱状图与按优先级饼图；标题右侧提供刷新按钮
  - 块 D：自动化测试统计，顶部「编排文件 / 测试计划 / 累计执行次数 / 累计用例数 / 整体通过率」
    五张卡片，下方最近 10 次执行通过率折线图；标题右侧提供刷新按钮
- 两个刷新按钮均调用 `loadStats` 重新拉取当前项目全量统计，刷新期间按钮禁用
- 图表统一由 `components/DashboardChart.vue` 渲染，通过 `services/echartsLoader.js`
  按需从 CDN（jsDelivr，失败回退 unpkg）加载 ECharts，不新增 npm 依赖；
  加载失败时图表区域展示中文提示，页面其余内容不受影响
- 图表配色读取 `tokens.css` 的 CSS 变量，随深浅主题切换重新计算；
  图表容器使用 `ResizeObserver` 自适应宽度，`keep-alive` 激活时重新 `resize`

## 6. 登录态

- `modules/auth/store.js` 暴露 `{ state, isLoggedIn, login, updateProfile, logout }`
- `login` / `logout` / `updateProfile` 均为 **async**，调用处必须 `await` 并处理异常
- `token`、`user` 通过 `core/storage.js` 持久化到 localStorage（命名空间 `aiqe:`）
- 个人资料修改调用 `PUT /users/{id}`，需带上原 `role`/`status`，不修改密码

## 7. 路由与守卫

- 公开路由（登录、注册）通过模块的 `publicRoutes` 注册
- 守卫只判断本地 token 是否存在；真实有效性由后端接口校验，401 时由 `http.js` 统一清理并跳转
- 退出登录必须 `await logout()` 后再跳转登录页，避免守卫把用户弹回首页

## 8. 状态管理

- 全局状态使用 `stores/` 下的工厂函数 + `reactive` 单例，返回 `{ state, ...actions }`
- 页面私有状态用 `ref`/`reactive`，不要放进 store
- 设置类数据统一走 `stores/settings.js` 的 `save()`，由其负责落盘与主题应用
- 项目模块的「当前项目」由 `modules/project/store.js` 维护并持久化到 localStorage
  （后端无切换接口）；初始化只由主布局 `BasicLayout` 调用 `projectStore.init()`，
  业务页面只消费 `state.current`，不得直接读 localStorage
- 项目中心、工作空间为两个一级菜单；顶栏消息按钮右侧的项目下拉可切换当前项目，
  切换前弹出确认框；点击项目卡片切换后跳转 `/workspace`，工作空间页即文件树页，
  切换项目时需关闭已打开文件并重新拉取文件树

## 9. 样式规范

- 颜色、字号、间距、圆角必须使用 `styles/tokens.css` 中的 CSS 变量，禁止硬编码色值
- 全局样式集中在 `styles/`；页面新增样式优先复用已有 class，必要时追加到 `pages.css`
- 主题由 `html[data-theme]` / `html[data-mode]` 驱动，深浅色主题都要验证
- 组件内尽量少写 `<style scoped>`，避免与全局设计体系冲突

## 10. 编码约定

- 注释使用中文，解释「为什么」而非复述代码
- `<script setup>` 顺序：imports → 常量/状态 → computed → 方法 → 生命周期
- 组件文件用 PascalCase，`defineOptions({ name })` 与路由 `name` 保持一致
- 模板中不写复杂表达式，抽成 `computed`
- 不新增第三方依赖（axios、dayjs 等）；确需引入时先更新本规范并说明理由
- 异步流程统一 `async/await`，错误必须被捕获，不允许「静默失败」

## 11. 完成前自检

- [ ] `npm run build` 通过
- [ ] 关键流程在浏览器实测：登录、列表查询、新增、编辑、删除、退出
- [ ] 浏览器 console 无 error
- [ ] 未破坏后端契约；契约变更时同步更新本文件与 `aiqe/backend/BACKEND_PROJECT.md`
