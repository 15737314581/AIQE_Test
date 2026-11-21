/**
 * AI 自动化测试报告接口封装
 * 对应后端 /api/v1/projects/{projectId}/automation-reports，
 * 数据来自工作空间 AI-自动化测试报告/<计划ID>/<时间戳>/allure-results。
 */
import { http } from '@/core/http'

const BASE = (projectId) => `/projects/${projectId}/automation-reports`

/** 计划目录名形如 plan-web-20260918-111100-用户登录全流程，取尾部可读名称 */
const PLAN_DIR_PREFIX = /^plan(?:-[a-z]+)?-\d{8}-\d{6}-/i

function planTitle(planId) {
  return String(planId || '').replace(PLAN_DIR_PREFIX, '') || planId
}

/** 后端字段 snake_case → 前端 camelCase */
function toSummary(item) {
  return {
    planId: item.plan_id,
    title: planTitle(item.plan_id),
    runCount: item.run_count || 0,
    totalCases: item.total_cases || 0,
    passedCases: item.passed_cases || 0,
    failedCases: item.failed_cases || 0,
    skippedCases: item.skipped_cases || 0,
    passRate: item.pass_rate || 0,
    failRate: item.fail_rate || 0
  }
}

function toRun(item) {
  return {
    reportId: item.report_id,
    executedAt: item.executed_at || '',
    total: item.total || 0,
    passed: item.passed || 0,
    failed: item.failed || 0,
    skipped: item.skipped || 0,
    durationMs: item.duration_ms || 0,
    durationText: item.duration_text || '—'
  }
}

/** 报告目录下的计划汇总列表 */
export async function queryReportPlans(projectId) {
  const data = await http.get(BASE(projectId))
  return (data || []).map(toSummary)
}

/** 单个计划的汇总与每次执行明细 */
export async function queryPlanReport(projectId, planId) {
  const data = await http.get(`${BASE(projectId)}/${encodeURIComponent(planId)}`)
  return {
    summary: toSummary(data),
    runs: (data.runs || []).map(toRun)
  }
}

function toAttachment(item) {
  return {
    name: item.name || '附件',
    type: item.type || '',
    kind: item.kind || 'empty',
    html: item.html || '',
    code: item.code || '',
    dataUri: item.data_uri || ''
  }
}

function toStep(item) {
  return {
    name: item.name || '',
    statusLabel: item.status_label || '',
    statusClass: item.status_class || 'skip',
    durationText: item.duration_text || '—',
    attachments: (item.attachments || []).map(toAttachment),
    steps: (item.steps || []).map(toStep)
  }
}

function toCase(item) {
  return {
    name: item.name || '',
    status: item.status || '',
    statusLabel: item.status_label || '',
    statusClass: item.status_class || 'skip',
    suite: item.suite || '',
    durationText: item.duration_text || '—',
    descriptionHtml: item.description_html || '',
    message: item.message || '',
    trace: item.trace || '',
    steps: (item.steps || []).map(toStep),
    attachments: (item.attachments || []).map(toAttachment)
  }
}

/** 单次执行的完整详情（用例、步骤、附件、环境），用于系统内弹窗 */
export async function queryReportDetail(projectId, planId, reportId) {
  const data = await http.get(
    `${BASE(projectId)}/${encodeURIComponent(planId)}/${encodeURIComponent(reportId)}/detail`
  )
  return {
    planId: data.plan_id,
    reportId: data.report_id,
    executedAt: data.executed_at || '',
    durationText: data.duration_text || '—',
    stats: {
      total: data.stats?.total || 0,
      passed: data.stats?.passed || 0,
      failed: data.stats?.failed || 0,
      skipped: data.stats?.skipped || 0
    },
    environment: data.environment || [],
    containers: (data.containers || []).map((item) => ({
      title: item.title,
      steps: (item.steps || []).map(toStep)
    })),
    cases: (data.cases || []).map(toCase)
  }
}

/** 单次执行目录打包下载 */
export async function downloadReport(projectId, planId, reportId) {
  return http.download(
    `${BASE(projectId)}/${encodeURIComponent(planId)}/${encodeURIComponent(reportId)}/download`
  )
}

/** 删除单次执行目录 */
export async function deleteReport(projectId, planId, reportId) {
  await http.delete(
    `${BASE(projectId)}/${encodeURIComponent(planId)}/${encodeURIComponent(reportId)}`
  )
}
