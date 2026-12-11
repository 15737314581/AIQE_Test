<script setup>
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '@/modules/auth/store'
import { useProjectStore } from '@/modules/project/store'
import { useSettingsStore } from '@/stores/settings'
import DashboardChart from '../components/DashboardChart.vue'
import { queryDashboard } from '../services/dashboardService'

defineOptions({ name: 'WorkspaceDashboard' })

const router = useRouter()
const auth = useAuthStore()
const projectStore = useProjectStore()
const settings = useSettingsStore()

const projectId = computed(() => projectStore.state.current?.id ?? null)
const welcomeName = computed(
  () => auth.state.user?.nickname || auth.state.user?.username || '管理员'
)

const loading = ref(false)
const stats = ref(emptyStats())

function emptyStats() {
  return {
    manual: { total: 0, fileCount: 0, modules: [], priorities: [] },
    automation: {
      flowCount: 0,
      planCount: 0,
      runCount: 0,
      caseCount: 0,
      passRate: 0,
      trend: []
    }
  }
}

async function loadStats() {
  if (!projectId.value) {
    stats.value = emptyStats()
    return
  }
  loading.value = true
  try {
    const data = await queryDashboard(projectId.value)
    stats.value = { manual: data.manual, automation: data.automation }
  } catch (err) {
    stats.value = emptyStats()
    ElMessage.error(err.message || '报表数据加载失败')
  } finally {
    loading.value = false
  }
}

watch(projectId, loadStats, { immediate: true })

/* ---------- 常用功能 ---------- */

const quickEntries = [
  { title: '工作空间', desc: '浏览项目文件与预置目录', route: '/workspace', icon: 'Files' },
  {
    title: 'AI-自动化流程编排',
    desc: '编排动态函数与测试用例',
    route: '/workspace/automation-flow-linear',
    icon: 'Connection'
  },
  {
    title: 'AI-自动化测试计划',
    desc: '组织编排并一键执行',
    route: '/workspace/automation-plan',
    icon: 'Calendar'
  },
  {
    title: 'AI-自动化测试报告',
    desc: '查看执行结果与通过率',
    route: '/workspace/automation-report',
    icon: 'Document'
  }
]

function go(route) {
  router.push(route)
}

/* ---------- 数字卡片 ---------- */

function formatNumber(value) {
  return Number(value || 0).toLocaleString('zh-CN')
}

function percent(value) {
  return `${((value || 0) * 100).toFixed(1)}%`
}

const manualMetrics = computed(() => {
  const data = stats.value.manual
  const p0 = data.priorities.find((item) => item.name === 'P0')?.count || 0
  return [
    { label: '用例总数', value: formatNumber(data.total), icon: 'Document', tone: 'cyan' },
    { label: 'P0 高优先级', value: formatNumber(p0), icon: 'Star', tone: 'warn' },
    { label: '覆盖模块数', value: formatNumber(data.modules.length), icon: 'Folder', tone: 'lime' },
    {
      label: '用例文件数',
      value: formatNumber(data.fileCount),
      icon: 'DocumentCopy',
      tone: 'blue'
    }
  ]
})

const automationMetrics = computed(() => {
  const data = stats.value.automation
  return [
    { label: '编排文件', value: formatNumber(data.flowCount), icon: 'FolderOpened', tone: 'green' },
    { label: '测试计划', value: formatNumber(data.planCount), icon: 'Tickets', tone: 'purple' },
    { label: '累计执行次数', value: formatNumber(data.runCount), icon: 'Timer', tone: 'amber' },
    { label: '累计用例数', value: formatNumber(data.caseCount), icon: 'Document', tone: 'violet' },
    { label: '整体通过率', value: percent(data.passRate), icon: 'PieChart', tone: 'red' }
  ]
})

const hasManual = computed(() => stats.value.manual.total > 0)
const hasTrend = computed(() => stats.value.automation.trend.length > 0)

