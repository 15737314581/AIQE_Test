<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import PageHeader from '@/components/PageHeader.vue'
import { useProjectStore } from '@/modules/project/store'
import FunctionEditorDialog from '../components/FunctionEditorDialog.vue'
import {
  createFunctionType,
  deleteFunction,
  deleteFunctionType,
  queryFunctionTypes,
  queryFunctions,
  renameFunctionType,
  toggleFunction
} from '../services/dynfuncService'

defineOptions({ name: 'DynamicFunctionManage' })

const projectStore = useProjectStore()

const projectId = computed(() => projectStore.state.current?.id ?? null)
const projectName = computed(() => projectStore.state.current?.name ?? '')
const subtitle = computed(() =>
  projectName.value
    ? '函数按【类型】分类管理，代码文件落盘到 AI-动态函数管理/{类型}/{函数代码}.py'
    : '每个项目独立维护动态函数，请先在项目中心选择项目。'
)

const loading = ref(false)
const typeLoading = ref(false)
const functions = ref([])
const types = ref([])
const activeType = ref('')
const keyword = ref('')
const includeDisabled = ref(true)

const totalCount = computed(() => types.value.reduce((sum, item) => sum + item.count, 0))

async function loadTypes() {
  if (!projectId.value) {
    types.value = []
    return
  }
  typeLoading.value = true
  try {
    types.value = await queryFunctionTypes(projectId.value)
  } catch (err) {
    ElMessage.error(err.message || '函数类型加载失败')
  } finally {
    typeLoading.value = false
  }
}

async function loadFunctions() {
  if (!projectId.value) {
    functions.value = []
    return
  }
  loading.value = true
  try {
    functions.value = await queryFunctions(projectId.value, {
      keyword: keyword.value.trim(),
      type: activeType.value,
      includeDisabled: includeDisabled.value
    })
  } catch (err) {
    ElMessage.error(err.message || '函数列表加载失败')
  } finally {
    loading.value = false
  }
}

async function loadAll() {
  await Promise.all([loadTypes(), loadFunctions()])
}

let searchTimer = null
watch(keyword, () => {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(loadFunctions, 300)
})
watch([activeType, includeDisabled], loadFunctions)
watch(projectId, () => {
  activeType.value = ''
  keyword.value = ''
  loadAll()
})

onMounted(loadAll)

/* ---------- 类型管理 ---------- */

async function promptTypeName(title, initialValue = '') {
  try {
    const { value } = await ElMessageBox.prompt('请输入函数类型名称', title, {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      inputValue: initialValue,
      inputValidator: (input) => {
        const name = (input || '').trim()
        if (!name) return '类型名称不能为空'
        if (name.length > 50) return '类型名称长度不能超过 50 位'
        if (name.startsWith('.')) return '类型名称不能以点号开头'
        if (/[/\\]/.test(name)) return '类型名称不能包含路径分隔符'
        return true
      }
    })
    return (value || '').trim()
  } catch {
    return ''
  }
}

async function handleCreateType() {
  if (!projectId.value) return
  const name = await promptTypeName('新增函数类型')
  if (!name) return
  try {
    await createFunctionType(projectId.value, name)
    ElMessage.success(`函数类型「${name}」已创建`)
    loadTypes()
  } catch (err) {
    ElMessage.error(err.message || '函数类型创建失败')
  }
}

async function handleRenameType(type) {
  const name = await promptTypeName('重命名函数类型', type.name)
  if (!name || name === type.name) return
  try {
    await renameFunctionType(projectId.value, type.name, name)
    if (activeType.value === type.name) activeType.value = name
    ElMessage.success('函数类型已重命名')
    loadAll()
  } catch (err) {
    ElMessage.error(err.message || '函数类型重命名失败')
  }
}

async function handleDeleteType(type) {
  try {
    await ElMessageBox.confirm(
      `确定删除函数类型「${type.name}」？该类型下不能存在函数。`,
      '删除确认',
      { confirmButtonText: '删除', cancelButtonText: '取消', type: 'warning' }
    )
  } catch {
    return
  }

  try {
    await deleteFunctionType(projectId.value, type.name)
    if (activeType.value === type.name) activeType.value = ''
    ElMessage.success('函数类型已删除')
    loadAll()
  } catch (err) {
    ElMessage.error(err.message || '函数类型删除失败')
  }
}

/* ---------- 函数管理 ---------- */

const editorVisible = ref(false)
const editorCode = ref('')
const editorInitial = ref(null)

