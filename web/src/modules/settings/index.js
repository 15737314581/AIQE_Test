export default {
  name: 'settings',
  title: '系统设置',
  order: 4,
  routes: [
    {
      path: '/settings',
      name: 'Settings',
      component: () => import('./views/SettingsView.vue'),
      meta: { title: '系统设置', icon: 'Tools', breadcrumb: ['系统管理', '系统设置'] }
    }
  ],
  menus: []
}
