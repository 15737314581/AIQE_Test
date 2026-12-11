/**
 * 模型中心模块
 *
 * 路由固定为 /model；入口在顶栏 header 的「模型中心」按钮，不注册左侧菜单。
 */
export default {
  name: 'model',
  title: '模型中心',
  order: 1.45,
  routes: [
    {
      path: '/model',
      name: 'ModelCenter',
      component: () => import('./views/ModelCenterView.vue'),
      meta: {
        title: '模型中心',
        icon: 'Cpu',
        breadcrumb: ['模型中心']
      }
    }
  ]
}
