<script setup>
import { computed, nextTick, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import FunctionCodeEditor from './FunctionCodeEditor.vue'
import {
  createFunction,
  queryFunctionDetail,
  runFunction,
  updateFunction
} from '../services/dynfuncService'
import { loadEnvContext, queryEnvs } from '@/modules/testenv/services/envService'
import { buildFunctionFile } from '../services/codePreview'

const props = defineProps({
  visible: { type: Boolean, default: false },
  projectId: { type: [Number, String], default: '' },
  functionCode: { type: String, default: '' },
  initial: { type: Object, default: null },
  types: { type: Array, default: () => [] }
})

const emit = defineEmits(['update:visible', 'saved'])

const EMPTY_BODY = `# 输入参数已按「输入参数」配置自动注入为同名变量
# 环境变量可通过 context 字典读取
result = {
    "params": params,
    "env": context,
}

return result`

/** 示例代码：帮助用户快速了解上下文与参数用法 */
const SAMPLE_BODY = `"""示例函数：演示参数、环境变量与返回值的用法。

输入参数已按「输入参数」配置注入为同名变量，
环境变量统一从 context 字典读取。
"""
from datetime import datetime

result = {
    "greeting": "hello aiqe",
    "now": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    "env_keys": sorted(context.keys()),
}

return result`

const PARAM_TYPES = [
  { label: '字符串', value: 'string' },
  { label: '整数', value: 'integer' },
  { label: '小数', value: 'number' },
  { label: '布尔', value: 'boolean' },
  { label: '数组', value: 'array' },
  { label: '对象', value: 'object' }
]

const OUTPUT_TYPES = [...PARAM_TYPES, { label: '任意', value: 'any' }]

const formRef = ref(null)
const activeTab = ref('params')
const loading = ref(false)
const saving = ref(false)
/** 代码体展示模式：edit 编辑业务代码 / preview 预览完整文件 */
const codeMode = ref('edit')
/** 高亮语言；当前后端仅执行 Python */
const language = ref('python')

const form = reactive({
  code: '',
  type: '',
  name: '',
  description: '',
  enabled: true,
  params: [],
  outputs: [],
  body: EMPTY_BODY
})

const rules = {
  code: [
    { required: true, message: '请输入函数代码', trigger: 'blur' },
    {
      pattern: /^[A-Za-z0-9_]+$/,
      message: '仅允许英文字母、数字、下划线，将作为文件名',
      trigger: 'blur'
    }
  ],
  type: [{ required: true, message: '请选择函数类型', trigger: 'change' }],
  name: [{ required: true, message: '请输入函数名称', trigger: 'blur' }]
}

const isEdit = computed(() => Boolean(props.functionCode))

/** 代码体标记：保存时只取业务代码区域，外层入口由系统重新生成 */
const BODY_BEGIN = '# >>> AIQE-BODY-BEGIN'
const BODY_END = '# <<< AIQE-BODY-END'

/** 编辑器中的完整文件草稿：编辑与预览共用同一份内容 */
const fileDraft = ref('')

/** 从完整文件中提取业务代码，缺少标记时返回 null */
function extractBody(text) {
  const lines = String(text || '').split('\n')
  const start = lines.findIndex((line) => line.trim() === BODY_BEGIN)
  const end = start >= 0 ? lines.findIndex((line, index) => index > start && line.trim() === BODY_END) : -1
  if (start < 0 || end < 0) return null
  return lines
    .slice(start + 1, end)
    .map((line) => (line.startsWith('    ') ? line.slice(4) : line))
    .join('\n')
}

/** 随表单字段变化重建完整文件，保留当前业务代码 */
function refreshDraft() {
  const body = extractBody(fileDraft.value)
  if (body !== null) form.body = body
  fileDraft.value = buildFunctionFile({ ...form, body: form.body })
}

const envs = ref([])
const selectedEnv = ref('')
const envVars = ref({})
const envLoading = ref(false)
const testRunning = ref(false)
const testResult = ref(null)
const testError = ref('')
/** 调试控制台当前 Tab：stdout / stderr */
const consoleTab = ref('stdout')
/** 本次执行时间点，用于结果卡片右上角展示 */
const runAt = ref('')
/** 保存时自动试运行一次 */
const runAfterSave = ref(false)

const prettyResult = computed(() =>
  testResult.value ? JSON.stringify(testResult.value.result, null, 2) : ''
)

/** 环境变量表格数据：保持接口返回顺序 */
const envVarRows = computed(() =>
  Object.entries(envVars.value).map(([key, value]) => ({ key, value }))
)

/** 调试控制台当前输出；执行失败时在 stderr 展示错误信息 */
const consoleText = computed(() => {
  if (testError.value) {
    return consoleTab.value === 'stderr' ? `[ERROR] ${testError.value}` : '（无输出）'
  }
  if (!testResult.value) return ''
  const text = consoleTab.value === 'stderr' ? testResult.value.stderr : testResult.value.stdout
  return text || '（无输出）'
})

function defaultType() {
  return props.types[0]?.name || ''
}

function resetForm() {
  Object.assign(form, {
    code: '',
    type: defaultType(),
    name: '',
    description: '',
    enabled: true,
    params: [],
    outputs: [],
    body: EMPTY_BODY
  })
}

async function loadDetail() {
  loading.value = true
  try {
    const detail = await queryFunctionDetail(props.projectId, props.functionCode)
    Object.assign(form, {
      code: detail.code,
      type: detail.type,
      name: detail.name,
      description: detail.description,
      enabled: detail.enabled,
      params: detail.params.map((item) => ({ ...item })),
      outputs: detail.outputs.map((item) => ({ ...item })),
      body: detail.body
    })
  } catch (err) {
    ElMessage.error(err.message || '函数详情加载失败')
    emit('update:visible', false)
  } finally {
    loading.value = false
  }
}

async function loadEnvs() {
  if (!props.projectId) return
  try {
    const items = await queryEnvs(props.projectId)
    envs.value = items
    if (!items.some((item) => item.key === selectedEnv.value)) {
      selectedEnv.value = items.find((item) => item.isDefault)?.key || items[0]?.key || ''
    }
    loadEnvVars()
  } catch {
    envs.value = []
  }
}

/** 加载所选环境的变量结构，用于展示「已注入 _context」的上下文 */
async function loadEnvVars() {
  envVars.value = {}
  if (!selectedEnv.value || !props.projectId) return
  envLoading.value = true
  try {
    envVars.value = await loadEnvContext(props.projectId, selectedEnv.value)
  } catch {
    envVars.value = {}
  } finally {
    envLoading.value = false
  }
}

/** 敏感变量只展示首尾字符，避免在弹窗中泄露明文 */
function maskValue(key, value) {
  const text = String(value ?? '')
  if (!/(password|passwd|pwd|secret|token|key)/i.test(key)) return text || '—'
  if (text.length <= 2) return '****'
  return `${text[0]}****${text[text.length - 1]}`
}

watch(selectedEnv, () => loadEnvVars())

watch(
  () => props.visible,
  async (visible) => {
    if (!visible) return
    // 先清空草稿，避免加载详情时被上一次的草稿覆盖
    fileDraft.value = ''
    activeTab.value = 'params'
    testResult.value = null
    testError.value = ''
    await nextTick()
    formRef.value?.clearValidate()

    if (props.functionCode) {
      await loadDetail()
    } else {
      resetForm()
      if (props.initial) {
        Object.assign(form, {
          code: props.initial.code || '',
          type: props.initial.type || defaultType(),
          name: props.initial.name || '',
          description: props.initial.description || '',
          enabled: true,
          params: [],
          outputs: [],
          body: props.initial.body || EMPTY_BODY
        })
      }
    }
    fileDraft.value = buildFunctionFile(form)
    loadEnvs()
  }
)

function addParam() {
  form.params.push({
    code: '',
    name: '',
    type: 'string',
    required: false,
    default: '',
    description: '',
    testValue: ''
  })
}

function removeParam(index) {
  form.params.splice(index, 1)
}

function addOutput() {
  form.outputs.push({ key: '', name: '', type: 'string', description: '' })
}

function removeOutput(index) {
  form.outputs.splice(index, 1)
}

/** 插入示例代码；已有自定义代码时先确认，避免覆盖 */
async function insertSample() {
  if (form.body.trim() && form.body.trim() !== EMPTY_BODY.trim()) {
    try {
      await ElMessageBox.confirm('示例代码会覆盖当前代码体，确定继续？', '插入示例代码', {
        type: 'warning',
        confirmButtonText: '覆盖',
        cancelButtonText: '取消'
      })
    } catch {
      return
    }
  }
  form.body = SAMPLE_BODY
  fileDraft.value = buildFunctionFile(form)
  codeMode.value = 'edit'
}

/** 代码体编辑时同步业务代码，供保存与其他字段联动使用 */
watch(fileDraft, (text) => {
  const body = extractBody(text)
  if (body !== null) form.body = body
})

/** 基本信息、参数、输出变化时同步刷新完整文件中的元数据与参数注入 */
watch(
  () => [
    form.code,
    form.name,
    form.description,
    form.enabled,
    JSON.stringify(form.params),
    JSON.stringify(form.outputs)
  ],
  () => {
    if (props.visible && fileDraft.value) refreshDraft()
  }
)

/** 保存前做参数/输出的前端基础校验，语法与安全校验由后端负责 */
function validateExtra() {
  if (!form.body.trim()) {
    ElMessage.warning('代码体不能为空')
    return false
  }

  const paramCodes = form.params.map((item) => (item.code || '').trim())
  if (paramCodes.some((code) => !code)) {
    ElMessage.warning('输入参数的参数代码不能为空')
    return false
  }
  if (paramCodes.some((code) => !/^[A-Za-z_][A-Za-z0-9_]*$/.test(code))) {
    ElMessage.warning('参数代码需为合法标识符，仅允许字母、数字、下划线且不能以数字开头')
    return false
  }
  if (new Set(paramCodes).size !== paramCodes.length) {
    ElMessage.warning('输入参数代码不能重复')
    return false
  }

  const outputKeys = form.outputs.map((item) => (item.key || '').trim())
  if (outputKeys.some((key) => !key)) {
    ElMessage.warning('输出标识不能为空')
    return false
  }
  if (new Set(outputKeys).size !== outputKeys.length) {
    ElMessage.warning('输出标识不能重复')
    return false
  }
  return true
}

async function handleSave() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  const body = extractBody(fileDraft.value)
  if (body === null) {
    ElMessage.error('代码体缺少 AIQE-BODY-BEGIN / AIQE-BODY-END 标记，请恢复后再保存')
    return
  }
  form.body = body
  if (!validateExtra()) return

  const payload = {
    type: form.type,
    name: form.name.trim(),
    description: form.description.trim(),
    enabled: form.enabled,
    params: form.params,
    outputs: form.outputs,
    body: form.body
  }

  saving.value = true
  try {
    if (isEdit.value) {
      await updateFunction(props.projectId, props.functionCode, payload)
    } else {
      await createFunction(props.projectId, { code: form.code.trim(), ...payload })
    }
    ElMessage.success(isEdit.value ? '函数已更新' : '函数已创建')
    if (runAfterSave.value) {
      const code = isEdit.value ? props.functionCode : form.code.trim()
      try {
        await runFunction(props.projectId, code, {
          envKey: selectedEnv.value,
          params: testParams.value
        })
        ElMessage.success('保存成功，单测执行通过')
      } catch (err) {
        ElMessage.error(`保存成功，但单测执行失败：${err.message || '未知错误'}`)
      }
    }
    emit('update:visible', false)
    emit('saved')
  } catch (err) {
    ElMessage.error(err.message || '函数保存失败')
  } finally {
    saving.value = false
  }
}

