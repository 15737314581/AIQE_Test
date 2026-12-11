<script setup>
/** 报告详情弹窗：系统内展示用例、步骤日志（Markdown）、附件与环境信息。 */
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { queryReportDetail } from '../services/reportService'
import ReportAttachment from './ReportAttachment.vue'
import ReportSteps from './ReportSteps.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  projectId: { type: [Number, String], default: null },
  planId: { type: String, default: '' },
  run: { type: Object, default: null }
})

const emit = defineEmits(['update:modelValue'])

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value)
})

const loading = ref(false)
const detail = ref(null)
const expanded = ref(new Set())

watch(
  () => props.modelValue,
  (open) => {
    if (!open) return
    expanded.value = new Set()
    load()
  }
)

async function load() {
  if (!props.projectId || !props.planId || !props.run?.reportId) return
  loading.value = true
  detail.value = null
  try {
    detail.value = await queryReportDetail(props.projectId, props.planId, props.run.reportId)
  } catch (err) {
    ElMessage.error(err.message || '报告详情加载失败')
  } finally {
    loading.value = false
  }
}

const stats = computed(
  () => detail.value?.stats || { total: 0, passed: 0, failed: 0, skipped: 0 }
)

const passWidth = computed(() =>
  stats.value.total ? `${(stats.value.passed / stats.value.total) * 100}%` : '0%'
)

const failWidth = computed(() =>
  stats.value.total ? `${(stats.value.failed / stats.value.total) * 100}%` : '0%'
)

function toggleCase(index) {
  const next = new Set(expanded.value)
  if (next.has(index)) next.delete(index)
  else next.add(index)
  expanded.value = next
}

function isOpen(index) {
  return expanded.value.has(index)
}
</script>

<template>
  <el-dialog
    v-model="visible"
    width="1040px"
    top="6vh"
    append-to-body
    :close-on-click-modal="false"
    destroy-on-close
    class="report-detail-dialog"
  >
    <template #header>
      <div class="dlg-head">
        <div class="dlg-head__title">{{ planId }}</div>
        <div class="dlg-head__meta mono">
          <span>报告 ID：{{ detail?.reportId || run?.reportId || '—' }}</span>
          <span>执行时间：{{ detail?.executedAt || run?.executedAt || '—' }}</span>
          <span>总耗时：{{ detail?.durationText || run?.durationText || '—' }}</span>
        </div>
      </div>
    </template>

    <div v-loading="loading" class="dlg-body">
      <el-empty
        v-if="!loading && !detail"
        description="报告详情加载失败，可关闭后重试"
        :image-size="70"
      />

      <template v-else-if="detail">
        <div class="dlg-stats">
          <div class="dlg-stat">
            <span>用例总数</span>
            <strong>{{ stats.total }}</strong>
          </div>
          <div class="dlg-stat">
            <span>通过</span>
            <strong class="is-pass">{{ stats.passed }}</strong>
          </div>
          <div class="dlg-stat">
            <span>失败</span>
            <strong class="is-fail">{{ stats.failed }}</strong>
          </div>
          <div class="dlg-stat">
            <span>总耗时</span>
            <strong class="mono">{{ detail.durationText }}</strong>
          </div>
        </div>

        <div class="ratio">
          <div class="ratio__bar">
            <span class="ratio__seg is-pass" :style="{ width: passWidth }"></span>
            <span class="ratio__seg is-fail" :style="{ width: failWidth }"></span>
          </div>
          <div class="ratio__legend">
            <span>通过 {{ stats.passed }} · 失败 {{ stats.failed }} · 共 {{ stats.total }}</span>
            <span v-if="stats.skipped">跳过 {{ stats.skipped }}</span>
          </div>
        </div>

        <section class="dlg-section">
          <header class="dlg-section__head">
            <h4>用例明细</h4>
            <span class="mono">{{ stats.total }} 个</span>
          </header>

          <article
            v-for="(item, index) in detail.cases"
            :key="index"
            class="case"
            :class="`is-${item.statusClass}`"
          >
            <button type="button" class="case__head" @click="toggleCase(index)">
              <el-icon class="case__arrow" :class="{ 'is-open': isOpen(index) }">
                <CaretRight />
              </el-icon>
              <span class="case__name">{{ item.name }}</span>
              <span v-if="item.suite" class="case__suite" :title="item.suite">{{ item.suite }}</span>
              <span class="case__dur mono">{{ item.durationText }}</span>
              <span class="case__tag" :class="`is-${item.statusClass}`">{{ item.statusLabel }}</span>
            </button>

            <div v-show="isOpen(index)" class="case__body">
              <div v-if="item.message" class="failure">{{ item.message }}</div>
              <pre v-if="item.trace" class="trace mono">{{ item.trace }}</pre>

              <ReportSteps v-if="item.steps.length" :steps="item.steps" />
              <p v-else class="case__empty">该用例没有步骤记录</p>

              <div v-if="item.attachments.length" class="case__attachments">
                <h5>用例附件</h5>
                <ReportAttachment
                  v-for="(attachment, ai) in item.attachments"
                  :key="ai"
                  :attachment="attachment"
                />
              </div>
            </div>
          </article>

          <div v-if="!detail.cases.length" class="case__empty">该次执行没有用例结果</div>
        </section>

        <section v-if="detail.containers.length" class="dlg-section">
          <header class="dlg-section__head">
            <h4>前置 / 后置</h4>
            <span class="mono">{{ detail.containers.length }} 组</span>
          </header>
          <div v-for="(container, ci) in detail.containers" :key="ci" class="container">
            <h5>{{ container.title }}</h5>
            <ReportSteps :steps="container.steps" />
          </div>
        </section>

        <details v-if="detail.environment.length" class="env">
          <summary>
            环境信息
            <span class="mono">{{ detail.environment.length }}</span>
          </summary>
          <table class="env__table">
            <tbody>
              <tr v-for="(item, ei) in detail.environment" :key="ei">
                <td>{{ item.key }}</td>
                <td class="mono">{{ item.value }}</td>
              </tr>
            </tbody>
          </table>
        </details>
      </template>
    </div>
  </el-dialog>
