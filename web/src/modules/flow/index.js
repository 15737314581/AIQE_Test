export default {
  name: 'flow',
  title: '自动化流程编排',
  order: 1.8,
  routes: [
    {
      path: '/workspace/automation-flow-linear',
      name: 'AutomationFlowLinear',
      component: () => import('./views/AutomationFlowLinearView.vue'),
      meta: {
        title: '自动化流程编排',
        icon: 'Share',
        breadcrumb: ['自动化流程编排']
      }
    }
  ],
  menus: []
}
