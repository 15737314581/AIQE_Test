/**
 * Skill 中心模块
 *
 * 路由固定为 /skill；入口在顶栏 header 的「Skill 中心」按钮，不注册左侧菜单。
 */
export default {
  name: 'skill',
  title: 'Skill 中心',
  order: 1.48,
  routes: [
    {
      path: '/skill',
      name: 'SkillCenter',
      component: () => import('./views/SkillCenterView.vue'),
      meta: {
        title: 'Skill 中心',
        icon: 'MagicStick',
        breadcrumb: ['Skill 中心']
      }
    },
    {
      path: '/skill/:name',
      name: 'SkillDetail',
      component: () => import('./views/SkillDetailView.vue'),
      meta: {
        title: 'Skill 详情',
        icon: 'MagicStick',
        breadcrumb: ['Skill 中心', '详情']
      }
    }
  ]
}
