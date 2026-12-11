import { reactive } from 'vue'
import { read, write } from '@/core/storage'

/**
 * 右侧 AI 对话坞状态
 *
 * 默认展开，折叠状态落盘；由主布局挂载，业务页面不重复渲染。
 */
const state = reactive({
  open: read('chatDock:open', true)
})

function toggle() {
  state.open = !state.open
  write('chatDock:open', state.open)
}

function close() {
  state.open = false
  write('chatDock:open', false)
}

export function useChatDockStore() {
  return { state, toggle, close }
}