/* ---------- 图表配置 ---------- */

function cssVar(name, fallback) {
  const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim()
  return value || fallback
}

const chartTheme = computed(() => {
  // 主题切换后重新读取 CSS 变量
  settings.state.theme
  return {
    text: cssVar('--text-3', '#97b1c9'),
    textStrong: cssVar('--text', '#f5faff'),
    accent: cssVar('--accent', '#4ce7ff'),
    accent2: cssVar('--accent-2', '#b6f7ff'),
    accentSoft: cssVar('--accent-soft', 'rgba(76, 231, 255, 0.09)'),
    lime: cssVar('--lime', '#c8ff4d'),
    warn: cssVar('--warn', '#ffbf5c'),
    danger: cssVar('--danger', '#ff5f7a'),
    line: cssVar('--line', 'rgba(122, 196, 255, 0.1)'),
    lineStrong: cssVar('--line-strong', 'rgba(122, 200, 255, 0.24)'),
    surface: cssVar('--surface-2', '#0b1622'),
    font: cssVar('--mono', 'monospace')
  }
})

const tooltipStyle = computed(() => ({
  backgroundColor: chartTheme.value.surface,
  borderColor: chartTheme.value.lineStrong,
  textStyle: { color: chartTheme.value.textStrong, fontSize: 12 }
}))

const moduleChartOption = computed(() => {
  const theme = chartTheme.value
  const modules = stats.value.manual.modules
  return {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, ...tooltipStyle.value },
    grid: { left: 8, right: 18, top: 22, bottom: 6, containLabel: true },
    xAxis: {
      type: 'category',
      data: modules.map((item) => item.name),
      axisTick: { show: false },
      axisLine: { lineStyle: { color: theme.lineStrong } },
      axisLabel: {
        color: theme.text,
        fontSize: 11,
        interval: 0,
        rotate: modules.length > 6 ? 24 : 0
      }
    },
    yAxis: {
      type: 'value',
      minInterval: 1,
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: theme.text, fontSize: 11 },
      splitLine: { lineStyle: { color: theme.line, type: 'dashed' } }
    },
    series: [
      {
        name: '用例数',
        type: 'bar',
        barMaxWidth: 34,
        data: modules.map((item) => item.count),
        itemStyle: {
          borderRadius: [3, 3, 0, 0],
          color: {
            type: 'linear',
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: theme.accent },
              { offset: 1, color: theme.accentSoft }
            ]
          }
        },
        emphasis: { itemStyle: { color: theme.accent2 } }
      }
    ]
  }
})

const PRIORITY_COLORS = { P0: 'danger', P1: 'warn', P2: 'accent', P3: 'lime' }

const priorityChartOption = computed(() => {
  const theme = chartTheme.value
  const items = stats.value.manual.priorities.filter((item) => item.count > 0)
  const data = items.map((item) => {
    const tone = PRIORITY_COLORS[item.name]
    return {
      name: item.name,
      value: item.count,
      itemStyle: { color: tone ? theme[tone] : theme.text }
    }
  })
  return {
    tooltip: { trigger: 'item', ...tooltipStyle.value },
    legend: {
      bottom: 0,
      itemWidth: 8,
      itemHeight: 8,
      textStyle: { color: theme.text, fontSize: 11 }
    },
    series: [
      {
        name: '优先级',
        type: 'pie',
        radius: ['44%', '70%'],
        center: ['50%', '45%'],
        avoidLabelOverlap: true,
        label: {
          color: theme.textStrong,
          fontSize: 11,
          formatter: '{b} {c}'
        },
        labelLine: { lineStyle: { color: theme.lineStrong } },
        itemStyle: { borderColor: theme.surface, borderWidth: 2 },
        data
      }
    ]
  }
})