function coerceValue(raw, type) {
  if (type === 'integer') {
    const value = Number(raw)
    return Number.isNaN(value) ? raw : Math.trunc(value)
  }
  if (type === 'number') {
    const value = Number(raw)
    return Number.isNaN(value) ? raw : value
  }
  if (type === 'boolean') {
    return ['true', '1', 'yes', 'on'].includes(String(raw).toLowerCase())
  }
  if (type === 'array' || type === 'object') {
    try {
      return JSON.parse(raw)
    } catch {
      return raw
    }
  }
  return raw
}

/** 测试参数：优先取测试值，为空时回退默认值 */
const testParams = computed(() => {
  const result = {}
  form.params.forEach((param) => {
    if (!param.code) return
    const raw = param.testValue !== '' ? param.testValue : param.default
    if (raw === '' && !param.required) return
    result[param.code] = coerceValue(raw, param.type)
  })
  return result
})

async function runTest() {
  if (!isEdit.value) {
    ElMessage.warning('请先保存函数后再执行测试')
    return
  }

  const missing = form.params.find(
    (param) => param.required && !param.testValue && !param.default
  )
  if (missing) {
    ElMessage.warning(`请填写必填参数的测试值：${missing.code}`)
    return
  }

  testRunning.value = true
  testError.value = ''
  testResult.value = null
  consoleTab.value = 'stdout'
  try {
    testResult.value = await runFunction(props.projectId, props.functionCode, {
      envKey: selectedEnv.value,
      params: testParams.value
    })
    runAt.value = new Date().toLocaleTimeString('zh-CN', { hour12: false })
  } catch (err) {
    testError.value = err.message || '函数执行失败'
    runAt.value = new Date().toLocaleTimeString('zh-CN', { hour12: false })
  } finally {
    testRunning.value = false
  }
}

