import { reactive } from 'vue'
import { read, write } from '@/core/storage'

/** 平台基础配置默认值 */
const DEFAULTS = {
  platformName: 'AIQE 测试管理平台',
  theme: 'deep',
  pageSize: 10,
  notifyNew: true,
  notifyEmail: false
}

export const THEME_OPTIONS = [
  { value: 'deep', label: '深色（蓝白科技）' },
  { value: 'purple', label: '深紫色（蓝白科技）' },
  { value: 'violet', label: '深色（极光紫）' },
  { value: 'light', label: '浅色（日光）' }
]

export const PAGE_SIZE_OPTIONS = [
  { value: 10, label: '10 条/页' },
  { value: 20, label: '20 条/页' },
  { value: 50, label: '50 条/页' }
]

const state = reactive({ ...DEFAULTS, ...read('settings', {}) })

/** 主题写到 html 上：theme 控制配色，mode 控制明暗基底 */
function applyTheme() {
  const light = state.theme === 'light'
  document.documentElement.dataset.theme = state.theme
  document.documentElement.dataset.mode = light ? 'light' : 'dark'
  document.documentElement.classList.toggle('dark', !light)
}

/** 保存配置：同时落盘并立即生效 */
function save(patch) {
  Object.assign(state, patch)
  write('settings', { ...state })
  applyTheme()
}

/** 应用启动时调用一次 */
function initSettings() {
  applyTheme()
}

export function useSettingsStore() {
  return { state, save, initSettings }
}
