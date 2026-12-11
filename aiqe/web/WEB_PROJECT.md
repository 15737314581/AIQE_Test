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
http.postStream(path, body) // 返回原始 Response，供 SSE 流式读取（已带鉴权与错误处理）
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

知识库模块（`modules/knowledge`，路由 `/knowledge`）：

- 不注册左侧菜单；入口为顶栏右侧带文字的「知识库」按钮
  （`data-testid="topbar-knowledge-entry"`，排在「提示词中心」之后，
  当前路由为 `/knowledge` 时高亮）

- 文档存放在当前项目工作空间的 `AI-知识库/` 目录，切换「当前项目」后自动重新拉取；
  接口封装在 `services/knowledgeService.js`（目录列表、文件夹树、新建文件夹、上传、
  搜索、内容预览、下载、删除）
- 页面为左右布局：左侧文件夹树（`el-tree`，含 AI-知识库 根节点，点击节点切换当前文件夹，
  顶部 + 按钮新建文件夹），右侧为当前文件夹内容表格
- 右侧顶部为可点击面包屑（AI-知识库 / 子目录…）与当前项数；表格列为
  「名称 / 类型 / 大小 / 更新时间 / 操作」，文件夹排在文件前：
  点击文件夹名称或操作列「进入」下钻；文件名称可点击或点「查看」打开预览弹窗
- 页头工具条提供「搜索 / 刷新 / 新建文件夹 / 上传文档」；搜索框
  （`data-testid="kb-search-input"`）输入后 300ms 防抖调 `GET /knowledge/search`，
  搜索态下右侧改为结果列表（额外展示「所在位置」列，面包屑替换为搜索摘要），
  清空关键字或进入任意文件夹即退出搜索态
- 上传使用隐藏的 file input（`data-testid="kb-file-input"`，支持多选），
  上传到当前文件夹，完成后刷新树与列表
- 预览弹窗：文本文件直接以等宽字体展示正文（`data-testid="kb-preview-text"`），
  二进制或超过 512KB 时提示下载；弹窗底部「下载打开」通过
  `GET /knowledge/download` 取 blob 触发浏览器保存
- 删除：文件操作列「删除」经 `ElMessageBox` 二次确认后调 `DELETE /knowledge`，
  成功后刷新文件夹树、当前列表与搜索结果（搜索态下）
- 新建文件夹使用 `ElMessageBox.prompt`，校验非空、≤100 位、不含路径分隔符；
  创建在当前文件夹下，成功后同时刷新文件夹树与右侧列表
- 当前文件夹在磁盘上被删除时，列表接口返回 404，页面提示后自动回到知识库根目录
- 未选择项目时只展示空态提示，不发起请求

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

AI 对话模块（`modules/chat`）：

- 入口在顶栏右侧的 AI 图标按钮（`data-testid="topbar-chat-toggle"`，展开时
  `is-active` 高亮），点击展开/折叠对话坞；左侧菜单不再保留「AI 对话」项，
  路由 `/workspace/chat` 仍保留为整页视图
- 右侧对话坞：「AI 对话」坞默认展开（`stores/chatDock.js`，展开状态落盘），
  由 `layouts/BasicLayout.vue` 全局挂载；展开时主布局为三列
  （`--w-side | 内容 | --w-chat`），折叠后右下角出现圆形 `AI` 按钮可重新打开；
  宽度 ≤1080px 时坞改为右侧浮层，≤900px 时只保留单列内容
- 页面与坞共用 `components/ChatPanel.vue`（消息区 + 输入区 + 流式逻辑），
  `views/ChatView.vue`（路由 `/workspace/chat`）只负责页头与容器；坞头部提供
  「新会话」与折叠按钮
- 会话：会话由后端 `agent_sessions` 表承载。页面进入时按项目恢复最近使用的会话
  （localStorage `chat:activeSession:<projectId>` 存会话主键），用户点击「新建会话」
  或首次发消息时调 `POST /agent-sessions` 创建记录，后端返回 `acp_session_id` 与 `cwd`；
  未选项目时退回本地随机会话标识，保持原有纯对话行为