function close() {
  emit('update:visible', false)
}
</script>

<template>
  <el-dialog
    :model-value="visible"
    :title="isEdit ? '编辑动态函数' : '新增动态函数'"
    width="980px"
    top="5vh"
    class="fn-editor-dialog"
    :close-on-click-modal="false"
    append-to-body
    @update:model-value="emit('update:visible', $event)"
  >
    <div v-loading="loading" class="fn-editor">
      <el-form ref="formRef" :model="form" :rules="rules" label-position="top">
        <div class="fn-section">
          <div class="fn-section__head">
            <span class="fn-section__title">
              <el-icon><Document /></el-icon>
              基本信息
            </span>
            <span class="fn-section__switch">
              <span class="fn-field-hint">{{ form.enabled ? '启用后可被流程调用' : '禁用后不可执行' }}</span>
              <el-switch v-model="form.enabled" size="small" />
            </span>
          </div>

          <div class="fn-form-grid fn-form-grid--3">
            <el-form-item label="函数代码" prop="code">
              <el-input
                v-model="form.code"
                :disabled="isEdit"
                placeholder="例如 gen_phone"
                maxlength="64"
                class="mono"
              />
              <div class="fn-field-hint">仅允许英文字母、数字、下划线，将作为文件名（项目内唯一）</div>
            </el-form-item>

            <el-form-item label="函数类型" prop="type">
              <el-select v-model="form.type" placeholder="请选择函数类型" style="width: 100%">
                <el-option
                  v-for="item in types"
                  :key="item.name"
                  :label="`${item.name}（${item.count}）`"
                  :value="item.name"
                />
              </el-select>
              <div v-if="!types.length" class="fn-field-hint">请先在左侧新增函数类型</div>
            </el-form-item>

            <el-form-item label="函数名称" prop="name">
              <el-input v-model="form.name" placeholder="例如 生成测试手机号" maxlength="50" />
            </el-form-item>
          </div>

          <el-form-item label="函数说明" class="fn-form-item--tight">
            <el-input
              v-model="form.description"
              type="textarea"
              :rows="2"
              maxlength="500"
              show-word-limit
              placeholder="说明函数的用途、适用场景与注意事项"
            />
          </el-form-item>
        </div>

        <el-tabs v-model="activeTab" class="fn-tabs">
          <el-tab-pane label="输入参数" name="params">
            <div class="fn-tab-bar">
              <span class="fn-tab-hint">
                参数代码会自动注入执行入口，代码体中可直接使用同名变量。
              </span>
              <el-button size="small" @click="addParam">
                <el-icon><Plus /></el-icon>
                新增参数
              </el-button>
            </div>

            <el-table :data="form.params" size="small" class="fn-edit-table" max-height="330">
              <el-table-column label="参数代码" width="130">
                <template #default="{ row }">
                  <el-input v-model="row.code" size="small" placeholder="user_id" class="mono" />
                </template>
              </el-table-column>
              <el-table-column label="名称" width="120">
                <template #default="{ row }">
                  <el-input v-model="row.name" size="small" placeholder="用户ID" />
                </template>
              </el-table-column>
              <el-table-column label="类型" width="110">
                <template #default="{ row }">
                  <el-select v-model="row.type" size="small">
                    <el-option
                      v-for="item in PARAM_TYPES"
                      :key="item.value"
                      :label="item.label"
                      :value="item.value"
                    />
                  </el-select>
                </template>
              </el-table-column>
              <el-table-column label="必填" width="70" align="center">
                <template #default="{ row }">
                  <el-switch v-model="row.required" size="small" />
                </template>
              </el-table-column>
              <el-table-column label="默认值" width="120">
                <template #default="{ row }">
                  <el-input v-model="row.default" size="small" placeholder="可空" />
                </template>
              </el-table-column>
              <el-table-column label="说明" min-width="160">
                <template #default="{ row }">
                  <el-input v-model="row.description" size="small" placeholder="参数用途" />
                </template>
              </el-table-column>
              <el-table-column label="测试值" width="130">
                <template #default="{ row }">
                  <el-input v-model="row.testValue" size="small" placeholder="用于测试" />
                </template>
              </el-table-column>
              <el-table-column label="操作" width="64" align="center">
                <template #default="{ $index }">
                  <el-button link type="danger" size="small" @click="removeParam($index)">
                    删除
                  </el-button>
                </template>
              </el-table-column>
              <template #empty>
                <div class="empty">
                  <span class="empty__icon">
                    <el-icon :size="20"><Grid /></el-icon>
                  </span>
                  <strong>NO PARAM</strong>
                  <span>暂无输入参数，点击「新增参数」添加。</span>
                </div>
              </template>
            </el-table>
          </el-tab-pane>

          <el-tab-pane label="代码体" name="code">
            <div class="fn-code-toolbar">
              <div class="fn-code-toolbar__left">
                <el-radio-group v-model="codeMode" size="small">
                  <el-radio-button value="edit">编辑</el-radio-button>
                  <el-radio-button value="preview">预览</el-radio-button>
                </el-radio-group>
                <el-button link type="primary" size="small" @click="insertSample">
                  <el-icon><DocumentCopy /></el-icon>
                  示例代码
                </el-button>
                <span class="fn-code-toolbar__hint">
                  点击填入示例函数（可在此基础上修改）
                </span>
              </div>
              <el-select
                v-model="language"
                size="small"
                class="fn-code-lang"
                disabled
                title="当前后端仅支持 Python"
              >
                <el-option label="Python" value="python" />
              </el-select>
            </div>

            <FunctionCodeEditor
              v-model="fileDraft"
              :language="language"
              :mode="codeMode"
            />
            <div class="fn-code-foot">
              编辑与预览展示同一份完整文件（元数据头 + 标准执行入口
              <code>execute(env_context, params)</code> + 业务代码）。保存时只提取业务代码区域，
              元数据头与执行入口由表单配置自动生成；输入参数按配置注入为同名变量，环境变量通过
              <code>context</code> 读取。
            </div>
          </el-tab-pane>

          <el-tab-pane label="输出参数" name="outputs">
            <div class="fn-tab-bar">
              <span class="fn-tab-hint">声明函数返回值结构，便于后续流程引用输出字段。</span>
              <el-button size="small" @click="addOutput">
                <el-icon><Plus /></el-icon>
                新增输出
              </el-button>
            </div>

            <el-table :data="form.outputs" size="small" class="fn-edit-table" max-height="330">
              <el-table-column label="输出标识" width="160">
                <template #default="{ row }">
                  <el-input v-model="row.key" size="small" placeholder="phone" class="mono" />
                </template>
              </el-table-column>
              <el-table-column label="名称" width="160">
                <template #default="{ row }">
                  <el-input v-model="row.name" size="small" placeholder="手机号" />
                </template>
              </el-table-column>
              <el-table-column label="类型" width="130">
                <template #default="{ row }">
                  <el-select v-model="row.type" size="small">
                    <el-option
                      v-for="item in OUTPUT_TYPES"
                      :key="item.value"
                      :label="item.label"
                      :value="item.value"
                    />
                  </el-select>
                </template>
              </el-table-column>
              <el-table-column label="说明" min-width="240">
                <template #default="{ row }">
                  <el-input v-model="row.description" size="small" placeholder="输出字段说明" />
                </template>
              </el-table-column>
              <el-table-column label="操作" width="64" align="center">
                <template #default="{ $index }">
                  <el-button link type="danger" size="small" @click="removeOutput($index)">
                    删除
                  </el-button>
                </template>
              </el-table-column>
              <template #empty>
                <div class="empty">
                  <span class="empty__icon">
                    <el-icon :size="20"><Grid /></el-icon>
                  </span>
                  <strong>NO OUTPUT</strong>
                  <span>暂无输出声明，点击「新增输出」添加。</span>
                </div>
              </template>
            </el-table>
          </el-tab-pane>

          <el-tab-pane label="测试" name="test">
            <div class="fn-test__bar">
              <div class="fn-test__bar-left">
                <el-select
                  v-model="selectedEnv"
                  size="small"
                  placeholder="选择环境变量上下文"
                  class="fn-test__env"
                  clearable
                >
                  <el-option
                    v-for="item in envs"
                    :key="item.key"
                    :label="`${item.name}（${item.key}）`"
                    :value="item.key"
                  />
                </el-select>
                <el-button size="small" type="primary" :loading="testRunning" @click="runTest">
                  <el-icon><VideoPlay /></el-icon>
                  执行测试
                </el-button>
                <span class="fn-test__hint">测试执行的是已保存版本，修改后请先保存。</span>
              </div>
              <span class="fn-test__tag mono">env: {{ selectedEnv || 'none' }}</span>
            </div>

            <div class="fn-test__grid">
              <div class="fn-test__col">
                <div class="fn-test__title">输入参数</div>
                <el-table
                  :data="form.params"
                  size="small"
                  class="fn-edit-table fn-test__table"
                  max-height="210"
                >
                  <el-table-column prop="code" label="参数代码" width="130" />
                  <el-table-column label="类型" width="90">
                    <template #default="{ row }">
                      {{ PARAM_TYPES.find((item) => item.value === row.type)?.label || row.type }}
                    </template>
                  </el-table-column>
                  <el-table-column label="测试值" min-width="150">
                    <template #default="{ row }">
                      <el-input v-model="row.testValue" size="small" placeholder="留空时使用默认值" />
                    </template>
                  </el-table-column>
                  <el-table-column label="默认值" width="110">
                    <template #default="{ row }">
                      <span class="mono">{{ row.default || '—' }}</span>
                    </template>
                  </el-table-column>
                  <template #empty>
                    <div class="empty fn-test__empty">
                      <span class="empty__icon">
                        <el-icon :size="20"><VideoPlay /></el-icon>
                      </span>
                      <strong>NO PARAM</strong>
                    </div>
                  </template>
                </el-table>

                <div class="fn-test__title">环境变量（已注入 _context）</div>
                <el-table
                  v-loading="envLoading"
                  :data="envVarRows"
                  size="small"
                  class="fn-edit-table fn-test__table"
                  max-height="210"
                >
                  <el-table-column type="index" label="#" width="48" />
                  <el-table-column prop="key" label="变量名" min-width="150">
                    <template #default="{ row }">
                      <span class="mono">{{ row.key }}</span>
                    </template>
                  </el-table-column>
                  <el-table-column label="值（敏感项已脱敏）" min-width="170">
                    <template #default="{ row }">
                      <span class="mono">{{ maskValue(row.key, row.value) }}</span>
                    </template>
                  </el-table-column>
                  <template #empty>
                    <div class="empty fn-test__empty">
                      <strong>NO VARIABLE</strong>
                    </div>
                  </template>
                </el-table>
              </div>

              <div class="fn-test__col">
                <div class="fn-test__title">执行结果</div>
                <div v-if="testError" class="fn-test__card fn-test__card--error">
                  <div class="fn-test__card-head">
                    <span class="fn-test__status fn-test__status--error">执行失败</span>
                    <span class="fn-test__time mono">{{ runAt }}</span>
                  </div>
                  <p class="fn-test__error">{{ testError }}</p>
                </div>
                <div v-else-if="testResult" class="fn-test__card">
                  <div class="fn-test__card-head">
                    <span class="fn-test__status">执行成功</span>
                    <span class="fn-test__time mono">{{ runAt }}</span>
                  </div>
                  <div class="fn-test__meta mono">
                    耗时 {{ testResult.durationMs }} ms · 环境变量
                    {{ Object.keys(testResult.envContext || {}).length }} 个
                  </div>
                  <pre class="fn-test__result">{{ prettyResult }}</pre>
                </div>
                <div v-else class="fn-test__card fn-test__card--empty">
                  执行后可在此查看返回结果。
                </div>

                <div class="fn-test__title">调试控制台</div>
                <div class="fn-test__console">
                  <div class="fn-test__console-tabs">
                    <button
                      type="button"
                      :class="{ 'is-active': consoleTab === 'stdout' }"
                      @click="consoleTab = 'stdout'"
                    >
                      stdout
                    </button>
                    <button
                      type="button"
                      :class="{ 'is-active': consoleTab === 'stderr' }"
                      @click="consoleTab = 'stderr'"
                    >
                      stderr
                    </button>
                  </div>
                  <pre class="fn-test__console-body">{{ consoleText || '执行后可在此查看输出' }}</pre>
                </div>
              </div>
            </div>
          </el-tab-pane>
        </el-tabs>
      </el-form>
    </div>

    <template #footer>
      <div class="fn-dialog-footer">
        <span class="fn-dialog-footer__hint">
          <span class="fn-dot" />
          保存前会对代码做基础安全 + 语法校验，非法内容将被拒绝
        </span>
        <div class="fn-dialog-footer__actions">
          <el-checkbox v-model="runAfterSave" size="small" class="fn-dialog-footer__check">
            保存时跑单测
          </el-checkbox>
          <el-button @click="close">取消</el-button>
          <el-button type="primary" :loading="saving" @click="handleSave">保存</el-button>
        </div>
      </div>
    </template>
  </el-dialog>
</template>
