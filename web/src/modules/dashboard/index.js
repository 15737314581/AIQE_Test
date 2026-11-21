export default {
  name: 'dashboard',
  title: '仪表盘',
  order: 1,
  routes: [
    {
      path: '/workspace/dashboard',
      name: 'WorkspaceDashboard',
      component: () => import('./views/DashboardView.vue'),
      meta: {
        title: '仪表盘',
        icon: 'Odometer',
        affix: true,
        breadcrumb: ['仪表盘']
      }
    }
  ],
  menus: [
    {
      key: 'workspace-dashboard',
      title: '仪表盘',
      icon: 'Odometer',
      route: '/workspace/dashboard'
    }
  ]
}
