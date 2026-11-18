/**
 * 测试环境与环境变量接口封装
 * 对应后端 /api/v1/projects/{projectId}/envs
 */
import { http } from '@/core/http'

const BASE = (projectId) => `/projects/${projectId}/envs`

/** 后端环境字段 snake_case → 前端 camelCase */
function toEnv(env) {
  return {
    key: env.key,
    name: env.name,
    description: env.description || '',
    enabled: env.enabled,
    isDefault: env.is_default,
    variableCount: env.variable_count || 0
  }
}

/** 后端变量字段 → 前端字段 */
function toVariable(item) {
  return {
    key: item.key,
    description: item.description || '',
    value: item.value ?? ''
  }
}

/** 环境列表（后端会自动保障 default 默认环境存在） */
export async function queryEnvs(projectId) {
  const data = await http.get(BASE(projectId))
  return data.map(toEnv)
}

export async function createEnv(projectId, { key, name, description = '' }) {
  return toEnv(
    await http.post(BASE(projectId), {
      key,
      name,
      description
    })
  )
}

export async function updateEnv(projectId, envKey, { name, description = '', enabled }) {
  return toEnv(await http.put(`${BASE(projectId)}/${envKey}`, { name, description, enabled }))
}

export async function deleteEnv(projectId, envKey) {
  await http.delete(`${BASE(projectId)}/${envKey}`)
}

/** 设为默认：后端会清除其他环境的默认标记 */
export async function setDefaultEnv(projectId, envKey) {
  return toEnv(await http.post(`${BASE(projectId)}/${envKey}/default`))
}

/** 切换启用/禁用（默认环境不能被禁用） */
export async function toggleEnv(projectId, envKey) {
  return toEnv(await http.post(`${BASE(projectId)}/${envKey}/toggle`))
}

/** 环境变量列表 */
export async function queryEnvVariables(projectId, envKey) {
  const data = await http.get(`${BASE(projectId)}/${envKey}/variables`)
  return data.map(toVariable)
}

/** 重新从磁盘加载环境变量 */
export async function reloadEnvVariables(projectId, envKey) {
  const data = await http.post(`${BASE(projectId)}/${envKey}/variables/reload`)
  return data.map(toVariable)
}

/** 新增变量（自动同步 Key 到其他环境，值留空） */
export async function createEnvVariable(projectId, envKey, { key, description = '', value = '' }) {
  return toVariable(
    await http.post(`${BASE(projectId)}/${envKey}/variables`, {
      key,
      description,
      value
    })
  )
}

/** 批量新增变量 */
export async function batchCreateEnvVariables(projectId, envKey, variables) {
  const data = await http.post(`${BASE(projectId)}/${envKey}/variables/batch`, { variables })
  return data.map(toVariable)
}

/** 更新变量：说明同步到其他环境，值只改当前环境 */
export async function updateEnvVariable(projectId, envKey, varKey, { description = '', value = '' }) {
  return toVariable(
    await http.put(`${BASE(projectId)}/${envKey}/variables/${encodeURIComponent(varKey)}`, {
      description,
      value
    })
  )
}

/** 删除变量（从项目所有环境移除） */
export async function deleteEnvVariable(projectId, envKey, varKey) {
  await http.delete(`${BASE(projectId)}/${envKey}/variables/${encodeURIComponent(varKey)}`)
}

/**
 * 加载所选环境的变量上下文（变量 Key → 值）
 * 用例执行前注入到请求参数，保证不同环境只差值。
 */
export async function loadEnvContext(projectId, envKey) {
  const data = await http.get(`${BASE(projectId)}/${envKey}/context`)
  return data.context || {}
}

/**
 * 用环境变量上下文渲染 {{变量Key}} 占位符
 * 未匹配到的占位符原样保留，便于调用方排查缺失变量。
 */
export function renderWithContext(template, context) {
  if (!template) return template
  return String(template).replace(
    /\{\{\s*([A-Za-z_][A-Za-z0-9_.-]*)\s*\}\}/g,
    (match, name) =>
      Object.prototype.hasOwnProperty.call(context || {}, name) ? String(context[name]) : match
  )
}