const trendChartOption = computed(() => {
  const theme = chartTheme.value
  const trend = stats.value.automation.trend
  return {
    tooltip: {
      trigger: 'axis',
      ...tooltipStyle.value,
      formatter: (params) => {
        const index = params?.[0]?.dataIndex ?? 0
        const item = trend[index]
        if (!item) return ''
        return [
          `<div style="font-family:${theme.font}">${item.executedAt}</div>`,
          `通过率：${percent(item.passRate)}`,
          `通过 / 总数：${item.passed} / ${item.total}`
        ].join('<br />')
      }
    },
    grid: { left: 8, right: 20, top: 24, bottom: 6, containLabel: true },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: trend.map((item) => item.executedAt.slice(5, 16)),
      axisTick: { show: false },
      axisLine: { lineStyle: { color: theme.lineStrong } },
      axisLabel: { color: theme.text, fontSize: 11, hideOverlap: true }
    },
    yAxis: {
      type: 'value',
      min: 0,
      max: 100,
      interval: 25,
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: theme.text, fontSize: 11, formatter: '{value}%' },
      splitLine: { lineStyle: { color: theme.line, type: 'dashed' } }
    },
    series: [
      {
        name: '通过率',
        type: 'line',
        smooth: true,
        symbol: 'circle',
        symbolSize: 7,
        data: trend.map((item) => Number(((item.passRate || 0) * 100).toFixed(1))),
        lineStyle: { color: theme.accent, width: 2 },
        itemStyle: { color: theme.accent, borderColor: theme.surface, borderWidth: 2 },
        areaStyle: {
          color: {
            type: 'linear',
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: theme.accentSoft },
              { offset: 1, color: 'rgba(0, 0, 0, 0)' }
            ]
          }
        }
      }
    ]
  }
})
</script>

