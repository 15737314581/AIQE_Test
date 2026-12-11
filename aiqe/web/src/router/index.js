import { createRouter, createWebHistory } from 'vue-router'
import BasicLayout from '@/layouts/BasicLayout.vue'
import NotFoundView from '@/views/NotFoundView.vue'
import { layoutRoutes, publicRoutes } from '@/core/modules'
import { useAuthStore } from '@/modules/auth/store'
import { useTabsStore } from '@/stores/tabs'
import { useSettingsStore } from '@/stores/settings'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    ...publicRoutes,
    {
      path: '/',
      component: BasicLayout,
      redirect: '/workspace/dashboard',
      children: [
        ...layoutRoutes,
        { path: '/home', redirect: '/workspace/dashboard' },
        {
          path: '/:pathMatch(.*)*',
          name: 'NotFound',
          component: NotFoundView,
          meta: { title: '页面不存在' }
        }
      ]
    }
  ],
  scrollBehavior: () => ({ top: 0 })
})

router.beforeEach((to) => {
  const auth = useAuthStore()

  if (to.meta.public) {
    // 已登录用户不再进入登录/注册页
    if (auth.isLoggedIn.value && (to.name === 'Login' || to.name === 'Register')) {
      return { path: '/workspace/dashboard' }
    }
    return true
  }

  if (!auth.isLoggedIn.value) {
    return { name: 'Login', query: { redirect: to.fullPath } }
  }
  return true
})

router.afterEach((to) => {
  useTabsStore().addTab(to)
  const platformName = useSettingsStore().state.platformName || 'AIQE 测试管理平台'
  document.title = to.meta.title ? `${to.meta.title} · ${platformName}` : platformName
})

export default router
