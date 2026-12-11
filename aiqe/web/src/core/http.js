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

/** 附加登录令牌 */
function authHeaders() {
  const token = read('token', '')
  return token ? { Authorization: `Bearer ${token}` } : {}
}

/** 401：清理登录态并跳转登录页 */
function handleUnauthorized() {
  remove('token')
  remove('user')
  if (window.location.pathname !== '/login') {
    const redirect = encodeURIComponent(window.location.pathname + window.location.search)
    window.location.replace(`/login?redirect=${redirect}`)
  }
}

async function request(path, { method = 'GET', body, form, params } = {}) {
  const headers = { ...authHeaders() }
  if (body !== undefined) headers['Content-Type'] = 'application/json'

  let response
  try {
    response = await fetch(buildUrl(path, params), {
      method,
      headers,
      body: form ?? (body === undefined ? undefined : JSON.stringify(body))
    })
  } catch {
    throw new Error('网络异常，请确认后端服务已启动')
  }

  const payload = await response.json().catch(() => null)

  if (response.status === 401) {
    // 登录接口本身不跳转，由页面展示「账号或密码错误」
    handleUnauthorized()
  }

  if (!response.ok || !payload || payload.code !== 0) {
    throw new Error(payload?.message || `请求失败（HTTP ${response.status}）`)
  }

  return payload.data
}

/** 从 Content-Disposition 解析下载文件名（兼容 RFC 5987 中文名） */
function parseFilename(disposition) {
  if (!disposition) return ''
  const utf8 = /filename\*=UTF-8''([^;]+)/i.exec(disposition)
  if (utf8) {
    try {
      return decodeURIComponent(utf8[1])
    } catch {
      // 编码异常时退回普通文件名
    }
  }
  const plain = /filename="?([^";]+)"?/i.exec(disposition)
  return plain ? plain[1] : ''
}

/** 文件下载：返回 { blob, filename }，由调用方触发浏览器保存 */
async function download(path, params) {
  let response
  try {
    response = await fetch(buildUrl(path, params), { headers: authHeaders() })
  } catch {
    throw new Error('网络异常，请确认后端服务已启动')
  }

  if (response.status === 401) {
    handleUnauthorized()
    throw new Error('登录已失效，请重新登录')
  }
  if (!response.ok) {
    const payload = await response.json().catch(() => null)
    throw new Error(payload?.message || `下载失败（HTTP ${response.status}）`)
  }

  return {
    blob: await response.blob(),
    filename: parseFilename(response.headers.get('content-disposition'))
  }
}

/**
 * 流式 POST：返回原始 Response，由调用方读取 ReadableStream（用于 SSE）
 *
 * 支持传入 AbortSignal，调用方中断时保持原始 AbortError，便于上层区分「主动停止」与网络异常。
 */
async function postStream(path, body, { signal } = {}) {
  const headers = { ...authHeaders(), 'Content-Type': 'application/json' }

  let response
  try {
    response = await fetch(`${BASE_URL}${path}`, {
      method: 'POST',
      headers,
      body: JSON.stringify(body),
      signal
    })
  } catch (error) {
    if (error?.name === 'AbortError') throw error
    throw new Error('网络异常，请确认后端服务已启动')
  }

  if (response.status === 401) {
    handleUnauthorized()
  }
  if (!response.ok) {
    const payload = await response.json().catch(() => null)
    throw new Error(payload?.message || `请求失败（HTTP ${response.status}）`)
  }

  return response
}

export const http = {
  get: (path, params) => request(path, { params }),
  post: (path, body) => request(path, { method: 'POST', body }),
  put: (path, body) => request(path, { method: 'PUT', body }),
  delete: (path, params) => request(path, { method: 'DELETE', params }),
  /** multipart 上传：Content-Type 交给浏览器自动补 boundary */
  postForm: (path, form, params) => request(path, { method: 'POST', form, params }),
  postStream,
  download
}
