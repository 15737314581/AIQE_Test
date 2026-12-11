export default {
  name: 'report',
  title: 'AI 自动化测试报告',
  order: 1.95,
  routes: [
    {
      path: '/workspace/automation-report',
      name: 'AutomationReport',
      component: () => import('./views/AutomationReportView.vue'),
      meta: {
        title: 'AI 自动化测试报告',
        icon: 'Document',
        breadcrumb: ['AI 自动化测试报告']
      }
    }
  ],
  menus: []
}
