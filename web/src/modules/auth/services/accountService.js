import { http } from '@/core/http'

/** 后端用户字段 → 前端展示字段（created_at → createdAt） */
export function toProfile(user) {
  if (!user) return null
  return {
    id: user.id,
    username: user.username,
    nickname: user.nickname,
    phone: user.phone,
    role: user.role,
    status: user.status,
    createdAt: user.created_at
  }
}

/** 账号密码登录，返回 { token, user } */
export async function loginAccount(username, password) {
  const data = await http.post('/auth/login', { username, password })
  return { token: data.token, user: toProfile(data.user) }
}

/** 退出登录：后端无状态，接口失败不阻塞前端清理 */
export async function logoutAccount() {
  await http.post('/auth/logout').catch(() => {})
}
