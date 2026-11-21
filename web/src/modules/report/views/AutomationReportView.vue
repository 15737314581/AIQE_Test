<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import PageHeader from '@/components/PageHeader.vue'
import ReportDetailDialog from '../components/ReportDetailDialog.vue'
import { useProjectStore } from '@/modules/project/store'
import {
  deleteReport,
  downloadReport,
  queryPlanReport,
  queryReportPlans
} from '../services/reportService'

defineOptions({ name: 'AutomationReport' })

const projectStore = useProjectStore()

/** 报告按项目隔离，切换项目后重新扫描 */
const projectId = computed(() => projectStore.state.current?.id ?? null)
const projectName = computed(() => projectStore.state.current?.name ?? '')
const subtitle = computed(() =>
  projectName.value
    ? `当前项目「${projectName.value}」；读取工作空间 AI-自动化测试报告/<计划ID>/<时间戳>/allure-results 下的 allure 结果。`
    : '每个项目独立维护自动化测试报告，请先在项目中心选择项目。'
)

const loading = ref(false)
const detailLoading = ref(false)
const plans = ref([])
const activePlanId = ref('')
const summary = ref(emptySummary())
const runs = ref([])
const detailVisible = ref(false)
const activeRun = ref(null)

function emptySummary() {
  return {
    planId: '',
    runCount: 0,
    totalCases: 0,
    passedCases: 0,
    failedCases: 0,
    skippedCases: 0,
    passRate: 0,
    failRate: 0
  }
}

function percent(value) {
  return `${((value || 0) * 100).toFixed(1)}%`
}

/** 拉取计划汇总列表，保持当前选中的计划 */
async function loadPlans() {
  if (!projectId.value) {
    plans.value = []
    activePlanId.value = ''
    summary.value = emptySummary()
    runs.value = []
    return
  }
  loading.value = true
  try {
    plans.value = await queryReportPlans(projectId.value)
    const stillExists = plans.value.some((item) => item.planId === activePlanId.value)
    if (!stillExists) activePlanId.value = plans.value[0]?.planId ?? ''
    if (activePlanId.value) await loadDetail(activePlanId.value)
    else {
      summary.value = emptySummary()
      runs.value = []
    }
  } catch (err) {
    ElMessage.error(err.message || '报告列表加载失败')
  } finally {
    loading.value = false
  }
}

async function loadDetail(planId) {
  if (!projectId.value || !planId) return
  detailLoading.value = true
  try {
    const data = await queryPlanReport(projectId.value, planId)
    summary.value = data.summary
    runs.value = data.runs
  } catch (err) {
    summary.value = emptySummary()
    runs.value = []
    ElMessage.error(err.message || '报告明细加载失败')
  } finally {
    detailLoading.value = false
  }
}

function selectPlan(planId) {
  if (planId === activePlanId.value) return
  activePlanId.value = planId
  loadDetail(planId)
}

watch(projectId, () => {
  activePlanId.value = ''
  loadPlans()
})

onMounted(loadPlans)

/** 查看：系统内弹窗展示报告详情 */
function handleView(run) {
  activeRun.value = run
  detailVisible.value = true
}

/** 下载：时间戳目录打包成 zip */
async function handleDownload(run) {
  try {
    const { blob, filename } = await downloadReport(
      projectId.value,
      activePlanId.value,
      run.reportId
    )
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = filename || `${run.reportId}.zip`
    document.body.appendChild(link)
    link.click()
    link.remove()
    URL.revokeObjectURL(url)
  } catch (err) {
    ElMessage.error(err.message || '报告下载失败')
  }
}

/** 删除：二次确认后移除时间戳目录 */
async function handleDelete(run) {
  try {
    await ElMessageBox.confirm(
      `确认删除报告「${run.reportId}」？将删除该时间戳目录中的 allure 结果，且不可恢复。`,
      '删除报告',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' }
    )
  } catch {
    return
  }

  try {
    await deleteReport(projectId.value, activePlanId.value, run.reportId)
    ElMessage.success('报告已删除')
    await loadPlans()
  } catch (err) {
    ElMessage.error(err.message || '报告删除失败')
  }
}
</script>

