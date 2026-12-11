/**
 * 智能体中心模块
 *
 * 路由固定为 /agent；入口在顶栏 header 的「智能体中心」按钮，不注册左侧菜单。
 */
export default {
  name: 'agent',
  title: '智能体中心',
  order: 1.46,
  routes: [
    {
      path: '/agent',
      name: 'AgentCenter',
      component: () => import('./views/AgentCenterView.vue'),
      meta: {
        title: '智能体中心',
        icon: 'Avatar',
        breadcrumb: ['智能体中心']
      }
    }
  ]
}
