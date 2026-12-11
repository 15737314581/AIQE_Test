<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import PageHeader from '@/components/PageHeader.vue'
import { useProjectStore } from '@/modules/project/store'
import RunPlanDialog from '../components/RunPlanDialog.vue'
import RunRecordsDialog from '../components/RunRecordsDialog.vue'
import { copyPlan, createPlan, deletePlan, queryPlans } from '../services/planService'

defineOptions({ name: 'AutomationPlan' })

const router = useRouter()
const projectStore = useProjectStore()

/** 计划按项目隔离，切换项目后重新拉取 */
const projectId = computed(() => projectStore.state.current?.id ?? null)
const projectName = computed(() => projectStore.state.current?.name ?? '')
const subtitle = computed(() =>
  projectName.value
    ? `当前项目「${projectName.value}」；每个计划以「目录 + meta.yaml」存放在工作空间 AI-自动化测试计划 下。`
    : '每个项目独立维护自动化测试计划，请先在项目中心选择项目。'
)

const loading = ref(false)
const plans = ref([])

/** 执行中的计划每 3 秒刷新一次列表，运行结束后自动停止轮询 */
let pollTimer = null

function schedulePoll() {
  if (pollTimer) {
    clearTimeout(pollTimer)
    pollTimer = null
  }
  if (plans.value.some((plan) => plan.runStatus === 'running')) {
    pollTimer = setTimeout(() => loadPlans(true), 3000)
  }
}

async function loadPlans(silent = false) {
  if (!projectId.value) {
    plans.value = []
    return
  }
  if (!silent) loading.value = true
  try {
    plans.value = await queryPlans(projectId.value)
    schedulePoll()
  } catch (err) {
    ElMessage.error(err.message || '计划列表加载失败')
  } finally {
    if (!silent) loading.value = false
  }
}

watch(projectId, () => loadPlans())
onMounted(() => loadPlans())
onBeforeUnmount(() => pollTimer && clearTimeout(pollTimer))

/* ---------- 进入编辑视图 ---------- */

function goEdit(plan, pick = false) {
  router.push({
    path: `/workspace/automation-plan/${encodeURIComponent(plan.dirName)}`,
    query: pick ? { pick: '1' } : {}
  })
}

/* ---------- 新增 ---------- */

const dialogVisible = ref(false)
const formRef = ref(null)
const form = reactive({ name: '', description: '' })

const rules = {
  name: [
    { required: true, message: '请输入计划名称', trigger: 'blur' },
    { max: 200, message: '计划名称长度不能超过 200 位', trigger: 'blur' }
  ],
  description: [{ max: 5000, message: '计划说明长度不能超过 5000 位', trigger: 'blur' }]
}

function openDialog() {
  dialogVisible.value = true
  nextTick(() => formRef.value?.clearValidate())
}

function openCreate() {
  Object.assign(form, { name: '', description: '' })
  openDialog()
}

async function submit() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  try {
    await createPlan(projectId.value, { ...form })
    ElMessage.success('计划已创建')
    dialogVisible.value = false
    loadPlans()
  } catch (err) {
    ElMessage.error(err.message || '计划创建失败')
  }
}

/* ---------- 复制 / 删除 ---------- */

async function handleCopy(plan) {
  try {
    await copyPlan(projectId.value, plan.id)
    ElMessage.success(`已复制为「${plan.name}-副本」`)
    loadPlans()
  } catch (err) {
    ElMessage.error(err.message || '计划复制失败')
  }
}

async function handleDelete(plan) {
  try {
    await ElMessageBox.confirm(
      `确定删除计划「${plan.name}」？对应目录与 meta.yaml 将被一并移除。`,
      '删除确认',
      { confirmButtonText: '删除', cancelButtonText: '取消', type: 'warning' }
    )
  } catch {
    return
  }

  try {
    await deletePlan(projectId.value, plan.id)
    ElMessage.success('计划已删除')
    loadPlans()
  } catch (err) {
    ElMessage.error(err.message || '计划删除失败')
  }
}

/* ---------- 立即执行 / 执行记录 ---------- */

const runVisible = ref(false)
const runTarget = ref(null)
const recordsVisible = ref(false)
const recordsTarget = ref(null)

function openRun(plan) {
  runTarget.value = plan
  runVisible.value = true
}

function openRecords(plan) {
  recordsTarget.value = plan
  recordsVisible.value = true
}

function handleRunStarted() {
  loadPlans()
}

function handleRunFinished() {
  loadPlans()
}

/** 运行状态标签 */
function runStatusMeta(status) {
  if (status === 'running') return { text: '执行中', type: 'warning' }
  if (status === 'success') return { text: '执行成功', type: 'success' }
  if (status === 'failed') return { text: '执行失败', type: 'danger' }
  return null
}
</script>

