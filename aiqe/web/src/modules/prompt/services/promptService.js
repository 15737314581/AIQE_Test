/**
 * 提示词中心接口封装：对应后端 /api/v1/prompts
 */
import { http } from '@/core/http'

/** 后端字段 snake_case → 前端 camelCase */
function toPrompt(prompt) {
  return {
    id: prompt.id,
    name: prompt.name,
    content: prompt.content,
    createdAt: prompt.created_at,
    updatedAt: prompt.updated_at
  }
}

/** 表单值 → 后端入参 */
function toPayload({ name, content }) {
  return {
    name,
    content
  }
}

export async function listPrompts() {
  const data = await http.get('/prompts')
  return data.map(toPrompt)
}

export async function createPrompt(form) {
  return toPrompt(await http.post('/prompts', toPayload(form)))
}

export async function updatePrompt(id, form) {
  return toPrompt(await http.put(`/prompts/${id}`, toPayload(form)))
}

export async function deletePrompt(id) {
  await http.delete(`/prompts/${id}`)
}
