<script setup>
/**
 * 立即执行弹窗：确认执行参数 → 启动 huace-test-runner → 实时回显日志。
 * 串行/并行策略由执行器读取计划 meta.yaml 自行处理。
 */
import { computed, nextTick, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'

import { useProjectStore } from '@/modules/project/store'
import { queryPlanDetail, queryRun, runPlan } from '../services/planService'

const DEFAULT_SKILLS_DIR = '.aiqe/skills'
const DEFAULT_SYSTEM_PROMPT =
  '当用户执行的时候 task 类型是 api 则，结合 huace-api-cli 进行执行；\n' +
  '当用户执行的时候 task 类型是 web 则，结合 huace-web-cli 进行执行'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  projectId: { type: Number, default: null },
  plan: { type: Object, default: null }
})

const emit = defineEmits(['update:modelValue', 'started', 'finished'])

const projectStore = useProjectStore()

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value)
})

const form = reactive({
  skillsDir: DEFAULT_SKILLS_DIR,
  systemPrompt: DEFAULT_SYSTEM_PROMPT
})

const phase = ref('form')
const starting = ref(false)
const runId = ref('')
const status = ref('')
const exitCode = ref(null)
const logs = ref([])
const nextOffset = ref(0)
const pollError = ref('')
const logRef = ref(null)
const planDetail = ref(null)

let timer = null
let polling = false
let notificationPrinted = false

const projectDir = computed(() => projectStore.state.current?.workspacePath || '')
const planId = computed(() => props.plan?.dirName || props.plan?.id || '')
const flowCount = computed(() => props.plan?.flowCount ?? 0)
const envText = computed(() => props.plan?.environmentKey || '未配置')
const strategyText = computed(() =>
  props.plan?.executionStrategy === 'parallel' ? '并行' : '串行'
)

const commandPreview = computed(() =>
  [
    'huace-test-runner test',
    `--project-dir ${quote(projectDir.value)}`,
    `--plan-id ${quote(planId.value)}`,
    `--skills-dir ${quote(form.skillsDir)}`,
    `--system-prompt ${quote(form.systemPrompt)}`
  ].join(' \\\n  ')
)

const statusText = computed(() => {
  if (status.value === 'success') return '执行成功'
  if (status.value === 'failed') return '执行失败'
  return '执行中'
})

