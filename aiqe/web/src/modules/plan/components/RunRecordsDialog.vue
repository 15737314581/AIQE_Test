<script setup>
/**
 * 执行记录弹窗：读取当前计划在 AI-自动化测试记录/{计划ID}/ 下的运行批次，
 * 展示每个编排的执行状态、耗时与执行器日志。运行中的批次自动刷新。
 */
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'

import { queryPlanRuns } from '../services/planService'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  projectId: { type: Number, default: null },
  plan: { type: Object, default: null }
})

const emit = defineEmits(['update:modelValue'])

const STATUS_MAP = {
  running: { text: '执行中', type: 'warning' },
  success: { text: '成功', type: 'success' },
  failed: { text: '失败', type: 'danger' },
  skipped: { text: '跳过', type: 'info' },
  pending: { text: '待执行', type: 'info' }
}

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value)
})

const planId = computed(() => props.plan?.dirName || props.plan?.id || '')
const loading = ref(false)
const runs = ref([])
const activeRunId = ref('')

let timer = null

const activeRun = computed(
  () => runs.value.find((item) => item.runId === activeRunId.value) || runs.value[0] || null
)

function statusMeta(status) {
  return STATUS_MAP[status] || STATUS_MAP.pending
}

function strategyText(value) {
  if (value === 'parallel') return '并行'
  if (value === 'serial') return '串行'
  return value || '—'
}

function durationText(flow) {
  const value = Number(flow?.durationMs || 0)
  if (!value) return '—'
  return value >= 1000 ? `${(value / 1000).toFixed(1)}s` : `${value}ms`
}

async function load() {
  if (!props.projectId || !planId.value) return
  loading.value = true
  try {
    runs.value = await queryPlanRuns(props.projectId, planId.value)
    if (!runs.value.some((item) => item.runId === activeRunId.value)) {
      activeRunId.value = runs.value[0]?.runId || ''
    }
    scheduleRefresh()
  } catch (err) {
    ElMessage.error(err.message || '执行记录加载失败')
  } finally {
    loading.value = false
  }
}

function scheduleRefresh() {
  stopRefresh()
  if (!visible.value) return
  if (runs.value.some((item) => item.status === 'running')) {
    timer = setTimeout(load, 3000)
  }
}

function stopRefresh() {
  if (timer) {
    clearTimeout(timer)
    timer = null
  }
}

watch(
  () => props.modelValue,
  (value) => {
    if (value) {
      activeRunId.value = ''
      load()
    } else {
      stopRefresh()
    }
  }
)

onBeforeUnmount(stopRefresh)
</script>

