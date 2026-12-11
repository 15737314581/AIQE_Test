/**
 * 智能体会话接口封装
 *
 * 会话创建时即确定 agent_id 与 cwd（智能体工作空间），后续对话复用该会话记录。
 */
import { http } from '@/core/http'

function mapSession(item) {
  return {
    id: item.id,
    agentId: item.agent_id ?? null,
    agentName: item.agent_name ?? '',
    projectId: item.project_id ?? null,
    sessionType: item.session_type ?? '',
    title: item.title ?? '',
    firstMessage: item.first_message ?? '',
    acpSessionId: item.acp_session_id ?? '',
    cwd: item.cwd ?? '',
    status: item.status ?? '',
    stopReason: item.stop_reason ?? '',
    cancelledAt: item.cancelled_at ?? '',
    createdAt: item.created_at ?? '',
    updatedAt: item.updated_at ?? ''
  }
}

/** 会话列表：按项目 / 智能体过滤，创建时间倒序 */
export async function listSessions({ projectId, agentId, limit = 100 } = {}) {
  const data = await http.get('/agent-sessions', {
    project_id: projectId,
    agent_id: agentId,
    limit
  })
  return {
    total: data?.total ?? 0,
    items: (data?.items ?? []).map(mapSession)
  }
}

/** 新建会话：传 agent_id 时会话 cwd 指向该智能体工作空间 */
export async function createSession({
  projectId,
  agentId,
  sessionType = 'WEB界面分析',
  title = '新会话'
} = {}) {
  return mapSession(
    await http.post('/agent-sessions', {
      project_id: projectId ?? null,
      agent_id: agentId ?? null,
      session_type: sessionType,
      title
    })
  )
}

export async function getSession(sessionId) {
  return mapSession(await http.get(`/agent-sessions/${sessionId}`))
}

/** 会话历史消息：仅用户与助手文本，用于恢复会话时回显 */
export async function getSessionMessages(sessionId, { limit = 200 } = {}) {
  const data = await http.get(`/agent-sessions/${sessionId}/messages`, { limit })
  return {
    total: data?.total ?? 0,
    items: (data?.items ?? []).map((item) => ({
      role: item.role,
      content: item.content ?? '',
      createdAt: item.created_at ?? ''
    }))
  }
}

/** 停止会话：状态置 stopped，后续对话接口返回 409 */
export async function stopSession(sessionId, reason = '') {
  return mapSession(await http.post(`/agent-sessions/${sessionId}/stop`, { reason }))
}
