/**
 * 项目中心接口封装：对应后端 /api/v1/projects
 */
import { http } from '@/core/http'

/** 后端字段 snake_case → 前端 camelCase */
function toProject(project) {
  return {
    id: project.id,
    name: project.name,
    description: project.description,
    workspacePath: project.workspace_path,
    isActive: project.is_active,
    isDefault: project.is_default,
    createdAt: project.created_at,
    updatedAt: project.updated_at
  }
}

/** 前端字段 camelCase → 后端字段 snake_case */
function toPayload({ name, workspacePath = '', description = '' }) {
  return {
    name,
    workspace_path: workspacePath,
    description
  }
}

/** 项目列表（后端只返回启用状态的项目） */
export async function queryProjects() {
  const data = await http.get('/projects')
  return data.map(toProject)
}

export async function getProject(id) {
  return toProject(await http.get(`/projects/${id}`))
}

export async function createProject(payload) {
  return toProject(await http.post('/projects', toPayload(payload)))
}

export async function updateProject(id, payload) {
  return toProject(await http.put(`/projects/${id}`, toPayload(payload)))
}

export async function deleteProject(id) {
  await http.delete(`/projects/${id}`)
}

/**
 * 手工用例同步到自动化用例：
 * 后端按用例类型 / 平台写入 AI-自动化测试用例 目录并覆盖更新索引
 */
export async function syncManualCase(projectId, payload) {
  const data = await http.post(`/projects/${projectId}/test-cases/sync`, {
    source_path: payload.sourcePath,
    case_type: payload.caseType,
    case_title: payload.caseTitle,
    case_id: payload.caseId || '',
    case_priority: payload.casePriority || '',
    case_precondition: payload.casePrecondition || '',
    platform: payload.platform || '',
    steps: payload.steps || [],
    expected: payload.expected || [],
    // 仅接口用例携带请求信息，UI 用例不传该字段
    ...(payload.request ? { request: payload.request } : {})
  })
  return {
    caseId: data.case_id,
    caseType: data.case_type,
    casePath: data.case_path,
    targetDir: data.target_dir,
    updated: data.updated
  }
}

/** 后端目录节点 snake_case → camelCase */
function toDirNode(node) {
  return {
    name: node.name,
    path: node.path,
    children: (node.children || []).map(toDirNode)
  }
}

/** 扫描项目工作空间的一、二级目录 */
export async function scanWorkspace(projectId) {
  const data = await http.get(`/projects/${projectId}/workspace`)
  return {
    projectId: data.project_id,
    workspacePath: data.workspace_path,
    workspaceRoot: data.workspace_root,
    directories: data.directories.map(toDirNode)
  }
}