<template>
  <el-dialog
    v-model="visible"
    :title="`执行记录 · ${plan?.name || ''}`"
    width="1000px"
    append-to-body
    :close-on-click-modal="false"
  >
    <div class="record-toolbar">
      <span class="record-path mono">
        AI-自动化测试记录/{{ planId }}/ · 共 {{ runs.length }} 次执行
      </span>
      <el-button size="small" :loading="loading" @click="load">
        <el-icon><Refresh /></el-icon>
        刷新
      </el-button>
    </div>

    <div v-loading="loading">
      <el-empty
        v-if="!runs.length && !loading"
        description="暂无执行记录，点击「立即执行」后生成"
        :image-size="72"
      />

      <div v-else-if="runs.length" class="record-body">
        <aside class="record-list">
          <button
            v-for="run in runs"
            :key="run.runId"
            type="button"
            class="record-item"
            :class="{ 'is-active': run.runId === activeRunId }"
            @click="activeRunId = run.runId"
          >
            <span class="record-item__time">{{ run.startedAt || '—' }}</span>
            <el-tag size="small" :type="statusMeta(run.status).type" effect="plain">
              {{ statusMeta(run.status).text }}
            </el-tag>
            <span class="record-item__id mono" :title="run.runId">{{ run.runId }}</span>
          </button>
        </aside>

        <section v-if="activeRun" class="record-detail">
          <dl class="record-meta">
            <div>
              <dt>状态</dt>
              <dd>
                <el-tag size="small" :type="statusMeta(activeRun.status).type" effect="plain">
                  {{ statusMeta(activeRun.status).text }}
                </el-tag>
              </dd>
            </div>
            <div>
              <dt>执行策略</dt>
              <dd>{{ strategyText(activeRun.strategy) }}</dd>
            </div>
            <div>
              <dt>执行环境</dt>
              <dd>{{ activeRun.environmentKey || '—' }}</dd>
            </div>
            <div>
              <dt>退出码</dt>
              <dd class="mono">{{ activeRun.exitCode ?? '—' }}</dd>
            </div>
            <div>
              <dt>开始时间</dt>
              <dd class="mono">{{ activeRun.startedAt || '—' }}</dd>
            </div>
            <div>
              <dt>结束时间</dt>
              <dd class="mono">{{ activeRun.finishedAt || '—' }}</dd>
            </div>
          </dl>

          <el-table :data="activeRun.flows || []" row-key="flowId" class="record-table">
            <el-table-column label="编排名称" min-width="200" show-overflow-tooltip>
              <template #default="{ row }">{{ row.name || row.flowId }}</template>
            </el-table-column>
            <el-table-column label="状态" width="90" align="center">
              <template #default="{ row }">
                <el-tag size="small" :type="statusMeta(row.status).type" effect="plain">
                  {{ statusMeta(row.status).text }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="开始时间" width="160">
              <template #default="{ row }">
                <span class="mono record-time">{{ row.startedAt || '—' }}</span>
              </template>
            </el-table-column>
            <el-table-column label="耗时" width="90" align="right">
              <template #default="{ row }">
                <span class="mono record-time">{{ durationText(row) }}</span>
              </template>
            </el-table-column>
          </el-table>

          <div class="record-log-head">
            <span>执行器日志</span>
            <span class="mono record-log-path">{{ activeRun.runId }}/run.log</span>
          </div>
          <pre class="record-log">{{ activeRun.log || '暂无日志输出' }}</pre>
        </section>
      </div>
    </div>

    <template #footer>
      <el-button @click="visible = false">关闭</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.record-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}

.record-path {
  color: var(--text-3);
  font-size: 11.5px;
}

.record-body {
  display: grid;
  grid-template-columns: 244px minmax(0, 1fr);
  gap: 14px;
}

.record-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  max-height: 520px;
  overflow: auto;
  padding: 8px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface-2);
}

.record-item {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 4px 8px;
  padding: 8px 10px;
  border: 1px solid transparent;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--text-2);
  font: inherit;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s;
}

.record-item:hover {
  border-color: var(--line-strong);
}

.record-item.is-active {
  border-color: var(--accent-line);
  background: var(--accent-soft);
}

.record-item__time {
  font-size: 12px;
}

.record-item__id {
  grid-column: 1 / -1;
  overflow: hidden;
  color: var(--text-3);
  font-size: 11px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.record-detail {
  min-width: 0;
}

.record-meta {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px 16px;
  margin: 0 0 12px;
  padding: 12px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface-2);
}

.record-meta > div {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.record-meta dt {
  color: var(--text-3);
  font-size: 11.5px;
}

.record-meta dd {
  margin: 0;
  overflow: hidden;
  color: var(--text);
  font-size: 12.5px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.record-table {
  border: 1px solid var(--line);
  border-radius: var(--radius);
}

.record-time {
  color: var(--text-3);
  font-size: 11.5px;
}

.record-log-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  margin: 14px 0 8px;
  color: var(--text-2);
  font-size: 12px;
}

.record-log-path {
  color: var(--text-3);
  font-size: 11px;
}

.record-log {
  height: 200px;
  margin: 0;
  padding: 12px;
  overflow: auto;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: #0f1115;
  color: #d7dae0;
  font-family: var(--mono);
  font-size: 12px;
  line-height: 1.65;
  white-space: pre-wrap;
  word-break: break-all;
}
</style>
