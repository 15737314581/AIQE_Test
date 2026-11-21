/**
 * AI 自动化测试计划接口封装
 * 对应后端 /api/v1/projects/{projectId}/automation-plans，
 * 一个计划对应工作空间 AI-自动化测试计划/{目录名}/meta.yaml 文件。
 */
import { http } from '@/core/http'

const BASE = (projectId) => `/projects/${projectId}/automation-plans`

/** 后端字段 snake_case → 前端 camelCase */
function toPlan(item) {
  return {
    id: item.id,
    dirName: item.dir_name,
    name: item.name,
    description: item.description || '',
    priority: item.priority || 'medium',
    flowCount: item.flow_count || 0,
    environmentKey: item.environment_key || '',
    executionStrategy: item.execution_strategy || '',
    updatedAt: item.updated_at || '',
    runStatus: item.run_status || '',
    lastRunId: item.last_run_id || ''
  }
}

/** 计划详情：编辑页回显编排列表与通知配置 */
function toPlanDetail(item) {
  return {
    ...toPlan(item),
    flows: item.flows || [],
    notification: {
      channels: item.notification?.channels || [],
      recipients: item.notification?.recipients || ''
    }
  }
}

/** 计划列表 */
export async function queryPlans(projectId) {
  const data = await http.get(BASE(projectId))
  return data.map(toPlan)
}

/** 计划详情 */
export async function queryPlanDetail(projectId, planKey) {
  return toPlanDetail(
    await http.get(`${BASE(projectId)}/${encodeURIComponent(planKey)}`)
  )
}

/** 新增计划：ID 与目录由后端生成，其余字段留空 */
export async function createPlan(projectId, { name, description = '' }) {
  return toPlan(
    await http.post(BASE(projectId), {
      name: name.trim(),
      description: description.trim()
    })
  )
}

/**
 * 编辑计划：整体写回基础信息、执行范围、执行环境、执行策略与通知配置。
 * flows 为编排 UUID 列表，顺序即执行顺序。
 */
export async function updatePlan(
  projectId,
  planKey,
  {
    name,
    description = '',
    priority = 'medium',
    flows = [],
    environmentKey = '',
    executionStrategy = '',
    notification = { channels: [], recipients: '' }
  }
) {
  return toPlanDetail(
    await http.put(`${BASE(projectId)}/${encodeURIComponent(planKey)}`, {
      name: name.trim(),
      description: description.trim(),
      priority,
      flows,
      environment_key: environmentKey,
      execution_strategy: executionStrategy,
      notification: {
        channels: notification.channels || [],
        recipients: (notification.recipients || '').trim()
      }
    })
  )
}

/** 复制计划：新 ID，名称追加「-副本」，其余字段一并复制 */
export async function copyPlan(projectId, planKey) {
  return toPlan(await http.post(`${BASE(projectId)}/${encodeURIComponent(planKey)}/copy`))
}

/** 删除计划对应的目录与 meta.yaml */
export async function deletePlan(projectId, planKey) {
  await http.delete(`${BASE(projectId)}/${encodeURIComponent(planKey)}`)
}

/* ---------- 立即执行与执行记录 ---------- */

/** 启动执行器，返回运行 ID 与最终命令 */
export async function runPlan(projectId, planKey, { skillsDir, systemPrompt }) {
  const data = await http.post(`${BASE(projectId)}/${encodeURIComponent(planKey)}/run`, {
    skills_dir: skillsDir,
    system_prompt: systemPrompt
  })
  return {
    runId: data.run_id,
    status: data.status,
    startedAt: data.started_at,
    command: data.command || ''
  }
}

/** 轮询执行状态与增量日志，offset 为已消费的日志行数 */
export async function queryRun(projectId, planKey, runId, offset = 0) {
  const data = await http.get(
    `${BASE(projectId)}/${encodeURIComponent(planKey)}/run/${encodeURIComponent(runId)}`,
    { offset }
  )
  return {
    runId: data.run_id,
    status: data.status || '',
    exitCode: data.exit_code,
    startedAt: data.started_at || '',
    finishedAt: data.finished_at || '',
    logs: data.logs || [],
    nextOffset: data.next_offset || 0,
    record: data.record || null
  }
}

/** 当前计划的执行记录（含每个编排状态与运行日志） */
export async function queryPlanRuns(projectId, planKey) {
  const data = await http.get(`${BASE(projectId)}/${encodeURIComponent(planKey)}/runs`)
  return (data || []).map((item) => ({
    runId: item.runId || item.run_id || '',
    planId: item.planId || '',
    planName: item.planName || '',
    status: item.status || '',
    strategy: item.strategy || '',
    environmentKey: item.environmentKey || '',
    command: item.command || '',
    startedAt: item.startedAt || '',
    finishedAt: item.finishedAt || '',
    exitCode: item.exitCode,
    flows: item.flows || [],
    log: item.log || ''
  }))
}
