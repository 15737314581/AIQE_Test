/**
 * 自动化流程编排接口封装
 * 对应后端 /api/v1/projects/{projectId}/automation-flows，
 * 一个编排对应工作空间 AI-自动化测试编排/{编排ID}.yaml 文件。
 */
import { http } from '@/core/http'

const BASE = (projectId) => `/projects/${projectId}/automation-flows`

/** 后端字段 snake_case → 前端 camelCase */
function toFlow(item) {
  return {
    id: item.id,
    name: item.name,
    description: item.description || '',
    priority: item.priority || 'medium',
    tags: item.tags || [],
    nodeCount: item.node_count || 0,
    updatedAt: item.updated_at || ''
  }
}

function toDetail(item) {
  return {
    ...toFlow(item),
    caseFlows: item.case_flows || []
  }
}

/** 编排列表 */
export async function queryFlows(projectId) {
  const data = await http.get(BASE(projectId))
  return data.map(toFlow)
}

/** 编排详情：含节点列表与 YAML 原文 */
export async function queryFlowDetail(projectId, flowId) {
  return toDetail(await http.get(`${BASE(projectId)}/${encodeURIComponent(flowId)}`))
}

/** 新增编排：ID 由后端生成，节点列表初始为空 */
export async function createFlow(projectId, { name, description = '', priority = 'medium' }) {
  return toDetail(
    await http.post(BASE(projectId), {
      name: name.trim(),
      description: description.trim(),
      priority
    })
  )
}

/** 编辑编排：名称、说明、用例等级、节点列表整体写回 */
export async function updateFlow(
  projectId,
  flowId,
  { name, description = '', priority = 'medium', caseFlows = [] }
) {
  return toDetail(
    await http.put(`${BASE(projectId)}/${encodeURIComponent(flowId)}`, {
      name: name.trim(),
      description: description.trim(),
      priority,
      case_flows: caseFlows
    })
  )
}

/** 复制编排：新 ID，名称追加「-副本」，节点内容一并复制 */
export async function copyFlow(projectId, flowId) {
  return toDetail(await http.post(`${BASE(projectId)}/${encodeURIComponent(flowId)}/copy`))
}

/** 删除编排对应的 YAML 文件 */
export async function deleteFlow(projectId, flowId) {
  await http.delete(`${BASE(projectId)}/${encodeURIComponent(flowId)}`)
}