- 面板布局（对齐参考系统）：自上而下依次为智能体下拉（整行）、模型/Skill/MCP 概要行
  （「模型：xxx」+ Skill、MCP 计数徽标）、可折叠「路径信息」（工作目录 = 当前项目
  `workspacePath`，对话归档 = 当前会话 `cwd`）、消息区（空态含插画、示例与已绑定工作空间）、
  底部输入区（独立描边输入框 + 工具行「知识库 / 提示词 / 模型下拉」+ 右侧「发送」或
  「停止 + 追加」按钮组）；输入框使用 `--bg-deep` 底色与 `--line-strong` 边框，聚焦时主色
  描边高亮，与面板背景明确区分；
  占位文案为「输入你的问题…  输入 "/" 可加载技能」，回复期间改为
  「AI 正在回复，可继续输入，回车追加到当前会话」；对话坞等窄容器（`.chat-panel` 开启
  `container-type: inline-size`，`@container (max-width: 420px)`）下自动改为
  两枚等宽工具按钮、整行模型下拉、整行发送（停止与追加等宽）的纵向布局，避免控件错位与裁切；
  对话坞头部保留「历史记录（图标） / 新会话 / 折叠」三个操作
- 「/」技能快捷选择：输入内容匹配 `^/关键字$`（不含空格）且当前智能体已绑定技能时，
  在输入框上方浮出技能列表（标题「当前智能体技能」+ 数量，按关键字不区分大小写过滤）；
  支持 ↑↓ 切换、Enter 确认、Esc 关闭、点击选中；选中后填入 `/技能名 `（带空格）并聚焦
  输入框，继续补充需求后发送；弹层打开期间 Enter 只确认技能不发送消息，选中后因含空格
  不会再次唤起；未选择智能体或智能体未绑定技能时不弹出
- 历史记录：页头或对话坞头部「历史记录」打开抽屉，列出当前项目会话（标题、首条提问预览、
  会话类型、所属智能体、创建时间、状态、cwd），可「恢复会话」继续对话或「停止」会话；
  已停止的会话继续发送会被后端拒绝（409）
  - 首条提问预览：标题下方展示会话的首个用户问题（后端 `first_message`，空白折叠、超长
    截断），最多两行，便于识别每个会话的内容；空会话显示「暂无提问」
  - 「恢复会话」始终响应：若当前正在回复，先中断本轮回复并清空待发送队列再切换；恢复后关闭
    抽屉并提示结果，路径信息展示「当前会话 #id 标题（运行中/已停止）」，空消息区展示
    「当前会话「标题」」与继续输入提示，避免恢复看起来“没反应”
  - 恢复时回显历史消息：调 `GET /agent-sessions/{id}/messages`（仅用户/助手文本，跳过思考、
    工具调用与系统提示），按顺序渲染为用户 / AIQE 助手气泡，时间只保留时分；加载期间空态显示
    「正在加载历史消息…」。`historyToken` 在恢复、发送、新建、切换项目时递增，用于作废过期的
    异步加载结果，避免历史消息覆盖新对话
- 回复期间输入框与发送按钮不再禁用：
  - 点击「停止」（`data-testid="chat-stop"`，仅回复期间出现）通过 `AbortController` 中断
    `POST /chat/stream`，已生成内容保留并在消息内标注「已停止生成」，会话状态仍为
    running，可直接继续输入追加，不调用后端停止接口；
  - 回复期间提交内容时点击「追加」（`data-testid="chat-send"`，空闲时显示「发送」），
    消息气泡标记「排队中」并入待发送队列，当前回复结束或被停止后按顺序在同一会话自动发送；
  - 会话终止仍由历史记录抽屉的「停止」调用 `POST /agent-sessions/{id}/stop` 完成，已停止
    会话继续发送会被后端拒绝（409）
- 会话上下文：切换项目或切换智能体会解除当前会话（清空消息），下次发送时按新上下文
  新建会话，避免 cwd 与能力串台
- 工作区上下文：面板读取当前选中项目的 `workspacePath`，每次发送随消息带上
  `workspace`；切换项目后再次发送即切换后端记录的工作区（后端按日志输出当前工作区）
- 模型选择：输入区底部模型下拉列出模型中心的全部模型（默认模型带「（默认）」后缀），
  进入时优先恢复上次选择（`chat:modelId`），否则选中默认模型；切换后立即生效，
  每次发送带 `model_id`；未选时后端自动使用默认模型；发送期间下拉禁用
- 智能体选择：面板顶部智能体下拉列出当前项目全部智能体（智能体中心），可清空；
  清空后走默认对话。选中后概要行展示其绑定模型名与 Skill/MCP 计数；模型下拉自动切到
  其绑定模型并置灰；发送时携带 `agent_id`，后端按智能体配置执行。
  切换项目时清空智能体选择并重新拉取列表
