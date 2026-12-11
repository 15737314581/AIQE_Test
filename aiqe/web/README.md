# AIQE 测试管理平台 · 前端工程

基于 Vue3 + Vite + Element Plus 的后台管理前端工程，采用深色 HUD 科技风视觉，按业务模块化组织代码。
初始版本包含登录、仪表盘、用户增删改查、个人中心、系统设置，以及菜单示例、多页面跳转与页签缓存示例，数据保存在浏览器 localStorage，可直接运行体验。

## 技术栈

| 分类 | 技术 | 说明 |
| --- | --- | --- |
| 框架 | Vue 3（Composition API + `<script setup>`） | 单文件组件开发 |
| 构建工具 | Vite 6 | 开发服务器与生产构建 |
| 路由 | Vue Router 4 | History 模式，路由守卫鉴权 |
| UI 组件库 | Element Plus 2.x | 表格、表单、弹窗、分页等，已统一覆盖为深色主题 |
| 图标 | @element-plus/icons-vue | 全局注册，菜单通过字符串名引用 |
| 状态管理 | Vue `reactive` / `computed` 轻量 Store | 未引入 Pinia，减少依赖 |
| 样式 | 原生 CSS + CSS 变量 | 设计令牌集中在 `src/styles/tokens.css` |
| 数据层 | localStorage 封装 | 统一 `aiqe:` 命名空间，可平滑替换为后端接口 |

## 快速开始

环境要求：Node.js >= 18（推荐 20+）。

```bash
cd aiqe/web
npm install
npm run dev      # 启动开发服务器，默认 http://localhost:5175
npm run build    # 生产构建，输出到 dist/
npm run preview  # 本地预览生产构建
```

### 演示账号

| 账号 | 密码 | 角色 |
| --- | --- | --- |
| admin | 123456 | 系统管理员 |
| test | 123456 | 测试工程师 |

登录页支持注册新账号，注册后自动分配「测试工程师」角色。

## 目录结构

```text
aiqe/web/
├── index.html                  # HTML 入口
├── vite.config.js              # Vite 配置（@ 别名、端口 5175）
├── package.json
└── src/
    ├── main.js                 # 应用入口：注册 Element Plus、图标、全局样式
    ├── App.vue
    ├── router/
    │   └── index.js            # 路由装配 + 登录守卫 + 页签同步
    ├── core/
    │   ├── modules.js          # 业务模块自动注册中心（import.meta.glob）
    │   ├── storage.js          # localStorage 数据层封装（aiqe: 命名空间）
    │   └── dict.js             # 角色等公共字典
    ├── stores/
    │   ├── app.js              # 侧栏折叠、移动端抽屉
    │   ├── settings.js         # 平台基础配置：名称/主题/分页/通知
    │   └── tabs.js             # 多页签状态 + keep-alive 缓存名单
    ├── layouts/
    │   ├── BasicLayout.vue     # 主布局：顶栏 + 左菜单 + 页签 + 内容区
    │   └── components/
    │       ├── TopBar.vue      # logo 标题、快捷入口、时钟、用户菜单/退出
    │       ├── SideNav.vue     # 左侧多级菜单
    │       ├── NavNode.vue     # 菜单递归节点（支持无限层级）
    │       └── TabsBar.vue     # 页签栏（关闭、固定仪表盘、刷新/批量关闭）
    ├── components/
    │   ├── BrandMark.vue       # 品牌标识
    │   └── PageHeader.vue      # 统一页头
    ├── views/
    │   └── NotFoundView.vue    # 404
    ├── styles/
    │   ├── tokens.css          # 设计令牌：颜色/字号/尺寸/动效
    │   ├── base.css            # 基础重置、背景网格、扫描线、滚动条
    │   ├── layout.css          # 顶栏、侧栏、页签、内容区、移动端适配
    │   ├── components.css      # 面板、页头、徽标、说明块等通用样式
    │   ├── pages.css           # 登录/注册、仪表盘、示例页样式
    │   ├── element-override.css# Element Plus 深色主题覆盖
    │   ├── light.css           # 浅色（日光）主题
    │   └── theme-purple.css    # 深紫色（蓝白科技）主题
    └── modules/                # 业务模块（每个模块自注册）
        ├── auth/               # 登录、注册、会话
        │   ├── index.js
        │   ├── store.js
        │   ├── services/accountService.js
        │   └── views/{LoginView,RegisterView}.vue
        ├── dashboard/          # 仪表盘（欢迎信息、常用功能、手工/自动化统计）
        ├── profile/            # 个人中心
        ├── settings/           # 系统设置（基础配置 + 关于）
        ├── demo/               # 菜单示例、多页跳转、页签缓存示例
        ├── demo/               # 菜单示例、多页跳转、页签缓存示例
        └── system/             # 系统管理：用户增删改查
```

## 架构说明

### 0. 架构总览