<template>
  <div class="page">
    <PageHeader title="AI 自动化测试报告" :subtitle="subtitle">
      <el-button :disabled="!projectId" :loading="loading" @click="loadPlans">
        <el-icon><Refresh /></el-icon>
        刷新
      </el-button>
    </PageHeader>

    <div v-if="!projectId" class="panel">
      <div class="empty">
        <span class="empty__icon">
          <el-icon :size="20"><Document /></el-icon>
        </span>
        <strong>NO PROJECT</strong>
        <span>请先在项目中心选择当前项目，再查看 AI 自动化测试报告。</span>
      </div>
    </div>

    <div v-else class="report-layout">
      <aside class="panel report-side">
        <div class="panel__head">
          <h3>测试计划</h3>
          <span class="mono report-side__count">{{ plans.length }}</span>
        </div>
        <div class="report-side__list">
          <button
            v-for="plan in plans"
            :key="plan.planId"
            type="button"
            class="plan-item"
            :class="{ 'is-active': plan.planId === activePlanId }"
            @click="selectPlan(plan.planId)"
          >
            <span class="plan-item__head">
              <span class="plan-item__name" :title="plan.planId">{{ plan.title }}</span>
              <span class="plan-item__count">{{ plan.runCount }} 次</span>
            </span>
            <span class="plan-item__id mono" :title="plan.planId">{{ plan.planId }}</span>
          </button>

          <div v-if="!plans.length && !loading" class="empty empty--compact">
            <span class="empty__icon">
              <el-icon :size="18"><Document /></el-icon>
            </span>
            <strong>NO REPORT</strong>
            <span>工作空间暂无测试报告，执行测试计划后自动生成。</span>
          </div>
        </div>
      </aside>

      <section class="report-main">
        <div class="stats report-stats">
          <div class="stat">
            <span class="stat__label">执行次数</span>
            <span class="stat__value">
              {{ summary.runCount }}<small>次</small>
            </span>
          </div>
          <div class="stat">
            <span class="stat__label">通过率</span>
            <span class="stat__value">
              {{ percent(summary.passRate) }}
              <small>{{ summary.passedCases }} / {{ summary.totalCases }} 个用例</small>
            </span>
          </div>
          <div class="stat">
            <span class="stat__label">失败率</span>
            <span class="stat__value report-stat__fail">
              {{ percent(summary.failRate) }}
              <small>{{ summary.failedCases }} 个失败</small>
            </span>
          </div>
        </div>

        <div class="panel report-table">
          <div class="panel__head">
            <h3>执行记录</h3>
            <span class="mono report-side__count">{{ runs.length }} 条</span>
          </div>
          <el-table
            v-loading="detailLoading"
            :data="runs"
            empty-text="暂无执行记录"
            table-layout="fixed"
          >
            <el-table-column prop="executedAt" label="执行时间" min-width="160">
              <template #default="{ row }">
                <span class="mono">{{ row.executedAt || '—' }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="reportId" label="报告 ID" min-width="150">
              <template #default="{ row }">
                <span class="mono report-id" :title="row.reportId">{{ row.reportId }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="total" label="用例总数" width="100" align="right" />
            <el-table-column prop="durationText" label="耗时" width="100" align="right">
              <template #default="{ row }">
                <span class="mono">{{ row.durationText }}</span>
              </template>
            </el-table-column>
            <el-table-column label="结果" min-width="170">
              <template #default="{ row }">
                <span class="result-pass">成功 {{ row.passed }} 个</span>
                <span class="result-sep">/</span>
                <span class="result-fail">失败 {{ row.failed }} 个</span>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="190" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" size="small" @click="handleView(row)">
                  查看
                </el-button>
                <el-button link type="primary" size="small" @click="handleDownload(row)">
                  下载
                </el-button>
                <el-button link type="danger" size="small" @click="handleDelete(row)">
                  删除
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </section>
    </div>

    <ReportDetailDialog
      v-model="detailVisible"
      :project-id="projectId"
      :plan-id="activePlanId"
      :run="activeRun"
    />
  </div>
</template>

<style scoped>
.report-layout {
  display: grid;
  grid-template-columns: 272px minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}

.report-side {
  position: sticky;
  top: 12px;
  display: flex;
  flex-direction: column;
  max-height: calc(100vh - var(--h-top) - var(--h-tabs) - 150px);
}

.report-side__count {
  color: var(--text-3);
  font-size: 11.5px;
  letter-spacing: 0.08em;
}

.report-side__list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 12px;
  overflow: auto;
}

.plan-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 10px 12px;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--text-2);
  text-align: left;
  cursor: pointer;
  transition: border-color 0.15s var(--ease), background 0.15s var(--ease);
}

.plan-item:hover {
  border-color: var(--line-strong);
  background: rgba(122, 196, 255, 0.05);
}

.plan-item.is-active {
  border-color: var(--accent-line);
  background: var(--accent-soft);
}

.plan-item__head {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.plan-item__name {
  flex: 1 1 auto;
  min-width: 0;
  overflow: hidden;
  font-size: 13px;
  font-weight: 500;
  color: var(--text);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.plan-item__count {
  flex-shrink: 0;
  padding: 1px 7px;
  border: 1px solid var(--line);
  border-radius: 999px;
  color: var(--text-3);
  font-size: 10.5px;
  line-height: 1.5;
}

.plan-item__id {
  overflow: hidden;
  color: var(--text-3);
  font-size: 10.5px;
  letter-spacing: 0;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.report-main {
  display: flex;
  flex-direction: column;
  min-width: 0;
  gap: 4px;
}

.report-stats {
  grid-template-columns: repeat(3, minmax(0, 1fr));
  margin-bottom: 16px;
}

.report-stat__fail {
  color: var(--danger);
  text-shadow: 0 0 26px rgba(255, 95, 122, 0.25);
}

.report-table :deep(.el-table) {
  background: transparent;
}

.report-id {
  color: var(--text-2);
  font-size: 12px;
}

.result-pass {
  color: var(--lime);
  font-size: 12px;
}

.result-fail {
  color: var(--danger);
  font-size: 12px;
}

.result-sep {
  margin: 0 6px;
  color: var(--text-3);
}

.empty--compact {
  padding: 22px 12px;
}

@media (max-width: 1080px) {
  .report-layout {
    grid-template-columns: minmax(0, 1fr);
  }

  .report-side {
    position: static;
    max-height: 320px;
  }
}
</style>