</template>

<style scoped>
:global(.report-detail-dialog .el-dialog__body) {
  padding-top: 4px;
}

.dlg-head__title {
  color: var(--text);
  font-size: 16px;
  font-weight: 600;
  line-height: 1.4;
  word-break: break-all;
}

.dlg-head__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 18px;
  margin-top: 6px;
  color: var(--text-3);
  font-size: 11.5px;
}

.dlg-body {
  max-height: 74vh;
  overflow-y: auto;
  padding-right: 4px;
}

.dlg-stats {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

.dlg-stat {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 12px 14px;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--surface-2);
}

.dlg-stat span {
  color: var(--text-3);
  font-size: 11px;
  letter-spacing: 0.08em;
}

.dlg-stat strong {
  color: var(--text);
  font-size: 22px;
  font-weight: 600;
}

.dlg-stat strong.is-pass {
  color: var(--lime);
}

.dlg-stat strong.is-fail {
  color: var(--danger);
}

.ratio {
  margin: 14px 0 18px;
}

.ratio__bar {
  display: flex;
  height: 6px;
  overflow: hidden;
  border-radius: 999px;
  background: rgba(122, 196, 255, 0.12);
}

.ratio__seg {
  display: block;
  height: 100%;
  transition: width 0.3s var(--ease);
}

.ratio__seg.is-pass {
  background: var(--lime);
}

.ratio__seg.is-fail {
  background: var(--danger);
}

.ratio__legend {
  display: flex;
  justify-content: space-between;
  margin-top: 6px;
  color: var(--text-3);
  font-size: 11.5px;
}

.dlg-section {
  margin-bottom: 16px;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--surface-2);
}

.dlg-section__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 11px 14px;
  border-bottom: 1px solid var(--line);
}

.dlg-section__head h4 {
  margin: 0;
  color: var(--text);
  font-size: 12.5px;
  font-weight: 600;
}

.dlg-section__head span {
  color: var(--text-3);
  font-size: 11px;
}

.case {
  border-bottom: 1px solid var(--line);
}

.case:last-child {
  border-bottom: none;
}

.case__head {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 10px 14px;
  border: 0;
  background: transparent;
  color: var(--text);
  font-size: 13px;
  text-align: left;
  cursor: pointer;
}

.case__head:hover {
  background: rgba(122, 196, 255, 0.05);
}

.case__arrow {
  color: var(--text-3);
  transition: transform 0.15s var(--ease);
}

.case__arrow.is-open {
  transform: rotate(90deg);
}

.case__name {
  min-width: 0;
  font-weight: 500;
  word-break: break-all;
}

.case__suite {
  flex: 0 1 auto;
  min-width: 0;
  overflow: hidden;
  color: var(--text-3);
  font-size: 11px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.case__dur {
  flex-shrink: 0;
  margin-left: auto;
  color: var(--text-3);
  font-size: 11.5px;
}

.case__tag {
  flex-shrink: 0;
  padding: 1px 9px;
  border-radius: 999px;
  font-size: 11px;
  white-space: nowrap;
}

.case__tag.is-pass {
  color: var(--lime);
  border: 1px solid var(--lime-line);
  background: var(--lime-soft);
}

.case__tag.is-fail {
  color: var(--danger);
  border: 1px solid rgba(255, 95, 122, 0.35);
  background: var(--danger-soft);
}

.case__tag.is-skip {
  color: var(--warn);
  border: 1px solid rgba(255, 190, 92, 0.35);
  background: rgba(255, 190, 92, 0.1);
}

.case__body {
  padding: 0 16px 14px;
}

.failure {
  margin-bottom: 8px;
  padding: 8px 12px;
  border-left: 2px solid var(--danger);
  border-radius: 2px;
  background: var(--danger-soft);
  color: var(--danger);
  font-size: 12px;
  line-height: 1.6;
}

.trace {
  margin: 0 0 10px;
  padding: 10px 12px;
  max-height: 220px;
  overflow: auto;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: rgba(0, 0, 0, 0.22);
  color: var(--text-2);
  font-size: 11px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
}

.case__attachments h5,
.container h5 {
  margin: 12px 0 4px;
  color: var(--text-3);
  font-size: 11.5px;
  font-weight: 500;
}

.case__empty {
  margin: 8px 0;
  color: var(--text-3);
  font-size: 12px;
}

.container {
  padding: 10px 14px 12px;
  border-bottom: 1px solid var(--line);
}

.container:last-child {
  border-bottom: none;
}

.env {
  margin-bottom: 6px;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--surface-2);
}

.env summary {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  color: var(--text-2);
  font-size: 12px;
  cursor: pointer;
}

.env summary span {
  color: var(--text-3);
  font-size: 11px;
}

.env__table {
  width: 100%;
  border-collapse: collapse;
}

.env__table td {
  padding: 7px 14px;
  border-top: 1px solid var(--line);
  color: var(--text-2);
  font-size: 11.5px;
  word-break: break-all;
}

.env__table td:first-child {
  width: 240px;
  color: var(--text-3);
}

@media (max-width: 900px) {
  .dlg-stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
