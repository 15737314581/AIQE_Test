export default {
  name: 'dynfunc',
  title: 'AI-动态函数',
  order: 1.7,
  routes: [
    {
      path: '/dynfunc/manage',
      name: 'DynamicFunctionManage',
      component: () => import('./views/DynamicFunctionView.vue'),
      meta: {
        title: 'AI-动态函数',
        icon: 'MagicStick',
        breadcrumb: ['AI-动态函数']
      }
    }
  ],
  menus: [
    {
      key: 'dynfunc-manage',
      title: 'AI-动态函数',
      icon: 'MagicStick',
      route: '/dynfunc/manage'
    }
  ]
}