<template>
  <div class="page dashboard-page" v-loading="loading">
    <section class="welcome">
      <h1>欢迎回来，{{ welcomeName }}</h1>
      <p>
        这是 {{ settings.state.platformName }} 演示版本（Vue 3 + Element Plus），今天也要元气满满地写测试哦～
      </p>
    </section>

    <!-- 常用功能 -->
    <section class="panel">
      <div class="panel__head">
        <h3>常用功能</h3>
        <span class="panel__hint mono">QUICK ACCESS</span>
      </div>
      <div class="panel__body">
        <div class="quick-grid">
          <button
            v-for="entry in quickEntries"
            :key="entry.route"
            class="quick-card"
            type="button"
            @click="go(entry.route)"
          >
            <span class="quick-card__icon">
              <el-icon :size="20"><component :is="entry.icon" /></el-icon>
            </span>
            <strong>{{ entry.title }}</strong>
            <span>{{ entry.desc }}</span>
          </button>
        </div>
      </div>
    </section>

    <div v-if="!projectId" class="panel">
      <div class="empty">
        <span class="empty__icon">
          <el-icon :size="20"><DataAnalysis /></el-icon>
        </span>
        <strong>NO PROJECT</strong>
        <span>请先在项目中心选择当前项目，报表将按项目工作空间自动统计。</span>
        <el-button type="primary" size="small" @click="$router.push('/project/center')">
          前往项目中心
        </el-button>
      </div>
    </div>

    <template v-else>
      <!-- 块 C：手工测试统计 -->
      <section class="panel">
        <div class="panel__head">
          <h3>手工测试统计</h3>
          <div class="panel__head-right">
            <span class="panel__hint mono">AI-测试用例</span>
            <el-button text size="small" :disabled="loading" @click="loadStats">
              <el-icon><Refresh /></el-icon>
              刷新
            </el-button>
          </div>
        </div>
        <div class="panel__body">
          <div class="metric-row metric-row--manual">
            <article
              v-for="item in manualMetrics"
              :key="item.label"
              class="metric"
              :class="`metric--${item.tone}`"
            >
              <span class="metric__icon">
                <el-icon :size="20"><component :is="item.icon" /></el-icon>
              </span>
              <div class="metric__meta">
                <strong>{{ item.value }}</strong>
                <span>{{ item.label }}</span>
              </div>
            </article>
          </div>

          <div v-if="hasManual" class="chart-grid">
            <div class="chart-card">
              <div class="chart-card__head">
                <h4>按模块分布</h4>
                <span class="mono">{{ stats.manual.modules.length }} 个模块</span>
              </div>
              <DashboardChart :option="moduleChartOption" height="280px" />
            </div>
            <div class="chart-card">
              <div class="chart-card__head">
                <h4>按优先级分布</h4>
                <span class="mono">P0 / P1 / P2</span>
              </div>
              <DashboardChart :option="priorityChartOption" height="280px" />
            </div>
          </div>
          <div v-else class="chart-empty">
            <el-icon :size="18"><Document /></el-icon>
            AI-测试用例 目录下暂无可统计的用例文件
          </div>
        </div>
      </section>

      <!-- 块 D：自动化测试统计 -->
      <section class="panel">
        <div class="panel__head">
          <h3>自动化测试统计</h3>
          <div class="panel__head-right">
            <span class="panel__hint mono">FLOW / PLAN / REPORT</span>
            <el-button text size="small" :disabled="loading" @click="loadStats">
              <el-icon><Refresh /></el-icon>
              刷新
            </el-button>
          </div>
        </div>
        <div class="panel__body">
          <div class="metric-row">
            <article
              v-for="item in automationMetrics"
              :key="item.label"
              class="metric"
              :class="`metric--${item.tone}`"
            >
              <span class="metric__icon">
                <el-icon :size="20"><component :is="item.icon" /></el-icon>
              </span>
              <div class="metric__meta">
                <strong>{{ item.value }}</strong>
                <span>{{ item.label }}</span>
              </div>
            </article>
          </div>

          <div v-if="hasTrend" class="chart-card chart-card--full">
            <div class="chart-card__head">
              <h4>最近 {{ stats.automation.trend.length }} 次执行通过率</h4>
              <span class="mono">PASS RATE %</span>
            </div>
            <DashboardChart :option="trendChartOption" height="300px" />
          </div>
          <div v-else class="chart-empty">
            <el-icon :size="18"><DataLine /></el-icon>
            AI-自动化测试报告 目录下暂无执行记录
          </div>
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.dashboard-page {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.welcome {
  display: flex;
  flex-wrap: nowrap;
  align-items: baseline;
  gap: 14px;
}

.welcome h1 {
  flex: none;
  margin: 0;
  white-space: nowrap;
}

.welcome p {
  flex: 1;
  min-width: 0;
  margin: 0;
  overflow: hidden;
  color: var(--text-2);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.welcome p::before {
  content: '｜';
  margin-right: 12px;
  color: var(--line-strong);
}

.panel__head-right {
  display: flex;
  align-items: center;
  gap: 10px;
}

.panel__hint {
  color: var(--text-3);
  font-size: 11px;
  letter-spacing: 0.08em;
}

.panel__body {
  padding: 16px;
}

.quick-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}

.quick-card {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 6px;
  padding: 14px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface-2);
  color: var(--text-2);
  font-family: inherit;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s;
}

.quick-card:hover {
  border-color: var(--accent-line);
  background: var(--accent-soft);
}

.quick-card__icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  border: 1px solid var(--accent-line);
  border-radius: var(--radius-sm);
  background: var(--accent-soft);
  color: var(--accent);
}

.quick-card strong {
  color: var(--text);
  font-size: 13.5px;
  font-weight: 600;
}

.quick-card span:last-child {
  color: var(--text-3);
  font-size: 12px;
}

.metric-row {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 12px;
}

.metric-row--manual {
  grid-template-columns: repeat(4, minmax(0, 1fr));
}

.metric {
  position: relative;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface-2);
  transition: transform 0.2s var(--ease);
}

