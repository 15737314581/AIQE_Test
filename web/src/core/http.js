/**
 * 统一 HTTP 客户端
 *
 * 约定：
 * - 所有业务接口统一走 /api/v1 前缀（开发环境由 vite 代理到本地后端）
 * - 成功响应 { code: 0, message, data }，直接返回 data
 * - 失败响应 HTTP 非 2xx 且 { code, message, data: null }，抛出 Error(message)
 * - token 失效（401）时清理本地登录态并跳转登录页
 */
import { read, remove } from './storage'

const BASE_URL = '/api/v1'

/** 过滤空值后拼查询串 */
function buildUrl(path, params) {
  const query = new URLSearchParams()
  Object.entries(params ?? {}).forEach(([key, value]) => {
    if (value !== '' && value !== null && value !== undefined) query.append(key, value)
  })
  const search = query.toString()
  return search ? `${BASE_URL}${path}?${search}` : `${BASE_URL}${path}`
}

async function request(path, { method = 'GET', body, params } = {}) {
  const headers = {}
  if (body !== undefined) headers['Content-Type'] = 'application/json'

  const token = read('token', '')
  if (token) headers.Authorization = `Bearer ${token}`

  let response
  try {
    response = await fetch(buildUrl(path, params), {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body)
    })
  } catch {
    throw new Error('网络异常，请确认后端服务已启动')
  }

  const payload = await response.json().catch(() => null)

  if (response.status === 401) {
    // 登录接口本身不跳转，由页面展示「账号或密码错误」
    remove('token')
    remove('user')
    if (window.location.pathname !== '/login') {
      const redirect = encodeURIComponent(window.location.pathname + window.location.search)
      window.location.replace(`/login?redirect=${redirect}`)
    }
  }

  if (!response.ok || !payload || payload.code !== 0) {
    throw new Error(payload?.message || `请求失败（HTTP ${response.status}）`)
  }

  return payload.data
}

export const http = {
  get: (path, params) => request(path, { params }),
  post: (path, body) => request(path, { method: 'POST', body }),
  put: (path, body) => request(path, { method: 'PUT', body }),
  delete: (path) => request(path, { method: 'DELETE' })
}
