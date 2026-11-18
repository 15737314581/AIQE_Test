export default {
  name: 'project',
  title: '项目中心',
  order: 1.5,
  routes: [
    {
      path: '/project/center',
      name: 'ProjectCenter',
      component: () => import('./views/ProjectCenterView.vue'),
      meta: {
        title: '项目中心',
        icon: 'FolderOpened',
        breadcrumb: ['项目中心']
      }
    },
    {
      path: '/workspace',
      name: 'Workspace',
      component: () => import('./views/WorkspaceView.vue'),
      meta: {
        title: '工作空间',
        icon: 'Files',
        breadcrumb: ['工作空间']
      }
    }
  ],
  menus: [
    {
      key: 'project-center',
      title: '项目中心',
      icon: 'FolderOpened',
      route: '/project/center'
    },
    {
      key: 'workspace',
      title: '工作空间',
      icon: 'Files',
      route: '/workspace'
    }
  ]
}