/* 顶部渐变高亮边框（参考系统样式） */
.metric::before {
  content: "";
  position: absolute;
  top: 0;
  right: 5px;
  left: 5px;
  height: 1px;
  border-radius: 1px;
  pointer-events: none;
  background: linear-gradient(
    90deg,
    rgba(255, 255, 255, 0.04),
    rgba(255, 255, 255, 0.46) 50%,
    rgba(255, 255, 255, 0.04)
  );
  box-shadow: 0 -1px 5px rgba(255, 255, 255, 0.14);
}

html[data-mode="light"] .metric::before {
  background: linear-gradient(
    90deg,
    rgba(23, 58, 92, 0.05),
    rgba(23, 58, 92, 0.4) 50%,
    rgba(23, 58, 92, 0.05)
  );
  box-shadow: 0 -1px 5px rgba(23, 58, 92, 0.12);
}

/* 光标悬停时卡片微微抬高 */
.metric:hover {
  transform: translateY(-3px);
}

.metric__icon {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  width: 38px;
  height: 38px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  background: rgba(122, 196, 255, 0.07);
  color: var(--text-2);
}

.metric__meta {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.metric__meta strong {
  color: var(--text);
  font-family: var(--mono);
  font-size: 24px;
  font-weight: 600;
  line-height: 1.2;
}

.metric__meta span {
  color: var(--text-3);
  font-size: 12px;
}

.metric--cyan .metric__icon {
  border-color: var(--accent-line);
  background: var(--accent-soft);
  color: var(--accent);
}

.metric--cyan .metric__meta strong {
  background: linear-gradient(90deg, var(--accent-2), var(--accent));
  -webkit-background-clip: text;
  background-clip: text;
  -webkit-text-fill-color: transparent;
}

.metric--blue .metric__icon {
  color: var(--accent-2);
}

.metric--warn .metric__icon {
  border-color: rgba(255, 191, 92, 0.32);
  background: rgba(255, 191, 92, 0.08);
  color: var(--warn);
}

.metric--warn .metric__meta strong {
  color: var(--warn);
}

.metric--green .metric__icon {
  border-color: rgba(34, 197, 94, 0.36);
  background: rgba(34, 197, 94, 0.1);
  color: #22c55e;
}

.metric--purple .metric__icon {
  border-color: rgba(168, 85, 247, 0.36);
  background: rgba(168, 85, 247, 0.1);
  color: #a855f7;
}

.metric--amber .metric__icon {
  border-color: rgba(245, 158, 11, 0.36);
  background: rgba(245, 158, 11, 0.1);
  color: #f59e0b;
}

.metric--violet .metric__icon {
  border-color: rgba(139, 92, 246, 0.36);
  background: rgba(139, 92, 246, 0.1);
  color: #8b5cf6;
}

.metric--red .metric__icon {
  border-color: rgba(239, 68, 68, 0.36);
  background: rgba(239, 68, 68, 0.1);
  color: #ef4444;
}

.metric--lime .metric__icon {
  border-color: var(--lime-line);
  background: var(--lime-soft);
  color: var(--lime);
}

.metric--lime .metric__meta strong {
  color: var(--lime);
}

.chart-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  margin-top: 14px;
}

.chart-card {
  padding: 12px 12px 6px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface-2);
}

.chart-card--full {
  margin-top: 14px;
}

.chart-card__head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  padding: 2px 4px 8px;
}

.chart-card__head h4 {
  margin: 0;
  color: var(--text);
  font-size: 13.5px;
  font-weight: 600;
}

.chart-card__head span {
  color: var(--text-3);
  font-size: 11px;
}

.chart-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  min-height: 140px;
  color: var(--text-3);
  font-size: 13px;
}

@media (max-width: 1180px) {
  .quick-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .metric-row {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 720px) {
  .welcome {
    flex-wrap: wrap;
    gap: 4px 0;
  }

  .welcome p {
    white-space: normal;
  }
}

@media (max-width: 860px) {
  .chart-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .metric-row {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
