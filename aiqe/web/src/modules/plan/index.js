export default {
  name: 'plan',
  title: 'AI 自动化测试计划',
  order: 1.9,
  routes: [
    {
      path: '/workspace/automation-plan',
      name: 'AutomationPlan',
      component: () => import('./views/AutomationPlanView.vue'),
      meta: {
        title: 'AI 自动化测试计划',
        icon: 'Calendar',
        breadcrumb: ['AI 自动化测试计划']
      }
    },
    {
      path: '/workspace/automation-plan/:planKey',
      name: 'AutomationPlanEdit',
      component: () => import('./views/AutomationPlanEditView.vue'),
      meta: {
        title: '编辑测试计划',
        icon: 'Calendar',
        breadcrumb: ['AI 自动化测试计划', '编辑测试计划']
      }
    }
  ],
  menus: []
}
