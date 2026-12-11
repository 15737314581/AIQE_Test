<script setup>
/**
 * 测试计划编辑视图：基础信息 + 执行范围（编排文件）+ 通知配置。
 * 保存时整体写回 meta.yaml，并更新更新时间。
 */
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

import { queryFlows } from '@/modules/flow/services/flowService'
import { useProjectStore } from '@/modules/project/store'
import { queryEnvs } from '@/modules/testenv/services/envService'
import FlowSelectDialog from '../components/FlowSelectDialog.vue'
import RunPlanDialog from '../components/RunPlanDialog.vue'
import { queryPlanDetail, updatePlan } from '../services/planService'

defineOptions({ name: 'AutomationPlanEdit' })

const route = useRoute()
const router = useRouter()
const projectStore = useProjectStore()

const projectId = computed(() => projectStore.state.current?.id ?? null)
const planKey = computed(() => String(route.params.planKey || ''))

const loading = ref(false)
const saving = ref(false)
const basicOpen = ref(true)
const detail = ref(null)
const envs = ref([])
const flowMap = ref({})
const selectedFlowIds = ref([])
const activeTab = ref('flows')
const pickerVisible = ref(false)
/** 立即执行弹窗与运行中状态（运行中禁用按钮） */
const runVisible = ref(false)
const running = ref(false)

const form = reactive({
  name: '',
  description: '',
  priority: 'medium',
  environmentKey: 'default',
  executionStrategy: 'serial'
})

const notification = reactive({
  channels: [],
  recipients: ''
})

const selectedFlows = computed(() =>
  selectedFlowIds.value.map((id, index) => {
    const flow = flowMap.value[id]
    return {
      index: index + 1,
      id,
      name: flow?.name || '编排不存在',
      nodeCount: flow ? flow.nodeCount : '—',
      missing: !flow
    }
  })
)

/** 默认执行环境：计划已配置则保留，否则优先 default，其次系统默认环境 */
function defaultEnvKey(items) {
  if (items.some((item) => item.key === 'default')) return 'default'
  return items.find((item) => item.isDefault)?.key || items[0]?.key || 'default'
}

async function load() {
  if (!projectId.value || !planKey.value) return
  loading.value = true
  try {
    const [plan, envList, flows] = await Promise.all([
      queryPlanDetail(projectId.value, planKey.value),
      queryEnvs(projectId.value),
      queryFlows(projectId.value)
    ])
    detail.value = plan
    envs.value = envList
    flowMap.value = Object.fromEntries(flows.map((flow) => [flow.id, flow]))

    Object.assign(form, {
      name: plan.name,
      description: plan.description,
      priority: plan.priority || 'medium',
      environmentKey: plan.environmentKey || defaultEnvKey(envList),
      executionStrategy: plan.executionStrategy || 'serial'
    })
    notification.channels = [...plan.notification.channels]
    notification.recipients = plan.notification.recipients
    selectedFlowIds.value = [...plan.flows]
    running.value = plan.runStatus === 'running'
  } catch (err) {
    detail.value = null
    ElMessage.error(err.message || '计划详情加载失败')
  } finally {
    loading.value = false
  }
}

/** 从卡片「选择编排文件」进入时，加载完成后自动打开选择弹窗 */
function openPickerFromQuery() {
  if (route.query.pick !== '1') return
  pickerVisible.value = true
  router.replace({ query: {} })
}

async function init() {
  await load()
  if (detail.value) openPickerFromQuery()
}

watch([projectId, planKey], init)
onMounted(init)

function handlePick(ids) {
  selectedFlowIds.value = [...ids]
}

function removeFlow(index) {
  selectedFlowIds.value.splice(index, 1)
}

async function save() {
  const name = form.name.trim()
  if (!name) {
    ElMessage.warning('请输入计划名称')
    return
  }
  if (name.length > 200) {
    ElMessage.warning('计划名称长度不能超过 200 位')
    return
  }
  if (form.description.length > 5000) {
    ElMessage.warning('计划说明长度不能超过 5000 位')
    return
  }
  if (notification.recipients.length > 1000) {
    ElMessage.warning('通知接收人长度不能超过 1000 位')
    return
  }

  saving.value = true
  try {
    const saved = await updatePlan(projectId.value, planKey.value, {
      name,
      description: form.description,
      priority: form.priority,
      flows: selectedFlowIds.value,
      environmentKey: form.environmentKey,
      executionStrategy: form.executionStrategy,
      notification: {
        channels: notification.channels,
        recipients: notification.recipients
      }
    })
    detail.value = saved
    ElMessage.success('计划已保存')
  } catch (err) {
    ElMessage.error(err.message || '计划保存失败')
  } finally {
    saving.value = false
  }
}

