<template>
  <div class="page">
    <PageHeader
      title="提示词中心"
      subtitle="维护常用的系统提示词，供 AI 对话与自动化场景快速复用。"
      inline-subtitle
    >
      <span class="badge badge--ok">
        <i class="badge__dot"></i>
        共 {{ prompts.length }} 条
      </span>
    </PageHeader>

    <div class="panel">
      <div class="toolbar">
        <span class="toolbar__title">提示词列表</span>
        <span class="toolbar__spacer"></span>
        <el-button :loading="loading" @click="load">
          <el-icon><Refresh /></el-icon>
          刷新
        </el-button>
        <el-button type="primary" @click="openCreate">
          <el-icon><Plus /></el-icon>
          新增提示词
        </el-button>
      </div>

      <el-table v-loading="loading" :data="prompts" style="width: 100%">
        <el-table-column prop="name" label="名称" min-width="160" show-overflow-tooltip>
          <template #default="{ row }">
            <span class="cell-strong">{{ row.name }}</span>
          </template>
        </el-table-column>

        <el-table-column label="内容摘要" min-width="360">
          <template #default="{ row }">
            <el-tooltip :content="row.content" placement="top" popper-class="prompt-summary-tip">
              <span class="prompt-summary">{{ summary(row.content) }}</span>
            </el-tooltip>
          </template>
        </el-table-column>

        <el-table-column prop="updatedAt" label="更新时间" width="170">
          <template #default="{ row }">
            <span class="mono muted">{{ row.updatedAt }}</span>
          </template>
        </el-table-column>

        <el-table-column label="操作" width="170" fixed="right">
          <template #default="{ row }">
            <div class="row-actions row-actions--btns">
              <el-button size="small" plain @click="openEdit(row)">编辑</el-button>
              <el-button size="small" type="danger" plain @click="handleDelete(row)">删除</el-button>
            </div>
          </template>
        </el-table-column>

        <template #empty>
          <div class="table-empty">暂无提示词，点击右上角「新增提示词」开始维护</div>
        </template>
      </el-table>
    </div>

    <el-dialog
      v-model="dialogVisible"
      :title="editingId === null ? '新增提示词' : '编辑提示词'"
      width="640px"
      append-to-body
      class="prompt-dialog"
    >
      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-width="96px"
        label-position="right"
        class="prompt-form"
      >
        <el-form-item label="提示词名称" prop="name">
          <el-input
            v-model="form.name"
            maxlength="100"
            show-word-limit
            placeholder="例如：接口执行"
          />
        </el-form-item>

        <el-form-item label="提示词内容" prop="content">
          <el-input
            v-model="form.content"
            type="textarea"
            :rows="10"
            maxlength="20000"
            show-word-limit
            resize="vertical"
            placeholder="请输入系统提示词内容"
          />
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
import { nextTick, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import PageHeader from '@/components/PageHeader.vue'
import {
  createPrompt,
  deletePrompt,
  listPrompts,
  updatePrompt
} from '../services/promptService'

/** 内容摘要最多展示 120 字，超出部分省略 */
const SUMMARY_LIMIT = 120

const prompts = ref([])
const loading = ref(false)
const saving = ref(false)

function summary(content) {
  const text = (content || '').replace(/\s+/g, ' ').trim()
  return text.length > SUMMARY_LIMIT ? `${text.slice(0, SUMMARY_LIMIT)}…` : text
}

async function load() {
  loading.value = true
  try {
    prompts.value = await listPrompts()
  } catch (error) {
    ElMessage.error(error.message || '提示词列表加载失败')
  } finally {
    loading.value = false
  }
}

/* ---------- 新增 / 编辑 ---------- */

const dialogVisible = ref(false)
const editingId = ref(null)
const formRef = ref(null)
const form = reactive(emptyForm())

function emptyForm() {
  return {
    name: '',
    content: ''
  }
}

const rules = {
  name: [
    { required: true, message: '请输入提示词名称', trigger: 'blur' },
    { min: 1, max: 100, message: '名称长度需为 1-100 位', trigger: 'blur' }
  ],
  content: [{ required: true, message: '请输入提示词内容', trigger: 'blur' }]
}

function openCreate() {
  editingId.value = null
  Object.assign(form, emptyForm())
  dialogVisible.value = true
  nextTick(() => formRef.value?.clearValidate())
}

function openEdit(row) {
  editingId.value = row.id
  Object.assign(form, {
    name: row.name,
    content: row.content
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
      await createPrompt({ ...form })
      ElMessage.success('提示词已创建')
    } else {
      await updatePrompt(editingId.value, { ...form })
      ElMessage.success('提示词已更新')
    }
    dialogVisible.value = false
    await load()
  } catch (error) {
    ElMessage.error(error.message || '保存失败')
  } finally {
    saving.value = false
  }
}

/* ---------- 删除 ---------- */

async function handleDelete(row) {
  try {
    await ElMessageBox.confirm(
      `确定要删除提示词「${row.name}」吗？删除后不可恢复。`,
      '删除提示词',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' }
    )
  } catch {
    return
  }

  try {
    await deletePrompt(row.id)
    ElMessage.success('提示词已删除')
    await load()
  } catch (error) {
    ElMessage.error(error.message || '删除失败')
  }
}

onMounted(load)
</script>

<style scoped>
.prompt-form :deep(.el-form-item) {
  margin-bottom: 20px;
}

.prompt-form :deep(.el-form-item__label) {
  color: var(--text-2);
  font-size: 13.5px;
}

.prompt-summary {
  display: block;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
  color: var(--text-2);
}

.prompt-summary-tip {
  max-width: 520px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
}
</style>