- 项目绑定：请求携带当前项目 `project_id`，后端据此挂载工作区工具；
  坞头部显示「工作区：项目名」，未选项目时提示仅纯对话
- 流式：`services/chatService.js` 的
  `streamChat({ message, sessionId, projectId, workspace, modelId, agentId }, onDelta, { signal, onStatus })`
  调 `POST /chat/stream`（SSE，事件 `delta` / `status` / `error` / `done`），按 `\n\n` 切块解析，
  收到增量即追加到当前 Agent 消息，收到 `status` 时更新气泡内的阶段提示；
  无 data 的 `: ping` 注释帧用于保活，解析时自动忽略；异常通过 `error` 事件转成页面提示
- 会话接口封装在 `services/sessionService.js`：
  `listSessions / createSession / getSession / getSessionMessages / stopSession`，字段由后端下划线映射为驼峰；
  列表项含 `firstMessage`（首条用户提问预览）；`getSessionMessages(sessionId, { limit = 200 })`
  返回 `{ total, items: [{ role, content, createdAt }] }`
- 回复期间输入框保持可编辑，发送按钮显示「追加」：消息气泡内展示动效 + 当前阶段提示
  （`msg.status`，来自 `status` 事件，如「正在思考…」「正在执行工具 Bash」），
  等待超过 3 秒追加「已等待 N 秒」，避免长任务（如录制）看起来卡死；
  回复为空或出错时在消息内提示；
  新内容贴近底部（80px 内）才自动滚动，避免打断用户翻阅历史
- 内容渲染在 `utils/markdown.js`：先 HTML 转义，再处理围栏代码块（highlight.js 高亮，
  `highlight.js/lib/common` 按需引入）、行内代码、粗体与换行；流式未闭合的代码块按代码渲染
- 提示词快捷选择：输入区底部「提示词」按钮（`data-testid="chat-prompt-btn"`）打开弹层，
  每次展开实时调 `GET /prompts` 列出提示词中心全部条目（名称 + 两行内容摘要，空态提示去
  提示词中心维护）；选中后把内容填入输入框（已有草稿时以空行追加），关闭弹层并聚焦输入框，
  用户可继续补充后一起发送；发送期间按钮禁用
- 知识库选择：输入区底部「知识库」按钮（`data-testid="chat-knowledge-btn"`）打开弹层，
  每次展开调 `GET /knowledge/tree` 展示当前项目 `AI-知识库` 的纯文件夹树（`el-tree`，
  `show-checkbox` + `check-strictly` 支持多选文件夹，节点 key 用路径、根节点用 `__root__`）；
  勾选后页面以只读标签展示「已选清单」（工作空间相对路径，如 `AI-知识库/需求文档`），
  弹层内可「清空」；切换项目时清空选择
- 发送注入：有选中知识库时，把「任务执行需要参考以下知识库内容：… 请优先读取并依据上述
  知识库中的相关内容完成任务；引用结论时注明来源文件。」前置拼接到用户输入后一并发送
  （对话气泡展示实际发送内容）；未选择时保持原有行为，不发任何额外指令；
  不做向量化/索引/分块，由 Agent 自行读取所选文件夹内文件

模型中心模块（`modules/model`）：

- 路由固定 `/model`（顶层业务页，挂在 `BasicLayout` 下，受登录守卫保护），
  不注册左侧菜单；入口为顶栏右侧带文字的「模型中心」按钮
  （`data-testid="topbar-model-entry"`，当前路由为 `/model` 时高亮）
- 页面为表格：名称、接口类型、模型代码、URL、Key（脱敏）、是否默认、更新时间、操作；
  工具条提供「刷新」「新增模型」
- 操作列：编辑（Key 展示脱敏值，输入框留空表示不修改）、删除（`ElMessageBox` 二次确认）、
  设为默认（已是默认时禁用）
- 新增/编辑共用弹窗，单列左标签布局（`label-width="96px"`），字段顺序：名称、接口类型、
  模型代码、URL、Key；仅名称/接口类型/模型代码为必填（带红星），URL 与 Key 选填，
  Key 下方提示「密钥仅保存在后端，页面上只做脱敏展示」
- 接口类型下拉（与参考系统一致）：OpenAI / Anthropic / DeepSeek / DashScope（阿里灵积）/
  Moonshot（Kimi）/ Volcengine（火山方舟）/ Gemini（Google）/ xAI（Grok）/ MiniMax /
  Ollama（本地）
