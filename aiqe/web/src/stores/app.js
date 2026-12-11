import { reactive } from 'vue'
import { read, write } from '@/core/storage'

/** 全局界面状态：侧栏折叠、移动端抽屉 */
const state = reactive({
  collapsed: read('ui:collapsed', false),
  mobileOpen: false
})

function toggleSidebar() {
  state.collapsed = !state.collapsed
  write('ui:collapsed', state.collapsed)
}

function openMobile() {
  state.mobileOpen = true
}

function closeMobile() {
  state.mobileOpen = false
}

export function useAppStore() {
  return { state, toggleSidebar, openMobile, closeMobile }
}
