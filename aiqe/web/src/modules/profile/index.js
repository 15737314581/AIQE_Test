export default {
  name: 'profile',
  title: '个人中心',
  order: 3,
  routes: [
    {
      path: '/profile',
      name: 'Profile',
      component: () => import('./views/ProfileView.vue'),
      meta: { title: '个人中心', icon: 'User', breadcrumb: ['个人中心'] }
    }
  ],
  menus: [{ key: 'profile', title: '个人中心', icon: 'User', route: '/profile' }]
}