function openCreate() {
  editorCode.value = ''
  editorInitial.value = null
  editorVisible.value = true
}

function openEdit(row) {
  editorCode.value = row.code
  editorInitial.value = null
  editorVisible.value = true
}

async function handleToggle(row) {
  try {
    await toggleFunction(projectId.value, row.code)
    ElMessage.success(`函数「${row.name}」已${row.enabled ? '禁用' : '启用'}`)
    loadFunctions()
  } catch (err) {
    ElMessage.error(err.message || '函数状态切换失败')
  }
}

async function handleDelete(row) {
  try {
    await ElMessageBox.confirm(
      `确定删除函数「${row.name}」（${row.code}.py）？文件将从工作空间移除。`,
      '删除确认',
      { confirmButtonText: '删除', cancelButtonText: '取消', type: 'warning' }
    )
  } catch {
    return
  }

  try {
    await deleteFunction(projectId.value, row.code)
    ElMessage.success('函数已删除')
    loadAll()
  } catch (err) {
    ElMessage.error(err.message || '函数删除失败')
  }
}

function formatTime(value) {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  const pad = (number) => String(number).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(
    date.getHours()
  )}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`
}

/* ---------- AI 生成草稿 ---------- */

const aiVisible = ref(false)
const aiForm = reactive({ description: '', code: '', name: '', type: '' })

function openAi() {
  Object.assign(aiForm, {
    description: '',
    code: '',
    name: '',
    type: activeType.value || types.value[0]?.name || ''
  })
  aiVisible.value = true
}

function generateDraft() {
  if (!aiForm.description.trim()) {
    ElMessage.warning('请填写需求描述')
    return
  }
  if (!aiForm.name.trim()) {
    ElMessage.warning('请填写函数名称')
    return
  }
  if (!/^[A-Za-z0-9_]+$/.test(aiForm.code.trim())) {
    ElMessage.warning('函数代码仅允许英文字母、数字、下划线')
    return
  }
  if (!aiForm.type) {
    ElMessage.warning('请选择函数类型')
    return
  }

  const requirement = aiForm.description.trim().replace(/\s+/g, ' ')
  editorInitial.value = {
    code: aiForm.code.trim(),
    type: aiForm.type,
    name: aiForm.name.trim(),
    description: requirement,
    body: `# 需求：${requirement}
# TODO: 根据需求补充实现逻辑
result = {
    "summary": "${aiForm.name.trim()}",
    "params": params,
}

