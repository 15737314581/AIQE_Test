/**
 * 知识库模块
 *
 * 路由固定为 /knowledge；文档存放在当前项目工作空间的 AI-知识库 目录。
 * 左侧为文件夹树，右侧为当前文件夹的内容列表。
 */
export default {
  name: 'knowledge',
  title: '知识库',
  order: 1.43,
  routes: [
    {
      path: '/knowledge',
      name: 'Knowledge',
      component: () => import('./views/KnowledgeView.vue'),
      meta: {
        title: '知识库',
        icon: 'Collection',
        breadcrumb: ['知识库']
      }
    }
  ]
}
