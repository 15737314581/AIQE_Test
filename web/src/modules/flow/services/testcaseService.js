/**
 * 自动化测试用例读取接口封装
 * 对应后端 /api/v1/projects/{projectId}/test-cases，
 * 数据来源为工作空间 AI-自动化测试用例/{类型}/_index.yaml。
 */
import { http } from '@/core/http'

const BASE = (projectId) => `/projects/${projectId}/test-cases`

function toCase(item) {
  return {
    id: item.id,
    title: item.title,
    priority: item.priority || '',
    module: item.module || '',
    caseType: item.case_type || '',
    casePath: item.case_path || '',
    inputs: item.inputs || [],
    updatedAt: item.updated_at || ''
  }
}

/** 用例类型列表（含索引数量） */
export async function queryCaseTypes(projectId) {
  const data = await http.get(`${BASE(projectId)}/types`)
  return data.map((item) => ({ name: item.name, count: item.count || 0 }))
}

/** 指定类型下的用例列表 */
export async function queryCases(projectId, caseType) {
  const data = await http.get(BASE(projectId), { type: caseType })
  return data.map(toCase)
}

/** 用例 YAML 原文，供节点编辑的 Yaml 面板回显 */
export async function queryCaseYaml(projectId, caseType, caseId) {
  return http.get(
    `${BASE(projectId)}/${encodeURIComponent(caseType)}/${encodeURIComponent(caseId)}/yaml`
  )
}
