/** Skill 中心接口封装：所有请求都带当前项目 ID */
import { http } from '@/core/http'

function mapSkill(item) {
  return {
    name: item.name,
    dirName: item.dir_name ?? item.name,
    description: item.description ?? '',
    content: item.content ?? '',
    updatedAt: item.updated_at ?? ''
  }
}

export async function listSkills(projectId) {
  const data = await http.get('/skills', { project_id: projectId })
  return {
    total: data?.total ?? 0,
    items: (data?.items ?? []).map(mapSkill)
  }
}

export async function createSkill({ projectId, name, description, content }) {
  const data = await http.post('/skills', {
    project_id: projectId,
    name,
    description,
    content
  })
  return mapSkill(data)
}

export async function getSkill(projectId, name) {
  return mapSkill(await http.get(`/skills/${encodeURIComponent(name)}`, { project_id: projectId }))
}

export async function updateSkill(projectId, name, content, description) {
  const payload = { project_id: projectId, content }
  if (description !== undefined) payload.description = description
  const data = await http.put(`/skills/${encodeURIComponent(name)}`, payload)
  return mapSkill(data)
}

export async function deleteSkill(projectId, name) {
  return http.delete(`/skills/${encodeURIComponent(name)}`, { project_id: projectId })
}

export async function uploadSkillPack(projectId, file) {
  const form = new FormData()
  form.append('file', file)
  return http.postForm('/skills/upload', form, { project_id: projectId })
}
