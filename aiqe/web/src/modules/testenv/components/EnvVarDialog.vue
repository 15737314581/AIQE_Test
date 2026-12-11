<script setup>
import { computed, nextTick, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  batchCreateEnvVariables,
  createEnvVariable,
  deleteEnvVariable,
  queryEnvVariables,
  reloadEnvVariables,
  updateEnvVariable
} from '../services/envService'

/**
 * 环境变量配置弹窗
 * - 变量按环境独立存储，新增/删除会自动同步到项目其他环境
 * - 变量值只影响当前环境，说明属于变量结构会同步
 */
const props = defineProps({
  visible: { type: Boolean, default: false },
  projectId: { type: [Number, String], required: true },
  env: { type: Object, default: null }
})

const emit = defineEmits(['update:visible', 'changed'])

const dialogVisible = computed({
  get: () => props.visible,
  set: (value) => emit('update:visible', value)
})

const title = computed(() => `环境变量配置 · ${props.env?.name || props.env?.key || ''}`)

const loading = ref(false)
const rows = ref([])
// 按变量 Key / 说明 / 值过滤
const keyword = ref('')

const filteredRows = computed(() => {
  const query = keyword.value.trim().toLowerCase()
  if (!query) return rows.value
  return rows.value.filter((row) =>
    [row.key, row.description, row.value].some((field) =>
      String(field ?? '').toLowerCase().includes(query)
    )
  )
})

async function load() {
  if (!props.env?.key) return
  loading.value = true
  try {
    rows.value = await queryEnvVariables(props.projectId, props.env.key)
  } catch (err) {
    ElMessage.error(err.message || '环境变量加载失败')
  } finally {
    loading.value = false
  }
}

/** 重新从磁盘加载，适用于手工编辑 env_var.yaml 后的刷新 */
async function handleReload() {
  if (!props.env?.key) return
  loading.value = true
  try {
    rows.value = await reloadEnvVariables(props.projectId, props.env.key)
    ElMessage.success('变量已重新加载')
  } catch (err) {
    ElMessage.error(err.message || '变量加载失败')
  } finally {
    loading.value = false
  }
}

watch(
  () => props.visible,
  (value) => {
    if (value) load()
  }
)

watch(
  () => props.env?.key,
  () => {
    if (props.visible) load()
  }
)

function notifyChanged() {
  emit('changed')
}

/* ---------- 新增 / 编辑变量 ---------- */

const editorVisible = ref(false)
const editing = ref(false)
const formRef = ref(null)
const form = reactive({ key: '', description: '', value: '' })

const rules = {
  key: [
    { required: true, message: '请输入变量 Key', trigger: 'blur' },
    {
      pattern: /^[A-Za-z_][A-Za-z0-9_.-]*$/,
      message: '需以字母或下划线开头，仅允许字母、数字、下划线、点与短横线',
      trigger: 'blur'
    }
  ]
}

function openCreate() {
  editing.value = false
  Object.assign(form, { key: '', description: '', value: '' })
  editorVisible.value = true
  nextTick(() => formRef.value?.clearValidate())
}

function openEdit(row) {
  editing.value = true
  Object.assign(form, { key: row.key, description: row.description, value: row.value })
  editorVisible.value = true
  nextTick(() => formRef.value?.clearValidate())
}

async function submitEditor() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  try {
    if (editing.value) {
      // Key 是变量标识，编辑时不可修改
      await updateEnvVariable(props.projectId, props.env.key, form.key, {
        description: form.description,
        value: form.value
      })
      ElMessage.success('变量已更新')
    } else {
      await createEnvVariable(props.projectId, props.env.key, {
        key: form.key,
        description: form.description,
        value: form.value
      })
      ElMessage.success('变量已新增，其他环境已同步该变量 Key')
    }
    editorVisible.value = false
    await load()
    notifyChanged()
  } catch (err) {
    ElMessage.error(err.message || '保存失败')
  }
}

/* ---------- 批量新增 ---------- */

const batchVisible = ref(false)
const batchText = ref('')
const batchLoading = ref(false)

function openBatch() {
  batchText.value = ''
  batchVisible.value = true
}

/** 每行格式：变量Key,说明,变量值（值中的逗号会原样保留） */
function parseBatch(text) {
  return (text || '')
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter((line) => line && !line.startsWith('#'))
    .map((line) => {
      const parts = line.split(/[,，]/)
      return {
        key: (parts[0] || '').trim(),
        description: (parts[1] || '').trim(),
        value: (parts.slice(2).join(',') || '').trim()
      }
    })
}