工程按「入口 → 装配 → 模块 → 布局 → 状态/数据」分层，业务代码全部收敛在 `src/modules/`，
框架层只负责装配与公共能力，因此新增模块不需要改动框架代码。

```mermaid
flowchart TB
    subgraph 入口层
        A[index.html] --> B[src/main.js]
    end

    subgraph 装配层
        B --> R[router/index.js]
        B --> S[styles/* 样式体系]
        R --> M[core/modules.js<br/>模块自动注册中心]
    end

    subgraph 业务模块层
        M --> M1[auth 登录认证]
        M --> M2[dashboard 仪表盘]
        M --> M3[demo 示例中心]
        M --> M4[system 系统管理]
    end

    subgraph 布局层
        R --> L[BasicLayout]
        L --> T1[TopBar 顶栏]
        L --> T2[SideNav 多级菜单]
        L --> T3[TabsBar 页签栏]
        L --> T4[router-view + keep-alive]
    end

    subgraph 状态与数据层
        T3 --> ST1[stores/tabs.js]
        T1 --> ST2[stores/app.js]
        M1 --> ST3[modules/auth/store.js]
        M4 --> SV[modules/system/services]
        SV --> DB[core/storage.js<br/>localStorage]
    end
```

各层职责：

| 层次 | 位置 | 职责 |
| --- | --- | --- |
| 入口层 | `index.html`、`src/main.js` | 挂载应用、注册 Element Plus/图标/全局样式 |
| 装配层 | `src/router`、`src/core` | 汇总模块、生成路由、鉴权守卫、页签同步 |
| 业务模块层 | `src/modules/*` | 每个模块自带路由、菜单、页面、服务，高内聚 |
| 布局层 | `src/layouts` | 顶栏、侧栏、页签、内容区，仅消费模块注册信息 |
| 状态与数据层 | `src/stores`、`services`、`core/storage.js` | 页签/界面状态、业务数据读写 |

### 0.1 模块注册流程

```mermaid
sequenceDiagram
    participant Dev as 开发者
    participant Mod as modules/xxx/index.js
    participant Core as core/modules.js
    participant Router as router/index.js
    participant Layout as BasicLayout
    Dev->>Mod: 新建模块，导出 routes / menus / quickLinks
    Core->>Mod: import.meta.glob 自动扫描并排序
    Core-->>Router: layoutRoutes / publicRoutes
    Core-->>Layout: menuTree / quickLinks
    Router-->>Layout: 渲染对应页面
```

### 0.2 路由与页签流程

```mermaid
sequenceDiagram
    participant U as 用户
    participant R as Vue Router
    participant T as stores/tabs
    participant K as keep-alive
    U->>R: 点击菜单 / 页签
    R->>R: beforeEach 校验登录态
    R->>T: afterEach addTab(route)
    T-->>K: 更新 cachedNames
    K-->>U: 复用或创建页面实例
```

### 0.3 数据流

页面只调用所属模块的 `services/`，`services/` 再通过 `core/storage.js` 读写 localStorage：

```text
View  →  modules/xxx/services/*.js  →  core/storage.js  →  localStorage(aiqe:*)
```

接入真实后端时，仅需把 `services/` 内部实现替换为 HTTP 请求，页面与状态层无需改动。

### 1. 布局

- **顶栏**：折叠按钮、品牌标题、面包屑、主题切换、全屏、消息通知、用户菜单（个人中心/退出登录）。
- **左侧菜单**：仪表盘、系统管理（用户管理、系统设置）、个人中心，支持无限层级、折叠态、移动端抽屉。
- **右侧内容区**：页签栏 + `<router-view>`，页签状态由 `stores/tabs.js` 统一管理；页签栏右侧支持刷新、关闭其他/全部页签。
- **多页签缓存**：`<keep-alive :include="cachedNames">` 只缓存当前打开的页签；关闭页签后缓存释放。
  同一路由带不同 query 时按 `fullPath` 生成独立页签。

### 2. 模块化约定（核心）

每个业务模块在自己的目录下提供 `index.js`，默认导出：

```js
export default {
  name: 'system',        // 模块标识
  title: '系统管理',
  order: 9,              // 菜单排序
  publicRoutes: [],      // 无需登录的路由（如登录/注册）
  routes: [              // 挂载到主布局下的业务路由
    {
      path: '/system/user',
      name: 'SystemUser',
      component: () => import('./views/UserManageView.vue'),
      meta: { title: '用户管理', icon: 'UserFilled' }
    }
  ],
  menus: [               // 左侧菜单（支持 children 多级）
    {
      key: 'system',
      title: '系统管理',
      icon: 'Setting',
      children: [
        { key: 'system-user', title: '用户管理', icon: 'UserFilled', route: '/system/user' }
      ]
    }
  ],
  quickLinks: []         // 顶栏快捷入口（可选）
}
```

`src/core/modules.js` 使用 `import.meta.glob('../modules/*/index.js', { eager: true })`
自动收集全部模块，并汇总出路由、菜单与快捷入口。因此：

