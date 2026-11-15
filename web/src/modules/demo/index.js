export default {
  name: 'demo',
  title: '示例中心',
  order: 5,
  // 示例中心不占用左侧菜单，入口放在仪表盘「常用功能」中
  routes: [
    {
      path: '/demo/menu',
      name: 'DemoMenu',
      component: () => import('./views/MenuDemoView.vue'),
      meta: { title: '菜单与模块示例', icon: 'Menu', breadcrumb: ['菜单与模块示例'] }
    },
    {
      path: '/demo/jump',
      name: 'DemoJump',
      component: () => import('./views/JumpDemoView.vue'),
      meta: { title: '多页跳转示例', icon: 'Position', breadcrumb: ['多页跳转示例'] }
    },
    {
      path: '/demo/jump/alpha',
      name: 'DemoJumpAlpha',
      component: () => import('./views/JumpAlphaView.vue'),
      meta: { title: '跳转页面 A', icon: 'Document', breadcrumb: ['多页跳转示例', '跳转页面 A'] }
    },
    {
      path: '/demo/jump/beta',
      name: 'DemoJumpBeta',
      component: () => import('./views/JumpBetaView.vue'),
      meta: { title: '跳转页面 B', icon: 'Document', breadcrumb: ['多页跳转示例', '跳转页面 B'] }
    },
    {
      path: '/demo/tabs',
      name: 'DemoTabs',
      component: () => import('./views/TabDemoView.vue'),
      meta: { title: '页签缓存示例', icon: 'CopyDocument', breadcrumb: ['页签缓存示例'] }
    }
  ]
}
