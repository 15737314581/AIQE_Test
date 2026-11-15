# WEB_PROJECT.md · 前端开发规范

> 本文件是 `web/` 目录的唯一前端规范来源。任何新增/修改的前端代码都必须遵守本规范。

## 1. 技术栈

- Vue 3.5（`<script setup>`）+ Vite 6 + Vue Router 4 + Element Plus 2.8
- 不使用 TypeScript、不使用 Pinia，全局状态用轻量 `reactive` 单例
- 图标使用 `@element-plus/icons-vue`（已在 `main.js` 全量注册，模板里直接写组件名）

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
│  ├─ modules/       # 业务模块（auth / system / home / profile / settings / demo）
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