> **新增功能时只需新建 `src/modules/xxx/` 目录，无需修改路由、布局或任何已有模块。**

注意：
- 路由 `name` 需与页面组件 `defineOptions({ name: 'xxx' })` 保持一致，才能被 keep-alive 正确缓存。
- 路由 `meta.title` 决定页签标题，`meta.icon` 决定页签/菜单图标。
- 常驻页签（如仪表盘）设置 `meta.affix: true`，不可关闭。

### 3. 鉴权流程

1. 登录成功后，`modules/auth/store.js` 将 token 与用户信息写入 localStorage。
2. `router.beforeEach` 校验：未登录访问业务路由 → 重定向 `/login?redirect=原路径`；
   已登录访问登录/注册页 → 重定向 `/workspace/dashboard`。
3. 退出登录时清空会话与页签，并回到登录页。

### 4. 数据层

- `src/core/storage.js` 提供 `read / write / remove`，统一使用 `aiqe:` 前缀。
- 当前用 localStorage 模拟后端：用户数据、账号数据分别由各模块的 `services/` 维护。
- 接入真实后端时，只需替换各模块 `services/` 内的实现，页面与组件无需改动。

已使用的存储键：
| Key | 内容 |
| --- | --- |
| `aiqe:token` / `aiqe:user` | 登录态 |
| `aiqe:accounts` | 登录账号（注册后写入） |
| `aiqe:users` | 用户管理列表（首次进入写入演示数据） |
| `aiqe:settings` | 平台基础配置（名称、主题、每页条数、通知开关） |
| `aiqe:ui:collapsed` | 侧栏折叠状态 |

### 5. 样式体系

- 颜色、字号、尺寸、动效统一在 `tokens.css` 中定义，示例：
  `--bg #04070c`、`--accent #4ce7ff`、`--lime #c8ff4d`、`--text #e9f5ff`、`--h-top 64px`。
- 内置 4 套主题：深色（蓝白科技）、深紫色（蓝白科技）、深色（极光紫）、浅色（日光），
  在「系统设置 → 默认主题」或顶栏主题按钮切换；主题通过 `data-theme` / `data-mode` 作用于 `<html>`。
- 基础字号 15px，菜单 15px、表格 14px，整体偏大以保证可读性。
- Element Plus 通过 `element-override.css` 统一为深色风格：主色、输入框、表格、弹窗、分页、消息提示等。
- 页面统一使用 `.page` + `PageHeader` 结构，面板使用 `.panel`（带四角切角装饰）。

## 已实现页面

| 路径 | 页面 | 说明 |
| --- | --- | --- |
| `/login` | 登录 | 表单校验、演示账号一键填充、登录后回跳 |
| `/register` | 注册 | 注册成功后自动登录 |
| `/workspace/dashboard` | 仪表盘 | 欢迎条、常用功能、手工用例统计、自动化执行统计与趋势 |
| `/system/user` | 用户管理 | 搜索筛选、分页、新建、编辑、重置密码、启用/禁用、删除 |
| `/profile` | 个人中心 | 查看/修改姓名与手机号，展示账号、角色、注册时间 |
| `/settings` | 系统设置 | 平台名称、默认主题、每页条数、系统通知、清空演示数据、关于 |
| `/demo/menu` | 菜单与模块示例 | 从仪表盘常用功能进入，展示菜单树与模块注册表 |
| `/demo/jump` | 多页跳转示例 | 跳转到页面 A/B，自动新增页签 |
| `/demo/jump/alpha` | 页面 A | 展示路由信息，可带参跳转 |
| `/demo/jump/beta` | 页面 B | 展示 query 参数，验证独立页签 |
| `/demo/tabs` | 页签缓存示例 | 计数/输入内容跨页签保留 |
| 其他 | 404 | 未注册路由兜底 |

## 新增一个业务模块

以「报表管理」为例：

1. 新建 `src/modules/report/index.js`，按上述约定导出 `routes`、`menus`；
2. 新建 `src/modules/report/views/ReportView.vue`，并声明组件名：

```vue
<script setup>
defineOptions({ name: 'ReportView' })
</script>
```

3. 刷新页面即可看到菜单与路由，**无需改动 `core/modules.js`、`router/index.js` 或布局代码**。

## 构建与部署

```bash
npm run build
```

构建产物在 `dist/`，可直接部署到任意静态服务器。
路由使用 History 模式，Nginx 需配置回退：

```nginx
location / {
  try_files $uri $uri/ /index.html;
}
```

## 常见问题

- **菜单不显示**：检查模块 `index.js` 是否默认导出对象，且 `menus` 中的 `route` 与路由 `path` 一致。
- **切换页签后状态丢失**：确认页面组件名与路由 `name` 一致（keep-alive 依据组件名缓存）。
- **想清空演示数据**：浏览器控制台执行 `localStorage.clear()`，或使用用户管理页的「重置演示数据」。
- **端口被占用**：修改 `vite.config.js` 中的 `server.port`。
