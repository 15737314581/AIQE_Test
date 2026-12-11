/**
 * AI 自动化菜单分组
 *
 * 仅负责左侧菜单的分组展示，五个子菜单分别属于 testenv / dynfunc / flow / plan / report 模块，
 * 路由仍由各模块自行注册，这里只做菜单聚合。
 */
export default {
  name: 'automation',
  title: 'AI 自动化',
  order: 1.6,
  routes: [],
  menus: [
    {
      key: 'automation',
      title: 'AI 自动化',
      icon: 'Cpu',
      children: [
        { key: 'testenv-config', title: 'AI-环境配置', icon: 'Tools', route: '/testenv/config' },
        { key: 'dynfunc-manage', title: 'AI-动态函数', icon: 'MagicStick', route: '/dynfunc/manage' },
        {
          key: 'automation-flow-linear',
          title: 'AI-自动化流程编排',
          icon: 'Share',
          route: '/workspace/automation-flow-linear'
        },
        { key: 'automation-plan', title: 'AI-自动化测试计划', icon: 'Calendar', route: '/workspace/automation-plan' },
        {
          key: 'automation-report',
          title: 'AI-自动化测试报告',
          icon: 'Document',
          route: '/workspace/automation-report'
        }
      ]
    }
  ]
}
