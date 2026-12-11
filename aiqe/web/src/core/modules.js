/**
 * 业务模块自动注册中心
 *
 * 约定：每个业务模块在自己的目录下提供 index.js，默认导出
 * {
 *   name: '模块名',
 *   order: 菜单排序,
 *   publicRoutes: [],   // 不需要登录的路由（如登录、注册）
 *   routes: [],         // 挂在主布局下的业务路由
 *   menus: [],          // 左侧菜单（支持无限层级 children）
 *   quickLinks: []      // 顶栏常用快捷入口
 * }
 *
 * 新增模块只需新建 src/modules/xxx/index.js，无需修改本文件与已有模块。
 */
const moduleFiles = import.meta.glob('../modules/*/index.js', { eager: true })

const modules = Object.values(moduleFiles)
  .map((mod) => mod.default)
  .filter(Boolean)
  .sort((a, b) => (a.order ?? 99) - (b.order ?? 99))

/** 需要挂载到主布局内的业务路由 */
export const layoutRoutes = modules.flatMap((mod) => mod.routes ?? [])

/** 未登录也可访问的路由 */
export const publicRoutes = modules.flatMap((mod) => mod.publicRoutes ?? [])

/** 左侧多级菜单 */
export const menuTree = modules.flatMap((mod) => mod.menus ?? [])

/** 顶栏快捷入口 */
export const quickLinks = modules.flatMap((mod) => mod.quickLinks ?? [])

/** 模块清单（示例页展示用） */
export const moduleList = modules.map((mod) => ({
  name: mod.name,
  title: mod.title ?? mod.name,
  order: mod.order ?? 99,
  routeCount: (mod.routes ?? []).length,
  menuCount: (mod.menus ?? []).length,
  quickLinkCount: (mod.quickLinks ?? []).length
}))