function backToList() {
  router.push('/workspace/automation-plan')
}
</script>

<template>
  <div v-loading="loading" class="page plan-edit">
    <div v-if="!detail && !loading" class="panel">
      <div class="empty">
        <span class="empty__icon">
          <el-icon :size="20"><Calendar /></el-icon>
        </span>
        <strong>PLAN NOT FOUND</strong>
        <span>计划不存在或已被删除，请返回列表重新选择。</span>
      </div>
    </div>

    <template v-else-if="detail">
      <section class="panel plan-edit__basic">
        <div class="panel__head plan-edit__head" @click="basicOpen = !basicOpen">
          <div class="plan-edit__title">
            <h3>基本信息</h3>
            <el-icon class="plan-edit__caret" :class="{ 'is-open': basicOpen }">
              <ArrowRight />
            </el-icon>
          </div>
          <div class="plan-edit__head-actions" @click.stop>
            <el-button
              type="success"
              :disabled="running || !detail?.flowCount"
              @click="runVisible = true"
            >
              <el-icon><VideoPlay /></el-icon>
              {{ running ? '执行中' : '立即执行' }}
            </el-button>
            <el-button @click="backToList">
              <el-icon><Back /></el-icon>
              返回列表
            </el-button>
            <el-button type="primary" :loading="saving" :disabled="!detail" @click="save">
              <el-icon><Check /></el-icon>
              保存
            </el-button>
          </div>
        </div>
        <div v-show="basicOpen" class="panel__body">
          <div class="plan-edit__grid">
            <div class="field field--wide">
              <div class="plan-edit__label-row">
                <span class="field__label">计划名称</span>
                <span class="plan-edit__id mono" :title="detail.id">{{ detail.id }}</span>
              </div>
              <el-input
                v-model="form.name"
                maxlength="200"
                show-word-limit
                spellcheck="false"
                placeholder="请输入计划名称"
              />
            </div>

            <label class="field field--wide">
              <span class="field__label">说明</span>
              <el-input
                v-model="form.description"
                type="textarea"
                :rows="3"
                maxlength="5000"
                show-word-limit
                placeholder="选填，简要说明该计划的用途"
              />
            </label>
          </div>
        </div>
      </section>

      <section class="panel plan-edit__basic">
        <div class="panel__head">
          <h3>执行设置</h3>
        </div>
        <div class="panel__body">
          <div class="plan-edit__settings">
            <div class="field">
              <span class="field__label">计划优先级</span>
              <el-radio-group v-model="form.priority">
                <el-radio-button value="high">高</el-radio-button>
                <el-radio-button value="medium">中</el-radio-button>
                <el-radio-button value="low">低</el-radio-button>
              </el-radio-group>
            </div>

            <label class="field">
              <span class="field__label">执行环境</span>
              <el-select v-model="form.environmentKey" placeholder="请选择执行环境">
                <el-option
                  v-for="env in envs"
                  :key="env.key"
                  :label="`${env.name}（${env.key}）`"
                  :value="env.key"
                  :disabled="!env.enabled"
                />
              </el-select>
            </label>

            <div class="field">
              <span class="field__label">执行策略</span>
              <el-radio-group v-model="form.executionStrategy">
                <el-radio-button value="serial">串行</el-radio-button>
                <el-radio-button value="parallel">并行</el-radio-button>
              </el-radio-group>
            </div>
          </div>
        </div>
      </section>

      <el-tabs v-model="activeTab" class="plan-edit__tabs">
        <el-tab-pane label="执行范围" name="flows">
          <section class="panel plan-edit__section">
            <div class="plan-edit__section-head">
              <div>
                <h3>块A · 执行范围</h3>
                <p>按列表顺序依次执行选中的编排文件。</p>
              </div>
              <div class="plan-edit__section-actions">
                <span class="plan-edit__count mono">已选 {{ selectedFlowIds.length }} 个编排</span>
                <el-button type="primary" plain @click="pickerVisible = true">
                  <el-icon><FolderAdd /></el-icon>
                  选择编排文件
                </el-button>
              </div>
            </div>

            <el-table
              v-if="selectedFlows.length"
              :data="selectedFlows"
              row-key="id"
              class="plan-edit__table"
            >
              <el-table-column prop="index" label="序号" width="72" align="center" />
              <el-table-column label="编排名称" min-width="220" show-overflow-tooltip>
                <template #default="{ row }">
                  <span :class="{ 'is-missing': row.missing }">{{ row.name }}</span>
                </template>
              </el-table-column>
              <el-table-column label="节点数" width="96" align="center">
                <template #default="{ row }">
                  <span class="mono">{{ row.nodeCount }}</span>
                </template>
              </el-table-column>
              <el-table-column label="操作" width="96" align="center">
                <template #default="{ $index }">
                  <el-button link type="danger" @click="removeFlow($index)">移除</el-button>
                </template>
              </el-table-column>
            </el-table>

            <div v-else class="plan-edit__empty">
              <span>尚未选择编排文件，点击右上角「选择编排文件」添加执行范围。</span>
            </div>
          </section>
        </el-tab-pane>

        <el-tab-pane label="通知配置" name="notice">
          <section class="panel plan-edit__section">
            <div class="plan-edit__section-head">
              <div>
                <h3>通知配置</h3>
                <p>执行结束后按所选渠道发送通知，渠道接入将在后续版本提供。</p>
              </div>
            </div>

            <div class="plan-edit__notice">
              <div class="field">
                <span class="field__label">通知渠道</span>
                <el-checkbox-group v-model="notification.channels">
                  <el-checkbox value="email">邮件</el-checkbox>
                  <el-checkbox value="wecom">企业微信</el-checkbox>
                  <el-checkbox value="feishu">飞书</el-checkbox>
                </el-checkbox-group>
              </div>

              <label class="field">
                <span class="field__label">接收人</span>
                <el-input
                  v-model="notification.recipients"
                  maxlength="1000"
                  show-word-limit
                  spellcheck="false"
                  placeholder="多个接收人用逗号分隔，例如 qa@example.com, lead@example.com"
                />
              </label>
            </div>
          </section>
        </el-tab-pane>
      </el-tabs>
    </template>

    <FlowSelectDialog
      v-model="pickerVisible"
      :project-id="projectId"
      :selected="selectedFlowIds"
      @confirm="handlePick"
    />

    <RunPlanDialog
      v-model="runVisible"
      :project-id="projectId"
      :plan="detail"
      @started="running = true"
      @finished="running = false"
    />
  </div>
