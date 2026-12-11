export default {
  name: 'auth',
  title: '登录认证',
  order: 0,
  // 公共路由：不挂在主布局下，也不需要登录
  publicRoutes: [
    {
      path: '/login',
      name: 'Login',
      component: () => import('./views/LoginView.vue'),
      meta: { title: '登录', public: true }
    },
    {
      path: '/register',
      name: 'Register',
      component: () => import('./views/RegisterView.vue'),
      meta: { title: '注册', public: true }
    }
  ]
}
