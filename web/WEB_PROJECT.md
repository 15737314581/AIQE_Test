# WEB_PROJECT.md · 前端开发规范

> 本文件是 `web/` 目录的唯一前端规范来源。任何新增/修改的前端代码都必须遵守本规范。

## 1. 技术栈

- Vue 3.5（`<script setup>`）+ Vite 6 + Vue Router 4 + Element Plus 2.8
- 不使用 TypeScript、不使用 Pinia，全局状态用轻量 `reactive` 单例
- 图标使用 `@element-plus/icons-vue`（已在 `main.js` 全量注册，模板里直接写组件名）
- 工作空间文件预览使用 `vditor`（Markdown 所见即所得）与 `highlight.js`（代码高亮），
  不在组件中直接引入其他编辑器（CodeMirror、Monaco 等）

## 2. 启动与构建

```bash
cd web
npm install
npm run dev      # 开发环境，http://localhost:5175
npm run build    # 生产构建，产物在 dist/
```

- `vite.config.js` 中 `@` = `src`；跨目录引用统一用 `@/...`，同级模块内可用相对路径
- 开发环境 `/api` 由 Vite 代理到 `http://127.0.0.1:8000`，前端代码里不要写死后端域名

## 3. 目录职责

```
web/
├─ src/
│  ├─ core/          # 与业务无关的基础能力：http、storage、dict、模块注册中心
│  ├─ modules/       # 业务模块（auth / system / home / profile / settings / project / testenv / demo）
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
- [ ] 未破坏后端契约；契约变更时同步更新本文件与 `backend/BACKEND_PROJECT.md`
