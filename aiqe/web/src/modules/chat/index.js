/**
 * AI 对话模块
 *
 * 路由固定为 /workspace/chat；入口在顶栏右侧按钮，用于展开/折叠右侧对话坞，
 * 因此不注册左侧菜单项。
 */
export default {
  name: 'chat',
  title: 'AI 对话',
  order: 1.55,
  routes: [
    {
      path: '/workspace/chat',
      name: 'WorkspaceChat',
      component: () => import('./views/ChatView.vue'),
      meta: {
        title: 'AI 对话',
        icon: 'ChatDotRound',
        breadcrumb: ['AI 对话']
      }
    }
  ]
}