- 名称与模型代码带 100 字计数，前端规则与后端校验保持一致
- 接口封装在 `services/modelService.js`：`listModels / createModel / updateModel /
  deleteModel / setDefaultModel`，负责 `snake_case → camelCase` 映射，
  页面不接触明文 Key（后端只返回 `key_masked`）

提示词中心模块（`modules/prompt`）：

- 路由固定 `/prompt-center`（顶层业务页，挂在 `BasicLayout` 下，受登录守卫保护），
  不注册左侧菜单；入口为顶栏右侧带文字的「提示词中心」按钮
  （`data-testid="topbar-prompt-entry"`，当前路由为 `/prompt-center` 时高亮）
- 页面为表格：名称、内容摘要（单行截断，悬浮 tooltip 展示全文）、更新时间、操作；
  工具条提供「刷新」「新增提示词」，页头徽标展示提示词总数
- 操作列：编辑、删除（`ElMessageBox` 二次确认，确认文案带提示词名称）
- 新增/编辑共用弹窗，单列左标签布局（`label-width="96px"`），字段：提示词名称
  （必填，≤100 字）、提示词内容（多行 textarea，必填，≤20000 字）
- 接口封装在 `services/promptService.js`：`listPrompts / createPrompt / updatePrompt /
  deletePrompt`，负责 `snake_case → camelCase` 映射


Skill 中心模块（`modules/skill`）：

- 路由固定 `/skill`，不注册左侧菜单；入口为顶栏「Skill 中心」按钮
  （`data-testid="topbar-skill-entry"`，当前路由为 `/skill` 时高亮）
- 数据来自当前项目工作空间 `.aiqe/skills/`，页面监听 `projectStore.state.current.id`，
  切换项目后自动重新拉取，未选择项目时禁用新增/上传
- 页面顶部展示「Skill 总数」与存放位置；列表为卡片（名称、说明、更新时间、
  查看 / 编辑 / 删除操作），删除使用 `ElMessageBox` 二次确认
- 「查看」「编辑」均进入详情页 `/skill/:name`（编辑带 `?edit=1` 自动聚焦编辑器，
  并在内容回填后把滚动条与光标复位到开头，避免聚焦自动跳到文末）
- 详情页按参考系统采用分区面板：
  - 「基本信息」可折叠，头部展示目录名与「保存 / 返回列表」，展开后为名称（只读）、
    目录（只读）、说明（可编辑）与更新时间 / 未保存徽标
  - 「SKILL.md 正文」带「编辑 / 预览」分段切换：编辑为左右分栏（左源码 textarea、
    右 Markdown 渲染预览），预览为整栏渲染；底部显示字符数；
    编辑区固定高度 `62vh`，左右两栏各自内部滚动（`overflow:auto`，禁止用
    `max-height` 约束网格容器，否则内容会被裁剪且无法滚动）；窄屏回落为上下排列
  - 「SKILL.md 全文（含 frontmatter）」可折叠，展示最终写入文件的完整内容
- Markdown 预览由 `modules/skill/utils/markdown.js` 轻量解析（标题、列表、表格、
  代码块、引用、行内格式），不引入新依赖
- 顶部展示当前项目 Skill 总数；保存成功刷新更新时间并回到「已保存」
- 工具条：刷新、新增 Skill、上传技能包；上传通过隐藏 `input[type=file]` 选择 `.zip`，
  走 `http.postForm` 提交 multipart
- 新增弹窗字段：名称（必填，作为目录名）、描述、内容（Markdown 正文）
- 接口封装在 `services/skillService.js`，提供
  `listSkills / createSkill / getSkill / updateSkill / deleteSkill / uploadSkillPack`，
  负责 `snake_case → camelCase` 映射

智能体中心模块（`modules/agent`）：

- 路由固定 `/agent`，不注册左侧菜单；入口为顶栏「智能体中心」按钮
  （`data-testid="topbar-agent-entry"`，当前路由为 `/agent` 时高亮）
- 配置存于后端 `agent_configs` 表，每个智能体在项目工作空间 `.aiqe/agents/agent_时间戳`
  下拥有独立目录；切换项目自动重新拉取，未选择项目时禁用刷新 / 新增
- 页面以卡片网格展示：智能体名称、工作空间相对路径、启用状态、说明、绑定模型
  （未绑定展示「未绑定」）、Skill 数据、MCP 数据、更新时间与「编辑 / 复制 / 删除」；
  顶部工具栏提供「刷新 / 新增智能体」并展示总数
- 新增与编辑共用弹窗：智能体名称（必填，1-100 位 + 字数统计，同一项目不可重名）、
  系统提示词（多行选填）、说明（0-500 位）；编辑时回填详情与绑定关系
