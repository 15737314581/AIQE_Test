<template>
  <div class="page">
    <PageHeader
      title="模型中心"
      subtitle="维护平台可用的模型配置；Key 仅脱敏展示，编辑时留空表示不修改。"
      inline-subtitle
    >
      <span v-if="defaultModel" class="badge badge--ok">
        <i class="badge__dot"></i>
        默认：{{ defaultModel.name }}
      </span>
    </PageHeader>

    <div class="panel">
      <div class="toolbar">
        <span class="toolbar__title">模型列表</span>
        <span class="toolbar__spacer"></span>
        <el-button :loading="loading" @click="load">
          <el-icon><Refresh /></el-icon>
          刷新
        </el-button>
        <el-button type="primary" @click="openCreate">
          <el-icon><Plus /></el-icon>
          新增模型
        </el-button>
      </div>

      <el-table v-loading="loading" :data="models" style="width: 100%">
        <el-table-column prop="name" label="名称" min-width="140" show-overflow-tooltip>
          <template #default="{ row }">
            <span class="cell-strong">{{ row.name }}</span>
          </template>
        </el-table-column>

        <el-table-column label="接口类型" width="150">
          <template #default="{ row }">{{ providerLabel(row.provider) }}</template>
        </el-table-column>

        <el-table-column prop="modelCode" label="模型代码" min-width="150">
          <template #default="{ row }">
            <span class="mono">{{ row.modelCode }}</span>
          </template>
        </el-table-column>

        <el-table-column prop="baseUrl" label="URL" min-width="220" show-overflow-tooltip>
          <template #default="{ row }">
            <span class="mono muted">{{ row.baseUrl }}</span>
          </template>
        </el-table-column>

        <el-table-column prop="keyMasked" label="Key" width="150">
          <template #default="{ row }">
            <span class="mono muted">{{ row.keyMasked }}</span>
          </template>
        </el-table-column>

        <el-table-column label="是否默认" width="110" align="center">
          <template #default="{ row }">
            <span
              class="status-tag"
              :class="row.isDefault ? 'status-tag--on' : 'status-tag--off'"
            >
              {{ row.isDefault ? '默认' : '—' }}
            </span>
          </template>
        </el-table-column>

        <el-table-column prop="updatedAt" label="更新时间" width="150">
          <template #default="{ row }">
            <span class="mono muted">{{ row.updatedAt }}</span>
          </template>
        </el-table-column>

        <el-table-column label="操作" width="250" fixed="right">
          <template #default="{ row }">
            <div class="row-actions row-actions--btns">
              <el-button size="small" plain @click="openEdit(row)">编辑</el-button>
              <el-button size="small" plain :disabled="row.isDefault" @click="handleSetDefault(row)">
                设为默认
              </el-button>
              <el-button size="small" type="danger" plain @click="handleDelete(row)">删除</el-button>
            </div>
          </template>
        </el-table-column>

        <template #empty>
          <div class="table-empty">暂无模型，点击右上角「新增模型」开始配置</div>
        </template>
      </el-table>
    </div>

    <el-dialog
      v-model="dialogVisible"
      :title="editingId === null ? '新增模型' : '编辑模型'"
      width="600px"
      append-to-body
      class="model-dialog"
    >
      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-width="96px"
        label-position="right"
        class="model-form"
      >
        <el-form-item label="名称" prop="name">
          <el-input v-model="form.name" maxlength="100" show-word-limit placeholder="例如：GPT-4" />
        </el-form-item>

        <el-form-item label="接口类型" prop="provider">
          <el-select v-model="form.provider" placeholder="请选择接口类型" style="width: 100%">
            <el-option
              v-for="option in PROVIDER_OPTIONS"
              :key="option.value"
              :label="option.label"
              :value="option.value"
            />
          </el-select>
        </el-form-item>

        <el-form-item label="模型代码" prop="modelCode">
          <el-input
            v-model="form.modelCode"
            maxlength="100"
            show-word-limit
            placeholder="例如：gpt-4"
          />
        </el-form-item>

        <el-form-item label="URL" prop="baseUrl">
          <el-input
            v-model="form.baseUrl"
            maxlength="255"
            placeholder="例如：https://api.openai.com/v1"
          />
        </el-form-item>

        <el-form-item label="Key" prop="apiKey">
          <el-input
            v-model="form.apiKey"
            type="password"
            maxlength="255"
            show-password
            :placeholder="keyPlaceholder"
          />
          <div class="form-hint">密钥仅保存在后端，页面上只做脱敏展示。</div>
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submit">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import PageHeader from '@/components/PageHeader.vue'
import {
  createModel,
  deleteModel,
  listModels,
  setDefaultModel,
  updateModel
} from '../services/modelService'