return result`
  }
  editorCode.value = ''
  aiVisible.value = false
  editorVisible.value = true
}
</script>

<template>
  <div class="page">
    <PageHeader title="AI-动态函数管理" :subtitle="subtitle">
      <el-button :disabled="!projectId" :loading="loading || typeLoading" @click="loadAll">
        <el-icon><Refresh /></el-icon>
        刷新
      </el-button>
      <el-button :disabled="!projectId" @click="openAi">
        <el-icon><MagicStick /></el-icon>
        AI生成
      </el-button>
      <el-button type="primary" :disabled="!projectId" @click="openCreate">
        <el-icon><Plus /></el-icon>
        新增函数
      </el-button>
    </PageHeader>

    <div v-if="!projectId" class="panel">
      <div class="empty">
        <span class="empty__icon">
          <el-icon :size="20"><MagicStick /></el-icon>
        </span>
        <strong>NO PROJECT</strong>
        <span>请先在项目中心选择当前项目，再管理动态函数。</span>
      </div>
    </div>

    <template v-else>
      <div class="fn-meta">
        <span class="fn-meta__dot" />
        <span>当前项目 <strong>{{ projectName }}</strong></span>
        <span class="fn-meta__sep">共 {{ types.length }} 个类型 · {{ totalCount }} 个函数</span>
      </div>

      <div class="fn-layout">
      <aside class="panel fn-types">
        <div class="fn-types__head">
          <h3>函数类型</h3>
          <div class="fn-types__head-actions">
            <button
              type="button"
              class="fn-types__all"
              :class="{ 'is-active': !activeType }"
              title="查看全部类型"
              @click="activeType = ''"
            >
              全部 <span class="mono">{{ totalCount }}</span>
            </button>
            <el-button text size="small" title="新增类型" @click="handleCreateType">
              <el-icon><Plus /></el-icon>
            </el-button>
          </div>
        </div>

        <div
          v-for="item in types"
          :key="item.name"
          class="fn-types__row"
          :class="{ 'is-active': activeType === item.name }"
        >
          <button type="button" class="fn-types__item" @click="activeType = item.name">
            <el-icon class="fn-types__icon"><Folder /></el-icon>
            <span class="fn-types__name" :title="item.name">{{ item.name }}</span>
            <span class="fn-types__count mono">{{ item.count }}</span>
          </button>
          <span class="fn-types__actions">
            <el-button text size="small" title="重命名" @click.stop="handleRenameType(item)">
              <el-icon><Edit /></el-icon>
            </el-button>
            <el-button text size="small" title="删除" @click.stop="handleDeleteType(item)">
              <el-icon><Delete /></el-icon>
            </el-button>
          </span>
        </div>

        <div v-if="!types.length" class="fn-types__empty">暂无类型，点击右上角 + 新增。</div>
      </aside>

      <section class="panel fn-main">
        <div class="fn-toolbar">
          <el-input
            v-model="keyword"
            class="fn-toolbar__search"
            size="small"
            placeholder="搜索函数代码 / 名称 / 描述"
            clearable
          >
            <template #prefix>
              <el-icon><Search /></el-icon>
            </template>
          </el-input>
          <el-checkbox v-model="includeDisabled">含禁用</el-checkbox>
          <span class="fn-toolbar__count mono">{{ functions.length }}/{{ totalCount }}</span>
        </div>

        <el-table v-loading="loading" :data="functions" size="small" class="fn-table">
          <el-table-column label="函数代码" min-width="170">
            <template #default="{ row }">
              <button type="button" class="fn-code-link mono" @click="openEdit(row)">
                {{ row.code }}
              </button>
            </template>
          </el-table-column>
          <el-table-column prop="name" label="函数名称" min-width="160" show-overflow-tooltip />
          <el-table-column label="类型" width="120">
            <template #default="{ row }">
              <span class="badge fn-tag">{{ row.type }}</span>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="96">
            <template #default="{ row }">
              <span
                class="badge fn-tag fn-tag--click"
                :class="row.enabled ? 'badge--ok' : 'badge--off'"
                :title="row.enabled ? '点击禁用' : '点击启用'"
                @click="handleToggle(row)"
              >
                {{ row.enabled ? '启用' : '禁用' }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="更新时间" width="170">
            <template #default="{ row }">
              <span class="mono">{{ formatTime(row.updatedAt) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="140" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" size="small" @click="openEdit(row)">编辑</el-button>
              <el-button link type="danger" size="small" @click="handleDelete(row)">删除</el-button>
            </template>
          </el-table-column>
          <template #empty>
            <div class="empty">
              <span class="empty__icon">
                <el-icon :size="20"><MagicStick /></el-icon>
              </span>
              <strong>NO FUNCTION</strong>
              <span>
                {{ keyword ? '没有匹配的函数，试试其他关键词。' : '暂无函数，点击右上角「新增函数」开始创建。' }}
              </span>
            </div>
          </template>
        </el-table>
      </section>
      </div>
    </template>

    <FunctionEditorDialog
      v-model:visible="editorVisible"
      :project-id="projectId || ''"
      :function-code="editorCode"
      :initial="editorInitial"
      :types="types"
      @saved="loadAll"
    />

    <el-dialog v-model="aiVisible" title="AI 生成函数草稿" width="620px" append-to-body>
      <div class="fn-ai-tip">
        根据需求描述生成函数骨架与代码体，生成后可在编辑器中继续完善。
      </div>
      <el-form label-position="top">
        <el-form-item label="需求描述" required>
          <el-input
            v-model="aiForm.description"
            type="textarea"
            :rows="4"
            maxlength="500"
            show-word-limit
            placeholder="例如：生成一个随机手机号，支持指定号段与数量"
          />
        </el-form-item>
        <div class="fn-form-grid">
          <el-form-item label="函数名称" required>
            <el-input v-model="aiForm.name" placeholder="例如 生成随机手机号" maxlength="50" />
          </el-form-item>
          <el-form-item label="函数代码" required>
            <el-input v-model="aiForm.code" placeholder="例如 gen_random_phone" class="mono" />
          </el-form-item>
          <el-form-item label="函数类型" required class="fn-form-grid__full">
            <el-select v-model="aiForm.type" placeholder="请选择函数类型" style="width: 100%">
              <el-option v-for="item in types" :key="item.name" :label="item.name" :value="item.name" />
            </el-select>
          </el-form-item>
        </div>
      </el-form>
      <template #footer>
        <el-button @click="aiVisible = false">取消</el-button>
        <el-button type="primary" @click="generateDraft">生成草稿</el-button>
      </template>
    </el-dialog>
  </div>
</template>
