import { computed, reactive } from 'vue'

/** 固定页签：仪表盘常驻，不可关闭 */
const HOME_TAB = {
  path: '/workspace/dashboard',
  title: '仪表盘',
  name: 'WorkspaceDashboard',
  icon: 'Odometer',
  affix: true
}

const state = reactive({
  tabs: [{ ...HOME_TAB }],
  active: HOME_TAB.path
})

/** 路由变化时同步页签：同一路径只保留一个 */
function addTab(route) {
  if (!route.meta?.title || route.meta.public) return
  const path = route.fullPath
  if (!state.tabs.some((tab) => tab.path === path)) {
    state.tabs.push({
      path,
      title: route.meta.title,
      name: route.name,
      icon: route.meta.icon,
      affix: !!route.meta.affix
    })
  }
  state.active = path
}

function setActive(path) {
  state.active = path
}

/** 关闭页签，返回需要跳转的路径（无需跳转时返回 null） */
function closeTab(path) {
  const index = state.tabs.findIndex((tab) => tab.path === path)
  if (index < 0) return null

  const tab = state.tabs[index]
  if (tab.affix) return null

  state.tabs.splice(index, 1)
  if (state.active !== path) return null

  const next = state.tabs[index] ?? state.tabs[index - 1] ?? state.tabs[0]
  state.active = next?.path ?? '/workspace/dashboard'
  return state.active
}

/** keep-alive 缓存名单：只缓存当前打开的页签 */
const cachedNames = computed(() => [...new Set(state.tabs.map((tab) => tab.name).filter(Boolean))])

function resetTabs() {
  state.tabs = [{ ...HOME_TAB }]
  state.active = HOME_TAB.path
}

export function useTabsStore() {
  return { state, cachedNames, addTab, setActive, closeTab, resetTabs }
}
