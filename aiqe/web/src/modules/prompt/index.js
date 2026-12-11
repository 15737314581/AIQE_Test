/**
 * 提示词中心模块
 *
 * 路由固定为 /prompt-center；入口在顶栏 header 的「提示词中心」按钮，不注册左侧菜单。
 */
export default {
  name: 'prompt',
  title: '提示词中心',
  order: 1.47,
  routes: [
    {
      path: '/prompt-center',
      name: 'PromptCenter',
      component: () => import('./views/PromptCenterView.vue'),
      meta: {
        title: '提示词中心',
        icon: 'ChatLineSquare',
        breadcrumb: ['提示词中心']
      }
    }
  ]
}
