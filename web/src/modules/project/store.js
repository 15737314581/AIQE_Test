import { reactive } from 'vue'
import { read, remove, write } from '@/core/storage'
import { queryProjects } from './services/projectService'

/**
 * 项目状态（模块内共享单例）
 *
 * - projects：启用中的项目列表，供项目中心与顶栏切换下拉共用
 * - current：当前项目，落盘 localStorage，刷新后保持上次选择
 * 后端没有「切换当前项目」接口，当前项目属于前端会话状态。
 * 初始化统一由主布局调用 init()，业务组件不直接读 localStorage。
 */
const state = reactive({
  projects: [],
  loaded: false,
  current: null
})

function setCurrent(project) {
  state.current = project
  write('currentProject', project)
}

function clearCurrent() {
  state.current = null
  remove('currentProject')
}

/** 当前项目不在列表（被删除或停用）时回退到默认项目 */
function syncCurrent(list) {
  const matched = list.find((item) => item.id === state.current?.id)
  if (matched) {
    setCurrent(matched)
    return
  }
  const fallback = list.find((item) => item.isDefault) ?? null
  if (fallback) setCurrent(fallback)
  else clearCurrent()
}

/**
 * 加载项目列表；force=true 时强制刷新（新建/编辑/删除后调用）
 * 加载成功后同步当前项目，供顶栏下拉与工作空间页直接使用
 */
async function loadProjects({ force = false } = {}) {
  if (state.loaded && !force) return state.projects

  const list = await queryProjects()
  state.projects = list
  state.loaded = true
  syncCurrent(list)
  return list
}

/** 主布局初始化：恢复上次选择，失效时回退默认项目 */
async function init() {
  state.current = read('currentProject', null)
  return loadProjects()
}

export function useProjectStore() {
  return { state, init, loadProjects, setCurrent, clearCurrent }
}
