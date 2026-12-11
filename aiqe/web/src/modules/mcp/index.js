/**
 * MCP 中心模块
 *
 * 路由固定为 /mcp；入口在顶栏 header 的「MCP 中心」按钮，不注册左侧菜单。
 */
export default {
  name: 'mcp',
  title: 'MCP 中心',
  order: 1.47,
  routes: [
    {
      path: '/mcp',
      name: 'McpCenter',
      component: () => import('./views/McpCenterView.vue'),
      meta: {
        title: 'MCP 中心',
        icon: 'Connection',
        breadcrumb: ['MCP 中心']
      }
    },
    {
      path: '/mcp/:name',
      name: 'McpDetail',
      component: () => import('./views/McpDetailView.vue'),
      meta: {
        title: 'MCP 详情',
        icon: 'Connection',
        breadcrumb: ['MCP 中心', '详情']
      }
    }
  ]
}
