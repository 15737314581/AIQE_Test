export default {
  name: 'home',
  title: '仪表盘',
  order: 1,
  routes: [
    {
      path: '/home',
      name: 'Home',
      component: () => import('./views/HomeView.vue'),
      meta: { title: '仪表盘', icon: 'Odometer', affix: true, breadcrumb: ['仪表盘'] }
    }
  ],
  menus: [{ key: 'home', title: '仪表盘', icon: 'Odometer', route: '/home' }]
}