- 弹窗按参考系统分区：「基本信息」（名称 / 系统提示词）与「资源绑定」（模型 / Skill / MCP），
  说明放在最后
- 绑定模型：下拉列出模型中心全部模型（`listModels`），提交 `model_id`，
  清空表示不绑定
- 绑定数据：`绑定 SKILL / 绑定 MCP` 两个 Tab，均为可搜索多选下拉；
  选项只显示名称，鼠标悬停时在右侧浮层展示说明（移开即消失）；
  已选内容同时以可删除标签展示在下方，
  并提示「来自当前项目 .aiqe/skills|mcp 下的数据（共 n 个），已选 m 个」；
  SKILL 值为 `dirName`，MCP 值为 `name`
- 保存时基础字段与模型 / Skill / MCP 绑定整体提交；卡片按后端返回的模型名称、
  `skill_count`、`mcp_count` 展示
- 删除使用 `ElMessageBox` 二次确认，提示将同时移除数据库记录与工作空间目录
- 复制弹窗：选择目标项目（仅当前项目以外的启用项目）与复制后名称（默认「原名-副本」，
  可直接修改）；复制保留系统提示词、说明、绑定模型与启用状态，目标项目不存在的
  Skill / MCP 绑定由后端自动忽略，成功后提示被忽略项；新智能体使用全新的空工作空间目录
- 接口封装在 `services/agentService.js`，提供
  `listAgents / getAgent / createAgent / updateAgent / copyAgent / deleteAgent`，
  负责 `snake_case → camelCase` 映射

MCP 中心模块（`modules/mcp`）：

- 路由固定 `/mcp`，不注册左侧菜单；入口为顶栏「MCP 中心」按钮
  （`data-testid="topbar-mcp-entry"`，当前路由为 `/mcp` 时高亮）
- 数据来自当前项目工作空间 `.aiqe/mcp/*.json`，切换项目自动重新拉取；
  未选择项目时禁用刷新/新增
- 顶部统计「MCP 总数」与存放位置；表格列为 MCP 名称、类型（命令 / HTTP / 未知）、
  说明、更新时间、查看 / 编辑 / 删除，删除使用 `ElMessageBox` 二次确认
- 查看与编辑均进入详情页 `/mcp/:name`（编辑附带 `edit=1` 聚焦名称输入框）
- 详情页顶部同样展示「当前项目 MCP 总数」统计卡片；「配置信息」卡片回显并允许修改
  名称（改名会同步重命名配置文件）、类型、启动命令（command）与参数（args，每行一个）、
  服务地址（url）、环境变量、说明；右上「保存」按当前表单写回 JSON，写盘后更新时间刷新，
  名称变化时用 `router.replace` 切到新地址；下方「配置文件 JSON」支持「查看 / 编辑」切换，
  编辑模式直接在原文文本框内修改，点「保存 JSON」经 `PUT /mcps/{name}/json` 写盘
  （前端先校验合法 JSON、单服务），保存后重新回填表单并刷新更新时间
- 新建弹窗参照参考系统：自定义头部为标题「新增 MCP」+ 副标题「在 .aiqe/mcp 下新建一个 MCP 配置文件」；
  下方「录入方式」行左侧为标签、中间为「表单 / JSON」分段、右侧为当前方式的说明文案；
  表单统一 `label-position="top"`，底部按钮为「取消 / 创建」
  - 名称：必填，`maxlength=100` 且 `show-word-limit`（0/100），helper 说明作为配置文件名创建于
    `.aiqe/mcp/` 下（自动补 `.json`）；JSON 模式同样显示名称字段
  - 表单模式：类型下拉文案为「命令（command）」「HTTP（http）」；启动命令 / 服务地址（必填）
    随类型切换标签与占位，helper 说明命令按空白拆分（第一个为 command，其余为 args）；
    环境变量为键值对行，初始为空，仅展示虚线「+ 添加一项」按钮，helper 说明写入 `env`
  - JSON 模式：配置 JSON 多行文本框（16 行），helper 提示「必须是合法 JSON，且包含 mcpServers
    （只允许一个服务）」；提交前先校验名称，再按名称重命名 `mcpServers` 的 key 后提交
- 接口封装在 `services/mcpService.js`，负责 `snake_case → camelCase` 映射；
  `getMcp` 返回结构化字段（type / command / args / url / env / description / content），
  `updateMcp` 提交详情页改动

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
