export default {
  name: 'testenv',
  title: 'AI-环境配置',
  order: 1.6,
  routes: [
    {
      path: '/testenv/config',
      name: 'TestEnvConfig',
      component: () => import('./views/EnvConfigView.vue'),
      meta: {
        title: 'AI-环境配置',
        icon: 'Tools',
        breadcrumb: ['AI-环境配置']
      }
    }
  ],
  menus: [
    {
      key: 'testenv-config',
      title: 'AI-环境配置',
      icon: 'Tools',
      route: '/testenv/config'
    }
  ]
}
