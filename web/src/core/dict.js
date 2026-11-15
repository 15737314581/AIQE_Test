/** 角色字典：顶栏、用户管理共用 */
export const ROLE_LABELS = {
  admin: '超级管理员',
  tester: '测试工程师',
  dev: '开发工程师',
  guest: '只读用户'
}

export const ROLE_OPTIONS = Object.entries(ROLE_LABELS).map(([value, label]) => ({ value, label }))

export function roleLabel(role) {
  return ROLE_LABELS[role] ?? role
}
