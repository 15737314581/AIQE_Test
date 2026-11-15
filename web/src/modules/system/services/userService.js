/**
 * 用户管理接口封装：对应后端 /api/v1/users
 */
import { http } from '@/core/http'

/** 后端字段 created_at → 前端 createdAt */
function toUser(user) {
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

/** 条件查询 + 分页 */
export async function queryUsers({ keyword = '', role = '', status = '', page = 1, size = 10 } = {}) {
  const data = await http.get('/users', { keyword, role, status, page, size })
  return {
    items: data.items.map(toUser),
    total: data.total,
    page: data.page,
    size: data.size
  }
}

/** 用户总数（首页指标） */
export async function getUserCount() {
  const data = await http.get('/users', { page: 1, size: 1 })
  return data.total
}

export async function createUser(payload) {
  return toUser(await http.post('/users', payload))
}

export async function updateUser(id, payload) {
  return toUser(await http.put(`/users/${id}`, payload))
}

export async function deleteUser(id) {
  await http.delete(`/users/${id}`)
}

/** 重置密码，默认 123456；返回新密码供提示文案使用 */
export async function resetPassword(id, password = '123456') {
  await http.post(`/users/${id}/reset-password`, { password })
  return password
}

/** 启用 / 禁用切换 */
export async function toggleUserStatus(id) {
  return toUser(await http.post(`/users/${id}/toggle-status`))
}
