/** 智能体中心接口封装：配置存数据库，工作空间目录由后端创建 */
import { http } from '@/core/http'

function mapAgent(item) {
  return {
    id: item.id,
    name: item.name,
    description: item.description ?? '',
    model: item.model ?? '',
    modelId: item.model_id ?? null,
    skillCount: item.skill_count ?? 0,
    mcpCount: item.mcp_count ?? 0,
    workspacePath: item.workspace_path ?? '',
    enabled: item.enabled ?? true,
    createdAt: item.created_at ?? '',
    updatedAt: item.updated_at ?? ''
  }
}

export async function listAgents(projectId) {
  const data = await http.get('/agents', { project_id: projectId })
  return {
    total: data?.total ?? 0,
    items: (data?.items ?? []).map(mapAgent)
  }
}

export async function getAgent(agentId) {
  const data = await http.get(`/agents/${agentId}`)
  return {
    ...mapAgent(data),
    systemPrompt: data?.system_prompt ?? '',
    skills: data?.skills ?? [],
    mcp: data?.mcp ?? []
  }
}

function toPayload({ name, systemPrompt, description, modelId, skills, mcp }) {
  return {
    name,
    system_prompt: systemPrompt,
    description,
    model_id: modelId ?? null,
    skills: skills ?? [],
    mcp: mcp ?? []
  }
}

export async function createAgent({ projectId, ...form }) {
  return mapAgent(await http.post('/agents', { project_id: projectId, ...toPayload(form) }))
}

/** 复制智能体到其他项目：目标项目缺失的绑定由后端过滤并返回 */
export async function copyAgent(agentId, { projectId, name }) {
  const data = await http.post(`/agents/${agentId}/copy`, {
    project_id: projectId,
    name
  })
  return {
    ...mapAgent(data),
    skippedSkills: data?.skipped_skills ?? [],
    skippedMcp: data?.skipped_mcp ?? []
  }
}

export async function updateAgent(agentId, form) {
  return mapAgent(await http.put(`/agents/${agentId}`, toPayload(form)))
}

export async function deleteAgent(agentId) {
  return http.delete(`/agents/${agentId}`)
}
