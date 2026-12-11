/**
 * AI-动态函数管理接口封装
 * 对应后端 /api/v1/projects/{projectId}/functions 与 /function-types
 */
import { http } from '@/core/http'

const TYPE_BASE = (projectId) => `/projects/${projectId}/function-types`
const BASE = (projectId) => `/projects/${projectId}/functions`

/** 后端字段 snake_case → 前端 camelCase */
function toType(item) {
  return { name: item.name, count: item.count || 0 }
}

function toParam(item) {
  return {
    code: item.code,
    name: item.name || '',
    type: item.type || 'string',
    required: Boolean(item.required),
    default: item.default ?? '',
    description: item.description || '',
    testValue: item.test_value ?? ''
  }
}

function toOutput(item) {
  return {
    key: item.key,
    name: item.name || '',
    type: item.type || 'any',
    description: item.description || ''
  }
}

function toFunction(item) {
  return {
    code: item.code,
    type: item.type,
    name: item.name,
    description: item.description || '',
    enabled: Boolean(item.enabled),
    paramCount: item.param_count || 0,
    outputCount: item.output_count || 0,
    updatedAt: item.updated_at || 0
  }
}

function toDetail(item) {
  return {
    ...toFunction(item),
    params: (item.params || []).map(toParam),
    outputs: (item.outputs || []).map(toOutput),
    body: item.body || ''
  }
}

/** 前端字段 → 后端请求体 */
function toPayload(data) {
  return {
    type: data.type,
    name: data.name,
    description: data.description || '',
    enabled: Boolean(data.enabled),
    params: (data.params || []).map((item) => ({
      code: item.code.trim(),
      name: (item.name || '').trim(),
      type: item.type || 'string',
      required: Boolean(item.required),
      default: item.default ?? '',
      description: (item.description || '').trim(),
      test_value: item.testValue ?? ''
    })),
    outputs: (data.outputs || []).map((item) => ({
      key: item.key.trim(),
      name: (item.name || '').trim(),
      type: item.type || 'any',
      description: (item.description || '').trim()
    })),
    body: data.body
  }
}

/* ---------- 函数类型 ---------- */

export async function queryFunctionTypes(projectId) {
  const data = await http.get(TYPE_BASE(projectId))
  return data.map(toType)
}

export async function createFunctionType(projectId, name) {
  return toType(await http.post(TYPE_BASE(projectId), { name }))
}

export async function renameFunctionType(projectId, oldName, name) {
  return toType(
    await http.put(`${TYPE_BASE(projectId)}/${encodeURIComponent(oldName)}`, { name })
  )
}

export async function deleteFunctionType(projectId, name) {
  await http.delete(`${TYPE_BASE(projectId)}/${encodeURIComponent(name)}`)
}

/* ---------- 函数 ---------- */

/** 函数列表：关键字、类型筛选、是否包含禁用 */
export async function queryFunctions(projectId, { keyword = '', type = '', includeDisabled = true } = {}) {
  const data = await http.get(BASE(projectId), {
    keyword,
    type,
    include_disabled: includeDisabled
  })
  return data.map(toFunction)
}

export async function queryFunctionDetail(projectId, code) {
  return toDetail(await http.get(`${BASE(projectId)}/${encodeURIComponent(code)}`))
}

export async function createFunction(projectId, data) {
  const payload = toPayload(data)
  return toDetail(
    await http.post(BASE(projectId), { code: data.code.trim(), ...payload })
  )
}

export async function updateFunction(projectId, code, data) {
  return toDetail(
    await http.put(`${BASE(projectId)}/${encodeURIComponent(code)}`, toPayload(data))
  )
}

export async function deleteFunction(projectId, code) {
  await http.delete(`${BASE(projectId)}/${encodeURIComponent(code)}`)
}

export async function toggleFunction(projectId, code) {
  return toDetail(await http.post(`${BASE(projectId)}/${encodeURIComponent(code)}/toggle`))
}

/** 测试执行：注入环境变量上下文与输入参数 */
export async function runFunction(projectId, code, { envKey = '', params = {} } = {}) {
  const data = await http.post(`${BASE(projectId)}/${encodeURIComponent(code)}/run`, {
    env_key: envKey || null,
    params
  })
  return {
    result: data.result,
    envContext: data.env_context || {},
    durationMs: data.duration_ms || 0,
    stdout: data.stdout || '',
    stderr: data.stderr || ''
  }
}
