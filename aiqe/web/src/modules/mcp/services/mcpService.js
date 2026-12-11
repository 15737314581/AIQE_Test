/** MCP 中心接口封装：所有请求都带当前项目 ID */
import { http } from '@/core/http'

function mapMcp(item) {
  return {
    name: item.name,
    type: item.type ?? 'unknown',
    description: item.description ?? '',
    updatedAt: item.updated_at ?? ''
  }
}

function mapDetail(data, fallbackName) {
  return {
    name: data?.name ?? fallbackName,
    type: data?.type ?? 'unknown',
    command: data?.command ?? '',
    args: data?.args ?? [],
    url: data?.url ?? '',
    env: data?.env ?? {},
    description: data?.description ?? '',
    updatedAt: data?.updated_at ?? '',
    content: data?.content ?? ''
  }
}

export async function listMcps(projectId) {
  const data = await http.get('/mcps', { project_id: projectId })
  return {
    total: data?.total ?? 0,
    items: (data?.items ?? []).map(mapMcp)
  }
}

export async function createMcp({ projectId, name, type, target, env, description }) {
  return mapMcp(
    await http.post('/mcps', {
      project_id: projectId,
      name,
      type,
      target,
      env,
      description
    })
  )
}

export async function createMcpFromJson(projectId, content) {
  return mapMcp(
    await http.post('/mcps/json', { project_id: projectId, content })
  )
}

export async function getMcp(projectId, name) {
  return mapDetail(
    await http.get(`/mcps/${encodeURIComponent(name)}`, { project_id: projectId }),
    name
  )
}

export async function updateMcp(projectId, name, payload) {
  return mapDetail(
    await http.put(`/mcps/${encodeURIComponent(name)}`, {
      project_id: projectId,
      name: payload.name,
      type: payload.type,
      command: payload.command ?? '',
      args: payload.args ?? [],
      url: payload.url ?? '',
      env: payload.env ?? {},
      description: payload.description ?? ''
    }),
    payload.name
  )
}

export async function updateMcpJson(projectId, name, content) {
  return mapDetail(
    await http.put(`/mcps/${encodeURIComponent(name)}/json`, {
      project_id: projectId,
      content
    }),
    name
  )
}

export async function deleteMcp(projectId, name) {
  return http.delete(`/mcps/${encodeURIComponent(name)}`, { project_id: projectId })
}
