/**
 * ECharts 轻量加载器：按需从 CDN 引入，不新增 npm 依赖。
 * 全部 CDN 均失败时抛错，由图表组件降级展示提示。
 */
const SOURCES = [
  'https://cdn.jsdelivr.net/npm/echarts@5.5.1/dist/echarts.min.js',
  'https://unpkg.com/echarts@5.5.1/dist/echarts.min.js'
]

const SCRIPT_TIMEOUT = 12000

let loading = null

function loadScript(src) {
  return new Promise((resolve, reject) => {
    const script = document.createElement('script')
    script.src = src
    script.async = true

    let settled = false
    const finish = (error) => {
      if (settled) return
      settled = true
      window.clearTimeout(timer)
      if (error) reject(error)
      else resolve(window.echarts)
    }

    const timer = window.setTimeout(() => {
      script.remove()
      finish(new Error('图表库加载超时'))
    }, SCRIPT_TIMEOUT)

    script.onload = () => (window.echarts ? finish() : finish(new Error('图表库未就绪')))
    script.onerror = () => {
      script.remove()
      finish(new Error('图表库加载失败'))
    }
    document.head.appendChild(script)
  })
}

async function loadFrom(index) {
  if (window.echarts) return window.echarts
  if (index >= SOURCES.length) throw new Error('图表库加载失败，请检查网络')
  try {
    return await loadScript(SOURCES[index])
  } catch {
    return loadFrom(index + 1)
  }
}

export function loadECharts() {
  if (window.echarts) return Promise.resolve(window.echarts)
  if (!loading) {
    loading = loadFrom(0).catch((err) => {
      loading = null
      throw err
    })
  }
  return loading
}
