/**
 * 模型中心接口封装：对应后端 /api/v1/models
 */
import { http } from '@/core/http'

/** 后端字段 snake_case → 前端 camelCase；Key 只使用脱敏值 */
function toModel(model) {
  return {
    id: model.id,
    name: model.name,
    provider: model.provider,
    modelCode: model.model_code,
    baseUrl: model.base_url,
    keyMasked: model.key_masked,
    isDefault: model.is_default,
    createdAt: model.created_at,
    updatedAt: model.updated_at
  }
}

/** 表单值 → 后端入参 */
function toPayload({ name, provider, modelCode, baseUrl, apiKey }) {
  return {
    name,
    provider,
    model_code: modelCode,
    base_url: baseUrl,
    api_key: apiKey || ''
  }
}

export async function listModels() {
  const data = await http.get('/models')
  return data.map(toModel)
}

export async function createModel(form) {
  return toModel(await http.post('/models', toPayload(form)))
}

export async function updateModel(id, form) {
  return toModel(await http.put(`/models/${id}`, toPayload(form)))
}

export async function deleteModel(id) {
  await http.delete(`/models/${id}`)
}

export async function setDefaultModel(id) {
  return toModel(await http.post(`/models/${id}/default`))
}
