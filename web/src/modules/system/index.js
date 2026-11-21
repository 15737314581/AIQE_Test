export default {
  name: 'system',
  title: '系统管理',
  order: 2,
  routes: [
    {
      path: '/system/user',
      name: 'SystemUser',
      component: () => import('./views/UserManageView.vue'),
      meta: {
        title: '用户管理',
        icon: 'UserFilled',
        breadcrumb: ['系统管理', '用户管理']
      }
    }
  ],
  menus: [
    {
      key: 'system',
      title: '系统管理',
      icon: 'Setting',
      children: [
        { key: 'system-user', title: '用户管理', icon: 'UserFilled', route: '/system/user' },
        { key: 'settings', title: '系统设置', icon: 'Tools', route: '/settings' }
      ]
    }
  ]
}