function quote(value) {
  const text = String(value ?? '')
  return /[\s"]/.test(text) ? `"${text.replace(/"/g, '\\"')}"` : text
}

function reset() {
  phase.value = 'form'
  starting.value = false
  runId.value = ''
  status.value = ''
  exitCode.value = null
  logs.value = []
  nextOffset.value = 0
  pollError.value = ''
  notificationPrinted = false
  form.skillsDir = DEFAULT_SKILLS_DIR
  form.systemPrompt = DEFAULT_SYSTEM_PROMPT
  stopTimer()
}

async function init() {
  reset()
  planDetail.value = null
  if (!props.projectId || !props.plan) return
  try {
    planDetail.value = await queryPlanDetail(props.projectId, planId.value)
  } catch {
    // 通知信息读取失败不影响执行
  }
}

watch(
  () => props.modelValue,
  (value) => {
    if (value) init()
  }
)

function stopTimer() {
  if (timer) {
    clearInterval(timer)
    timer = null
  }
}

async function start() {
  if (!form.skillsDir.trim()) {
    ElMessage.warning('请填写 --skills-dir')
    return
  }
  if (!form.systemPrompt.trim()) {
    ElMessage.warning('请填写 --system-prompt')
    return
  }
  if (!flowCount.value) {
    ElMessage.warning('当前计划尚未选择编排文件')
    return
  }

  starting.value = true
  try {
    const info = await runPlan(props.projectId, planId.value, {
      skillsDir: form.skillsDir.trim(),
      systemPrompt: form.systemPrompt.trim()
    })
    runId.value = info.runId
    status.value = info.status
    phase.value = 'running'
    emit('started', info)
    startPolling()
  } catch (err) {
    ElMessage.error(err.message || '计划启动失败')
  } finally {
    starting.value = false
  }
}

function startPolling() {
  stopTimer()
  poll()
  timer = setInterval(poll, 1200)
}

async function poll() {
  if (polling || !runId.value) return
  polling = true
  try {
    const data = await queryRun(
      props.projectId,
      planId.value,
      runId.value,
      nextOffset.value
    )
    if (data.logs.length) {
      logs.value.push(...data.logs)
      if (logs.value.length > 5000) logs.value.splice(0, logs.value.length - 5000)
    }
    nextOffset.value = data.nextOffset
    status.value = data.status
    exitCode.value = data.exitCode
    pollError.value = ''
    scrollLog()
    if (data.status !== 'running') finishRun()
  } catch (err) {
    pollError.value = err.message || '日志读取失败'
  } finally {
    polling = false
  }
}

function finishRun() {
  stopTimer()
  phase.value = 'done'
  emit('finished', { runId: runId.value, status: status.value })
  printNotification()
}

/** 通知占位：先打印到浏览器控制台，真实渠道后续接入 */
async function printNotification() {
  if (notificationPrinted) return
  notificationPrinted = true
  let notification = props.plan?.notification || planDetail.value?.notification
  if (!notification && props.projectId) {
    try {
      const detail = await queryPlanDetail(props.projectId, planId.value)
      notification = detail.notification
    } catch {
      notification = null
    }
  }
  const recipients = notification?.recipients || ''
  const channels = notification?.channels?.length
    ? notification.channels.join('、')
    : '无'
  console.log(`将通知 ${recipients || '（未配置接收人）'}（渠道：${channels}）`)
}

function scrollLog() {
  nextTick(() => {
    if (logRef.value) logRef.value.scrollTop = logRef.value.scrollHeight
  })
}

function close() {
  visible.value = false
}

onBeforeUnmount(stopTimer)
</script>

<template>
  <el-dialog
    v-model="visible"
    :title="`立即执行 · ${plan?.name || ''}`"
    width="800px"
    append-to-body
    :close-on-click-modal="false"
  >
    <template v-if="phase === 'form'">
      <el-alert type="warning" :closable="false" show-icon>
        <template #title>
          将按当前配置执行 {{ flowCount }} 个编排文件，环境是 {{ envText }}，策略是
          {{ strategyText }}
        </template>
      </el-alert>

      <el-form label-position="top" class="run-form">
        <el-form-item label="--project-dir（项目工作空间，只读）">
          <el-input :model-value="projectDir" readonly />
        </el-form-item>
        <el-form-item label="--plan-id（当前计划 ID，只读）">
          <el-input :model-value="planId" readonly />
        </el-form-item>
        <el-form-item label="--skills-dir">
          <el-input
            v-model="form.skillsDir"
            spellcheck="false"
            placeholder="默认 .aiqe/skills，相对项目工作空间解析"
          />
        </el-form-item>
        <el-form-item label="--system-prompt">
          <el-input v-model="form.systemPrompt" type="textarea" :rows="4" />
        </el-form-item>
      </el-form>

      <div class="run-command">
        <span class="run-command__label">执行命令</span>
        <code class="run-command__code">{{ commandPreview }}</code>
      </div>
    </template>

    <template v-else>
      <div class="run-status" :class="`is-${status}`">
        <span class="run-status__dot" />
        <strong>{{ statusText }}</strong>
        <span v-if="runId" class="run-status__meta mono">run-id：{{ runId }}</span>
        <span v-if="exitCode !== null" class="run-status__meta mono">
          exit-code：{{ exitCode }}
        </span>
      </div>

      <el-alert v-if="pollError" type="error" :closable="false" show-icon :title="pollError" />

      <pre ref="logRef" class="run-log">{{ logs.join('\n') || '等待执行器输出...' }}</pre>
    </template>

    <template #footer>
      <template v-if="phase === 'form'">
        <el-button @click="close">取消</el-button>
        <el-button type="primary" :loading="starting" @click="start">开始执行</el-button>
      </template>
      <template v-else>
        <span v-if="phase === 'running'" class="run-footer-tip">
          执行器运行中，关闭窗口不会中断执行
        </span>
        <el-button @click="close">关闭</el-button>
      </template>
    </template>
  </el-dialog>
</template>

<style scoped>
.run-form {
  margin-top: 16px;
}

.run-command {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 10px 12px;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--surface-2);
}

.run-command__label {
  color: var(--text-3);
  font-size: 12px;
}

.run-command__code {
  overflow-x: auto;
  color: var(--text-2);
  font-family: var(--mono);
  font-size: 12px;
  line-height: 1.7;
  white-space: pre;
}

.run-status {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
  padding: 10px 12px;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--surface-2);
  font-size: 13px;
}

.run-status__dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--accent);
}

.run-status.is-running .run-status__dot {
  animation: pulse 1.1s ease-in-out infinite;
}

.run-status.is-success .run-status__dot {
  background: var(--success);
}

.run-status.is-failed .run-status__dot {
  background: var(--danger);
}

.run-status__meta {
  color: var(--text-3);
  font-size: 11.5px;
}

.run-log {
  height: 340px;
  margin: 10px 0 0;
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

.run-footer-tip {
  margin-right: 12px;
  color: var(--text-3);
  font-size: 12px;
}

@keyframes pulse {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.35;
  }
}
</style>