<template>
  <div class="page">
    <PageHeader title="AI 自动化测试计划" :subtitle="subtitle">
      <el-button :disabled="!projectId" :loading="loading" @click="loadPlans()">
        <el-icon><Refresh /></el-icon>
        刷新
      </el-button>
      <el-button type="primary" :disabled="!projectId" @click="openCreate">
        <el-icon><Plus /></el-icon>
        新增计划
      </el-button>
    </PageHeader>

    <div v-if="!projectId" class="panel">
      <div class="empty">
        <span class="empty__icon">
          <el-icon :size="20"><Calendar /></el-icon>
        </span>
        <strong>NO PROJECT</strong>
        <span>请先在项目中心选择当前项目，再管理 AI 自动化测试计划。</span>
      </div>
    </div>

    <div v-else-if="plans.length" v-loading="loading" class="plan-grid">
      <article v-for="plan in plans" :key="plan.id" class="plan-card">
        <div class="plan-card__head">
          <span class="plan-card__icon">
            <el-icon :size="18"><Calendar /></el-icon>
          </span>
          <div class="plan-card__title">
            <h3 :title="plan.name">{{ plan.name }}</h3>
            <span class="mono plan-card__dir" :title="plan.dirName">{{ plan.dirName }}</span>
          </div>
          <el-tag
            v-if="runStatusMeta(plan.runStatus)"
            class="plan-card__run"
            size="small"
            :type="runStatusMeta(plan.runStatus).type"
            effect="plain"
          >
            {{ runStatusMeta(plan.runStatus).text }}
          </el-tag>
          <span class="plan-card__badge mono">{{ plan.flowCount }} 个编排</span>
        </div>

        <p class="plan-card__desc" :class="{ muted: !plan.description }">
          {{ plan.description || '暂无说明' }}
        </p>

        <dl class="plan-card__meta">
          <div>
            <dt>执行环境</dt>
            <dd :class="{ muted: !plan.environmentKey }">{{ plan.environmentKey || '—' }}</dd>
          </div>
          <div>
            <dt>执行策略</dt>
            <dd :class="{ muted: !plan.executionStrategy }">
              {{ plan.executionStrategy || '—' }}
            </dd>
          </div>
          <div>
            <dt>更新时间</dt>
            <dd class="mono" :class="{ muted: !plan.updatedAt }">
              {{ plan.updatedAt || '—' }}
            </dd>
          </div>
        </dl>

        <div class="plan-card__actions">
          <el-button size="small" type="primary" @click="goEdit(plan)">编辑计划</el-button>
          <el-button
            size="small"
            type="success"
            :disabled="plan.runStatus === 'running' || !plan.flowCount"
            @click="openRun(plan)"
          >
            <el-icon><VideoPlay /></el-icon>
            立即执行
          </el-button>
          <el-button size="small" plain @click="openRecords(plan)">执行记录</el-button>
          <el-button size="small" plain @click="goEdit(plan, true)">选择编排文件</el-button>
          <el-button size="small" plain @click="handleCopy(plan)">复制</el-button>
          <el-button size="small" type="danger" plain @click="handleDelete(plan)">删除</el-button>
        </div>
      </article>
    </div>

    <div v-else-if="!loading" class="panel">
      <div class="empty">
        <span class="empty__icon">
          <el-icon :size="20"><Calendar /></el-icon>
        </span>
        <strong>NO PLAN</strong>
        <span>暂无测试计划，点击右上角「新增计划」开始创建。</span>
      </div>
    </div>

    <el-dialog v-model="dialogVisible" title="新增计划" width="520px" append-to-body>
      <el-form ref="formRef" :model="form" :rules="rules" label-position="top">
        <el-form-item label="计划名称" prop="name">
          <el-input
            v-model="form.name"
            maxlength="200"
            show-word-limit
            spellcheck="false"
            placeholder="例如 登录成功 → 生成反馈数据"
          />
        </el-form-item>
        <el-form-item label="说明" prop="description">
          <el-input
            v-model="form.description"
            type="textarea"
            :rows="3"
            maxlength="5000"
            show-word-limit
            placeholder="选填，简要说明该计划的用途"
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submit">保存</el-button>
      </template>
    </el-dialog>

    <RunPlanDialog
      v-model="runVisible"
      :project-id="projectId"
      :plan="runTarget"
      @started="handleRunStarted"
      @finished="handleRunFinished"
    />

    <RunRecordsDialog
      v-model="recordsVisible"
      :project-id="projectId"
      :plan="recordsTarget"
    />
  </div>
</template>

<style scoped>
.plan-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(330px, 1fr));
  gap: 14px;
}

.plan-card {
  display: flex;
  flex-direction: column;
  padding: 16px 16px 14px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface-2);
  transition: border-color 0.15s;
}

.plan-card:hover {
  border-color: var(--line-strong);
}

.plan-card__head {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  min-width: 0;
}

.plan-card__icon {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  border: 1px solid var(--accent-line);
  border-radius: var(--radius-sm);
  background: var(--accent-soft);
  color: var(--accent);
}

.plan-card__title {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.plan-card__title h3 {
  margin: 0;
  overflow: hidden;
  color: var(--text);
  font-size: 14px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.plan-card__dir {
  overflow: hidden;
  color: var(--text-3);
  font-size: 11px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.plan-card__run {
  flex: none;
}

.plan-card__badge {
  flex: none;
  padding: 1px 8px;
  border: 1px solid var(--line-strong);
  border-radius: 3px;
  color: var(--text-2);
  font-size: 11px;
  line-height: 1.7;
  white-space: nowrap;
}

.plan-card__desc {
  display: -webkit-box;
  min-height: 38px;
  margin: 12px 0 0;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  color: var(--text-2);
  font-size: 12.5px;
  line-height: 1.6;
}

.plan-card__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 18px;
  margin: 12px 0 0;
  padding-top: 12px;
  border-top: 1px solid var(--line);
}

.plan-card__meta > div {
  display: flex;
  align-items: baseline;
  gap: 6px;
  min-width: 0;
}

.plan-card__meta dt {
  color: var(--text-3);
  font-size: 11.5px;
  white-space: nowrap;
}

.plan-card__meta dd {
  margin: 0;
  overflow: hidden;
  color: var(--text);
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.plan-card__actions {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
  margin-top: 14px;
}

.plan-card__actions .el-button {
  width: 100%;
  margin: 0;
}
</style>