const PROVIDER_OPTIONS = [
  { value: 'openai', label: 'OpenAI' },
  { value: 'anthropic', label: 'Anthropic' },
  { value: 'deepseek', label: 'DeepSeek' },
  { value: 'dashscope', label: 'DashScope（阿里灵积）' },
  { value: 'moonshot', label: 'Moonshot（Kimi）' },
  { value: 'volcengine', label: 'Volcengine（火山方舟）' },
  { value: 'gemini', label: 'Gemini（Google）' },
  { value: 'xai', label: 'xAI（Grok）' },
  { value: 'minimax', label: 'MiniMax' },
  { value: 'ollama', label: 'Ollama（本地）' }
]

const models = ref([])
const loading = ref(false)
const saving = ref(false)

const defaultModel = computed(() => models.value.find((item) => item.isDefault))

function providerLabel(value) {
  return PROVIDER_OPTIONS.find((item) => item.value === value)?.label || value
}

async function load() {
  loading.value = true
  try {
    models.value = await listModels()
  } catch (error) {
    ElMessage.error(error.message || '模型列表加载失败')
  } finally {
    loading.value = false
  }
}

/* ---------- 新增 / 编辑 ---------- */

const dialogVisible = ref(false)
const editingId = ref(null)
const editingKeyMasked = ref('')
const formRef = ref(null)
const form = reactive(emptyForm())

function emptyForm() {
  return {
    name: '',
    provider: '',
    modelCode: '',
    baseUrl: '',
    apiKey: ''
  }
}

const keyPlaceholder = computed(() =>
  editingId.value === null ? '例如：sk-...' : `留空表示不修改（当前 ${editingKeyMasked.value || '未设置'}）`
)

const rules = computed(() => ({
  name: [
    { required: true, message: '请输入名称', trigger: 'blur' },
    { min: 1, max: 100, message: '名称长度需为 1-100 位', trigger: 'blur' }
  ],
  provider: [{ required: true, message: '请选择接口类型', trigger: 'change' }],
  modelCode: [
    { required: true, message: '请输入模型代码', trigger: 'blur' },
    { min: 1, max: 100, message: '模型代码长度需为 1-100 位', trigger: 'blur' }
  ],
  baseUrl: [
    {
      validator: (rule, value, callback) => {
        const text = (value || '').trim()
        if (!text || /^https?:\/\/.+/.test(text)) callback()
        else callback(new Error('URL 需以 http:// 或 https:// 开头'))
      },
      trigger: 'blur'
    }
  ]
}))

function openCreate() {
  editingId.value = null
  editingKeyMasked.value = ''
  Object.assign(form, emptyForm())
  dialogVisible.value = true
  nextTick(() => formRef.value?.clearValidate())
}

function openEdit(row) {
  editingId.value = row.id
  editingKeyMasked.value = row.keyMasked
  Object.assign(form, {
    name: row.name,
    provider: row.provider,
    modelCode: row.modelCode,
    baseUrl: row.baseUrl,
    apiKey: ''
  })
  dialogVisible.value = true
  nextTick(() => formRef.value?.clearValidate())
}

async function submit() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  saving.value = true
  try {
    if (editingId.value === null) {
      await createModel({ ...form })
      ElMessage.success('模型已创建')
    } else {
      await updateModel(editingId.value, { ...form })
      ElMessage.success('模型已更新')
    }
    dialogVisible.value = false
    await load()
  } catch (error) {
    ElMessage.error(error.message || '保存失败')
  } finally {
    saving.value = false
  }
}

/* ---------- 设为默认 / 删除 ---------- */

async function handleSetDefault(row) {
  try {
    await setDefaultModel(row.id)
    ElMessage.success(`已将「${row.name}」设为默认模型`)
    await load()
  } catch (error) {
    ElMessage.error(error.message || '设置默认失败')
  }
}

async function handleDelete(row) {
  try {
    await ElMessageBox.confirm(
      `确定要删除模型「${row.name}」吗？删除后不可恢复。`,
      '删除模型',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' }
    )
  } catch {
    return
  }

  try {
    await deleteModel(row.id)
    ElMessage.success('模型已删除')
    await load()
  } catch (error) {
    ElMessage.error(error.message || '删除失败')
  }
}

onMounted(load)
</script>

<style scoped>
.model-form :deep(.el-form-item) {
  margin-bottom: 20px;
}

.model-form :deep(.el-form-item__label) {
  color: var(--text-2);
  font-size: 13.5px;
}

.form-hint {
  margin-top: 6px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--text-3);
}
</style>
