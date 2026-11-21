/**
 * 全局数据报表接口封装
 * 对应后端 /api/v1/projects/{projectId}/dashboard，
 * 数据来自当前项目工作空间：AI-测试用例、AI-自动化测试编排、AI-自动化测试计划、AI-自动化测试报告。
 */
import { http } from '@/core/http'

const BASE = (projectId) => `/projects/${projectId}/dashboard`

function toManual(data = {}) {
  return {
    total: data.total || 0,
    fileCount: data.file_count || 0,
    modules: (data.modules || []).map((item) => ({
      name: item.name || '未命名模块',
      count: item.count || 0
    })),
    priorities: (data.priorities || []).map((item) => ({
      name: item.name || '未标注',
      count: item.count || 0
    }))
  }
}

function toAutomation(data = {}) {
  return {
    flowCount: data.flow_count || 0,
    planCount: data.plan_count || 0,
    runCount: data.run_count || 0,
    caseCount: data.case_count || 0,
    passRate: data.pass_rate || 0,
    trend: (data.trend || []).map((item) => ({
      executedAt: item.executed_at || '',
      planId: item.plan_id || '',
      total: item.total || 0,
      passed: item.passed || 0,
      passRate: item.pass_rate || 0
    }))
  }
}

/** 报表中心总览：手工用例统计 + 自动化执行汇总 */
export async function queryDashboard(projectId) {
  const data = await http.get(BASE(projectId))
  return {
    generatedAt: data.generated_at || '',
    manual: toManual(data.manual),
    automation: toAutomation(data.automation)
  }
}