async function submitBatch() {
  const variables = parseBatch(batchText.value)
  if (!variables.length) {
    ElMessage.warning('请按「变量Key,说明,变量值」格式填写，每行一个变量')
    return
  }
  const invalid = variables.find((item) => !/^[A-Za-z_][A-Za-z0-9_.-]*$/.test(item.key))
  if (invalid) {
    ElMessage.warning(`变量 Key 不合法：${invalid.key || '（空）'}`)
    return
  }

  batchLoading.value = true
  try {
    await batchCreateEnvVariables(props.projectId, props.env.key, variables)
    ElMessage.success(`已新增 ${variables.length} 个变量`)
    batchVisible.value = false
    await load()
    notifyChanged()
  } catch (err) {
    ElMessage.error(err.message || '批量新增失败')
  } finally {
    batchLoading.value = false
  }
}

/* ---------- 删除变量 ---------- */

async function handleDelete(row) {
  try {
    await ElMessageBox.confirm(
      `确定删除变量「${row.key}」？该变量会从项目所有环境中移除。`,
      '删除确认',
      { confirmButtonText: '删除', cancelButtonText: '取消', type: 'warning' }
    )
  } catch {
    return
  }

  try {
    await deleteEnvVariable(props.projectId, props.env.key, row.key)
    ElMessage.success('变量已删除，其他环境已同步移除')
    await load()
    notifyChanged()
  } catch (err) {
    ElMessage.error(err.message || '删除失败')
  }
}
</script>

<template>
  <el-dialog
    v-model="dialogVisible"
    :title="title"
    width="820px"
    append-to-body
    :close-on-click-modal="false"
  >
    <div class="env-var-bar">
      <el-input
        v-model="keyword"
        class="env-var-search"
        size="small"
        placeholder="搜索 Key / 说明 / 值"
        clearable
      >
        <template #prefix>
          <el-icon><Search /></el-icon>
        </template>
      </el-input>
      <div class="env-var-bar__actions">
        <el-button size="small" :loading="loading" @click="handleReload">刷新</el-button>
        <el-button size="small" @click="openBatch">批量新增</el-button>
        <el-button size="small" type="primary" @click="openCreate">新增变量</el-button>
      </div>
    </div>
    <p class="env-var-bar__hint">
      <span class="mono">ENV {{ env?.key }}</span>
      新增/删除变量会自动同步到项目其他环境，变量值各环境独立。
    </p>

    <el-table
      v-loading="loading"
      :data="filteredRows"
      size="small"
      max-height="430"
      class="env-var-table"
    >
      <el-table-column prop="key" label="变量 Key" min-width="150">
        <template #default="{ row }">
          <span class="mono">{{ row.key }}</span>
        </template>
      </el-table-column>
      <el-table-column prop="description" label="说明" min-width="180" show-overflow-tooltip />
      <el-table-column label="变量值" min-width="220">
        <template #default="{ row }">
          <span class="mono env-var-table__value">{{ row.value || '—' }}</span>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="120" align="right">
        <template #default="{ row }">
          <el-button link type="primary" size="small" @click="openEdit(row)">编辑</el-button>
          <el-button link type="danger" size="small" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
      <template #empty>
        <div class="empty">
          <span class="empty__icon">
            <el-icon :size="20"><Connection /></el-icon>
          </span>
          <strong>{{ keyword ? 'NO MATCH' : 'NO VARIABLE' }}</strong>
          <span>
            {{
              keyword
                ? '没有匹配的变量，试试其他关键词。'
                : '暂无变量，点击右上角「新增变量」开始配置。'
            }}
          </span>
        </div>
      </template>
    </el-table>

    <el-dialog
      v-model="editorVisible"
      :title="editing ? '编辑变量' : '新增变量'"
      width="480px"
      append-to-body
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-position="top">
        <el-form-item label="变量 Key" prop="key">
          <el-input
            v-model="form.key"
            :disabled="editing"
            maxlength="100"
            placeholder="例如 Host、Token"
            spellcheck="false"
          />
        </el-form-item>
        <el-form-item label="说明">
          <el-input v-model="form.description" maxlength="500" placeholder="选填，说明变量用途" />
        </el-form-item>
        <el-form-item label="变量值">
          <el-input
            v-model="form.value"
            type="textarea"
            :rows="3"
            maxlength="5000"
            placeholder="当前环境下的变量值"
            spellcheck="false"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editorVisible = false">取消</el-button>
        <el-button type="primary" @click="submitEditor">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="batchVisible" title="批量新增变量" width="620px" append-to-body>
      <p class="dialog-hint">
        每行一个变量，格式为「变量Key,说明,变量值」，例如：<span class="mono">Host,接口域名,https://api.demo.com</span>
      </p>
      <el-input
        v-model="batchText"
        type="textarea"
        :rows="10"
        spellcheck="false"
        placeholder="Host,接口域名,https://api.demo.com&#10;Token,登录令牌,&#10;Timeout,请求超时,15"
      />
      <template #footer>
        <el-button @click="batchVisible = false">取消</el-button>
        <el-button type="primary" :loading="batchLoading" @click="submitBatch">提交</el-button>
      </template>
    </el-dialog>
  </el-dialog>
</template>