</template>

<style scoped>
.plan-edit__basic {
  margin-bottom: 14px;
}

.plan-edit__head {
  cursor: pointer;
  user-select: none;
}

.plan-edit__title {
  display: flex;
  align-items: center;
  gap: 8px;
}

.plan-edit__caret {
  color: var(--text-3);
  font-size: 12px;
  transition: transform 0.15s var(--ease);
}

.plan-edit__caret.is-open {
  transform: rotate(90deg);
}

.plan-edit__head-actions {
  display: flex;
  flex: none;
  gap: 8px;
}

.plan-edit__grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px 18px;
}

.plan-edit__settings {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px 18px;
}

.plan-edit__label-row {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
}

.plan-edit__id {
  overflow: hidden;
  color: var(--text-3);
  font-size: 11px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.field--wide {
  grid-column: 1 / -1;
}

.field__label {
  color: var(--text-3);
  font-size: 12px;
}

.plan-edit__tabs {
  margin-top: 4px;
}

.plan-edit__section {
  padding: 16px;
}

.plan-edit__section-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 14px;
}

.plan-edit__section-head h3 {
  margin: 0;
  color: var(--text);
  font-size: 14px;
  font-weight: 600;
}

.plan-edit__section-head p {
  margin: 5px 0 0;
  color: var(--text-3);
  font-size: 12px;
}

.plan-edit__section-actions {
  display: flex;
  flex: none;
  align-items: center;
  gap: 12px;
}

.plan-edit__count {
  color: var(--text-2);
  font-size: 12px;
}

.plan-edit__table {
  border: 1px solid var(--line);
  border-radius: var(--radius);
}

.plan-edit__empty {
  padding: 28px 16px;
  border: 1px dashed var(--line-strong);
  border-radius: var(--radius);
  color: var(--text-3);
  font-size: 12.5px;
  text-align: center;
}

.plan-edit__notice {
  display: grid;
  grid-template-columns: 260px minmax(0, 1fr);
  gap: 18px;
}

.is-missing {
  color: var(--danger);
}

@media (max-width: 960px) {
  .plan-edit__grid,
  .plan-edit__settings,
  .plan-edit__notice {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
