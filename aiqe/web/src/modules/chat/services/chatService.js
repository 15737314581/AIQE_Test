/**
 * 对话接口封装
 *
 * 后端以 SSE 返回：event 为 delta / status / error / done，data 为 JSON；
 * 另有无 data 的「: ping」注释帧用于保活，解析时自动忽略。
 */
import { http } from '@/core/http'

/** 解析单个 SSE 事件块，返回 { event, data } */
function parseBlock(block) {
  let event = 'message'
  const dataLines = []
  for (const line of block.split('\n')) {
    if (line.startsWith('event:')) event = line.slice(6).trim()
    else if (line.startsWith('data:')) dataLines.push(line.slice(5).trimStart())
  }
  if (!dataLines.length) return null
  try {
    return { event, data: JSON.parse(dataLines.join('\n')) }
  } catch {
    return null
  }
}

/**
 * 流式对话：收到增量文本即回调
 *
 * @param {{ message: string, sessionId?: string, projectId?: number|null, workspace?: string, modelId?: number|null, agentId?: number|null }} params
 *   用户输入 + 会话标识（相同标识共享上下文）+ 项目/工作区上下文 + 所选模型与智能体
 * @param {(delta: string) => void} onDelta 增量文本回调
 * @param {{ signal?: AbortSignal, onStatus?: (status: { phase: string, tool?: string, text: string }) => void }} options
 *   signal 可中断本次流式请求；onStatus 接收思考 / 工具调用的阶段提示
 * @returns {Promise<void>} 流结束（含 done 事件或连接关闭）后 resolve；被中断时抛出 AbortError
 */
export async function streamChat(
  { message, sessionId, projectId, workspace, modelId, agentId },
  onDelta,
  { signal, onStatus } = {}
) {
  const response = await http.postStream(
    '/chat/stream',
    {
      message,
      session_id: sessionId || undefined,
      project_id: projectId || undefined,
      workspace: workspace || undefined,
      model_id: modelId || undefined,
      agent_id: agentId || undefined
    },
    { signal }
  )
  if (!response.body) throw new Error('当前浏览器不支持流式响应')

  const reader = response.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''

  const handleBlock = (block) => {
    const parsed = parseBlock(block)
    if (!parsed) return false
    if (parsed.event === 'delta' && parsed.data.delta) onDelta(parsed.data.delta)
    if (parsed.event === 'status') onStatus?.(parsed.data)
    if (parsed.event === 'error') throw new Error(parsed.data.message || '模型调用失败')
    return parsed.event === 'done'
  }

  try {
    let finished = false
    while (!finished) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })

      // SSE 以空行分隔事件，最后一段可能不完整，留在缓冲区
      const blocks = buffer.split('\n\n')
      buffer = blocks.pop() ?? ''
      for (const block of blocks) {
        if (handleBlock(block)) {
          finished = true
          break
        }
      }
    }
    if (!finished && buffer.trim()) handleBlock(buffer)
  } finally {
    reader.releaseLock()
  }
}
