<script setup>
/**
 * 添加节点弹窗：参照参考系统样式，支持「动态函数」与「测试用例」两种节点类型。
 * 动态函数按函数类型分组、支持跨类型跨页多选；测试用例按用例类型分组、支持多选。
 */
import { computed, nextTick, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'

import {
  queryFunctionDetail,
  queryFunctionTypes,
  queryFunctions
} from '@/modules/dynfunc/services/dynfuncService'
import {
  queryCaseTypes,
  queryCases
} from '../services/testcaseService'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  projectId: { type: Number, default: null }
})

const emit = defineEmits(['update:modelValue', 'confirm'])

const PAGE_SIZE = 8

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value)
})

const nodeType = ref('dynamic-function')

/* ---------- 动态函数 ---------- */
const types = ref([])
const functions = ref([])
const activeType = ref('')
const functionKeyword = ref('')
const page = ref(1)
const loading = ref(false)
const selected = ref([])
const treeRef = ref(null)
const tableRef = ref(null)

/* ---------- 测试用例 ---------- */
const caseTypes = ref([])
const cases = ref([])
const activeCaseType = ref('')
const activeCaseModule = ref('')
const caseKeyword = ref('')
const casePage = ref(1)
const caseLoading = ref(false)
const selectedCases = ref([])
const caseTreeRef = ref(null)

const submitting = ref(false)

const dataSource = computed(() =>
  nodeType.value === 'dynamic-function' ? 'AI-动态函数管理/' : 'AI-自动化测试用例/'
)

const treeData = computed(() => [
  {
    key: '__all__',
    label: '全部',
    count: types.value.reduce((total, item) => total + item.count, 0),
    children: types.value.map((item) => ({
      key: item.name,
      label: item.name,
      count: item.count
    }))
  }
])

/**
 * 构建某一用例类型下的模块树：
 * 模块取自用例在工作空间里的目录（如 app/个人中心、app/首页），按层级逐级拆分。
 */
function buildCaseModuleNodes(caseType, items) {
  const roots = []
  const map = new Map()
  items.forEach((item) => {
    const parts = String(item.module || '').split('/').filter(Boolean)
    let siblings = roots
    let currentPath = ''
    parts.forEach((part) => {
      currentPath = currentPath ? `${currentPath}/${part}` : part
      let node = map.get(currentPath)
      if (!node) {
        node = {
          key: `${caseType}/${currentPath}`,
          label: part,
          type: caseType,
          module: currentPath,
          count: 0,
          children: []
        }
        map.set(currentPath, node)
        siblings.push(node)
      }
      node.count += 1
      siblings = node.children
    })
  })
  return roots
}

/** 用例树：全部 → 用例类型 → 模块（工作空间目录层级） */
const caseTreeData = computed(() => {
  const children = caseTypes.value.map((type) => {
    const items = cases.value.filter((item) => item.caseType === type.name)
    return {
      key: type.name,
      label: type.name,
      type: type.name,
      module: '',
      count: items.length,
      children: buildCaseModuleNodes(type.name, items)
    }
  })
  return [
    {
      key: '__all__',
      label: '全部',
      type: '',
      module: '',
      count: cases.value.length,
      children
    }
  ]
})

/** 当前选中节点 key：模块优先，其次类型，最后全部 */
const activeCaseKey = computed(() => {
  if (activeCaseModule.value) {
    return `${activeCaseType.value}/${activeCaseModule.value}`
  }
  return activeCaseType.value || '__all__'
})

/** 按关键字过滤函数：代码 / 名称 / 描述 */
const filteredFunctions = computed(() => {
  const keyword = functionKeyword.value.trim().toLowerCase()
  if (!keyword) return functions.value
  return functions.value.filter((item) =>
    [item.code, item.name, item.description].some((field) =>
      String(field || '').toLowerCase().includes(keyword)
    )
  )
})

const pagedFunctions = computed(() => {
  const start = (page.value - 1) * PAGE_SIZE
  return filteredFunctions.value.slice(start, start + PAGE_SIZE)
})

/** 按类型 / 模块 / 关键字过滤用例：标题 / 优先级 / ID */
const filteredCases = computed(() => {
  const keyword = caseKeyword.value.trim().toLowerCase()
  return cases.value.filter((item) => {
    if (activeCaseType.value && item.caseType !== activeCaseType.value) return false
    if (activeCaseModule.value) {
      const module = item.module || ''
      if (module !== activeCaseModule.value && !module.startsWith(`${activeCaseModule.value}/`)) {
        return false
      }
    }
    if (!keyword) return true
    return [item.title, item.priority, item.id].some((field) =>
      String(field || '').toLowerCase().includes(keyword)
    )
  })
})

const pagedCases = computed(() => {
  const start = (casePage.value - 1) * PAGE_SIZE
  return filteredCases.value.slice(start, start + PAGE_SIZE)
})

const confirmCount = computed(() =>
  nodeType.value === 'dynamic-function' ? selected.value.length : selectedCases.value.length
)

const canConfirm = computed(() => confirmCount.value > 0)

const caseSelectedTip = computed(() => {
  const type = activeCaseType.value || '全部'
  const scope = activeCaseModule.value ? `${type} / ${activeCaseModule.value}` : type
  return `类型「${scope}」· 已选 ${selectedCases.value.length}`
})

/** 用例 ID 过长，表格中只展示前 8 位 */
function shortId(id) {
  const value = String(id || '')
  return value.length > 8 ? `${value.slice(0, 8)}...` : value
}

function resetState() {
  selected.value = []
  page.value = 1
  functions.value = []
  types.value = []
  activeType.value = ''
  functionKeyword.value = ''
  cases.value = []
  caseTypes.value = []
  activeCaseType.value = ''
  activeCaseModule.value = ''
  caseKeyword.value = ''
  selectedCases.value = []
  casePage.value = 1
}

function switchType(value) {
  if (value === nodeType.value) return
  nodeType.value = value
}

function handleTypeClick(data) {
  const next = data.key === '__all__' ? '' : data.key
  if (next === activeType.value) return
  activeType.value = next
  page.value = 1
  loadFunctions()
}

function handleCaseNodeClick(data) {
  const nextType = data.type || ''
  const nextModule = data.module || ''
  if (nextType === activeCaseType.value && nextModule === activeCaseModule.value) return
  activeCaseType.value = nextType
  activeCaseModule.value = nextModule
  casePage.value = 1
}

function handleSelectionChange(rows) {
  selected.value = rows
}

function handleCaseSelectionChange(rows) {
  selectedCases.value = rows
}

async function loadFunctions() {
  if (!props.projectId) return
  loading.value = true
  try {
    functions.value = await queryFunctions(props.projectId, { type: activeType.value })
  } catch (err) {
    functions.value = []
    ElMessage.error(err.message || '函数列表加载失败')
  } finally {
    loading.value = false
  }
}

async function loadFunctionTree() {
  loading.value = true
  selected.value = []
  try {
    types.value = await queryFunctionTypes(props.projectId)
    activeType.value = ''
  } catch (err) {
    types.value = []
    activeType.value = ''
    ElMessage.error(err.message || '函数类型加载失败')
  } finally {
    loading.value = false
  }
  await loadFunctions()
  await nextTick()
  treeRef.value?.setCurrentKey(activeType.value || '__all__')
  tableRef.value?.clearSelection()
}

/** 用例列表：一次性加载全部类型的用例，模块筛选在前端完成 */
async function loadCaseTree() {
  caseLoading.value = true
  selectedCases.value = []
  casePage.value = 1
  activeCaseType.value = ''
  activeCaseModule.value = ''
  try {
    caseTypes.value = await queryCaseTypes(props.projectId)
    const lists = await Promise.all(
      caseTypes.value.map((type) => queryCases(props.projectId, type.name))
    )
    cases.value = lists.flat()
  } catch (err) {
    caseTypes.value = []
    cases.value = []
    ElMessage.error(err.message || '用例列表加载失败')
  } finally {
    caseLoading.value = false
  }
  await nextTick()
  caseTreeRef.value?.setCurrentKey('__all__')
}

async function init() {
  resetState()
  nodeType.value = 'dynamic-function'
  await loadFunctionTree()
}

watch(nodeType, (value) => {
  if (!props.modelValue) return
  if (value === 'test-case') {
    selected.value = []
    tableRef.value?.clearSelection()
    loadCaseTree()
  } else {
    selectedCases.value = []
    loadFunctionTree()
  }
})

watch(functionKeyword, () => {
  page.value = 1
})

watch(caseKeyword, () => {
  casePage.value = 1
})

/** 动态函数：勾选函数批量生成节点；测试用例：选中用例批量生成节点 */
async function confirm() {
  if (!canConfirm.value) {
    ElMessage.warning(
      nodeType.value === 'dynamic-function' ? '请至少选择一个函数' : '请至少选择一个用例'
    )
    return
  }
  submitting.value = true
  try {
    if (nodeType.value === 'dynamic-function') {
      const details = await Promise.all(
        selected.value.map((item) => queryFunctionDetail(props.projectId, item.code))
      )
      const nodes = details.map((detail) => ({
        title: detail.name,
        type: 'dynamic-function',
        source_id: detail.code,
        input_datas: [],
        output_datas: detail.outputs.map((output) => ({
          name: output.name || output.key,
          value: output.key
        }))
      }))
      emit('confirm', nodes)
    } else {
      const nodes = selectedCases.value.map((row) => ({
        title: row.title,
        type: row.caseType,
        source_id: row.id,
        case_type: row.caseType,
        input_datas: row.inputs.map((name) => ({ name, value: `{{${name}}}` })),
        output_datas: []
      }))
      emit('confirm', nodes)
    }
    visible.value = false
  } catch (err) {
    ElMessage.error(err.message || '节点信息加载失败')
  } finally {
    submitting.value = false
  }
}

watch(
  () => props.modelValue,
  (value) => {
    if (value) init()
  }
)
</script>

<template>
  <el-dialog v-model="visible" title="添加节点" width="1000px" append-to-body>
    <div class="add-node">
      <div class="add-node__top">
        <div class="type-tabs">
          <button
            type="button"
            class="type-tab"
            :class="{ 'is-active': nodeType === 'dynamic-function' }"
            @click="switchType('dynamic-function')"
          >
            <el-icon><Cpu /></el-icon>
            动态函数
          </button>
          <button
            type="button"
            class="type-tab"
            :class="{ 'is-active': nodeType === 'test-case' }"
            @click="switchType('test-case')"
          >
            <el-icon><Tickets /></el-icon>
            测试用例
          </button>
        </div>
        <span class="add-node__source">
          数据源：<code>{{ dataSource }}</code>
        </span>
      </div>

      <div v-if="nodeType === 'dynamic-function'" class="add-node__body">
        <aside class="add-node__aside">
          <div class="add-node__aside-title">
            <el-icon><Folder /></el-icon>
            类型
          </div>
          <el-tree
            ref="treeRef"
            :data="treeData"
            node-key="key"
            :current-node-key="activeType || '__all__'"
            default-expand-all
            highlight-current
            :expand-on-click-node="false"
            @node-click="handleTypeClick"
          >
            <template #default="{ data }">
              <span class="type-node">
                <el-icon class="type-node__icon">
                  <Files v-if="data.key === '__all__'" />
                  <Folder v-else />
                </el-icon>
                <span class="type-node__name" :title="data.label">{{ data.label }}</span>
                <span class="type-node__count">{{ data.count }}</span>
              </span>
            </template>
          </el-tree>
        </aside>

        <section class="add-node__main">
          <div class="add-node__toolbar">
            <el-input
              v-model="functionKeyword"
              class="add-node__search"
              placeholder="搜索函数代码 / 名称 / 描述"
              clearable
            >
              <template #prefix>
                <el-icon><Search /></el-icon>
              </template>
            </el-input>
            <span class="add-node__selected">已选 {{ selected.length }} 个</span>
          </div>

          <el-table
            ref="tableRef"
            v-loading="loading"
            :data="pagedFunctions"
            row-key="code"
            height="352"
            @selection-change="handleSelectionChange"
          >
            <el-table-column type="selection" width="46" reserve-selection />
            <el-table-column label="函数代码" min-width="170" show-overflow-tooltip>
              <template #default="{ row }">
                <span class="code-chip mono">{{ row.code }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="name" label="函数名称" min-width="150" show-overflow-tooltip />
            <el-table-column label="入参/出参" width="100">
              <template #default="{ row }">
                <span class="mono param-count">{{ row.paramCount }} / {{ row.outputCount }}</span>
              </template>
            </el-table-column>
            <el-table-column label="状态" width="86">
              <template #default="{ row }">
                <span class="status-tag" :class="row.enabled ? 'is-on' : 'is-off'">
                  {{ row.enabled ? '启用' : '禁用' }}
                </span>
              </template>
            </el-table-column>
          </el-table>

          <div class="add-node__pager">
            <el-pagination
              v-model:current-page="page"
              :page-size="PAGE_SIZE"
              :total="filteredFunctions.length"
              layout="prev, pager, next, total, jumper"
              size="small"
            />
          </div>
        </section>
      </div>

      <div v-else class="add-node__body">
        <aside class="add-node__aside">
          <div class="add-node__aside-title">
            <el-icon><Folder /></el-icon>
            类型
          </div>
          <el-tree
            ref="caseTreeRef"
            :data="caseTreeData"
            node-key="key"
            :current-node-key="activeCaseKey"
            default-expand-all
            highlight-current
            :expand-on-click-node="false"
            @node-click="handleCaseNodeClick"
          >
            <template #default="{ data }">
              <span class="type-node">
                <el-icon class="type-node__icon">
                  <Files v-if="data.key === '__all__'" />
                  <Folder v-else />
                </el-icon>
                <span class="type-node__name" :title="data.label">{{ data.label }}</span>
                <span class="type-node__count">{{ data.count }}</span>
              </span>
            </template>
          </el-tree>
          <p v-if="!caseTypes.length" class="add-node__aside-empty">
            未找到用例目录，请检查工作空间 AI-自动化测试用例
          </p>
        </aside>

        <section class="add-node__main">
          <div class="add-node__toolbar">
            <el-input
              v-model="caseKeyword"
              class="add-node__search"
              placeholder="搜索用例标题 / 优先级 / ID"
              clearable
            >
              <template #prefix>
                <el-icon><Search /></el-icon>
              </template>
            </el-input>
            <span class="add-node__selected">{{ caseSelectedTip }}</span>
          </div>

          <el-table
            v-loading="caseLoading"
            :data="pagedCases"
            row-key="id"
            height="352"
            @selection-change="handleCaseSelectionChange"
          >
            <el-table-column type="selection" width="46" reserve-selection />
            <el-table-column prop="title" label="用例标题" min-width="240" show-overflow-tooltip />
            <el-table-column label="优先级" width="96">
              <template #default="{ row }">
                <span
                  v-if="row.priority"
                  class="priority-tag"
                  :class="`is-${row.priority.toLowerCase()}`"
                >
                  {{ row.priority }}
                </span>
                <span v-else class="muted">—</span>
              </template>
            </el-table-column>
            <el-table-column label="ID" width="130">
              <template #default="{ row }">
                <span class="case-id mono" :title="row.id">{{ shortId(row.id) }}</span>
              </template>
            </el-table-column>
          </el-table>

          <div class="add-node__pager">
            <el-pagination
              v-model:current-page="casePage"
              :page-size="PAGE_SIZE"
              :total="filteredCases.length"
              layout="prev, pager, next, total, jumper"
              size="small"
            />
          </div>
        </section>
      </div>
    </div>

    <template #footer>
      <el-button @click="visible = false">取消</el-button>
      <el-button
        type="primary"
        class="add-node__confirm"
        :loading="submitting"
        :disabled="!canConfirm"
        @click="confirm"
      >
        确定 ({{ confirmCount }})
      </el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.add-node__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 14px;
}

.type-tabs {
  display: flex;
  gap: 8px;
}

.type-tab {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 7px 16px;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--surface-2);
  color: var(--text-2);
  font-size: 13px;
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s, color 0.15s;
}

.type-tab:hover {
  border-color: var(--line-strong);
  color: var(--text);
}

.type-tab.is-active {
  border-color: var(--accent-line);
  background: var(--accent-soft);
  color: var(--accent);
}

.add-node__source {
  color: var(--text-3);
  font-size: 12px;
}

.add-node__source code {
  color: var(--text-2);
  font-family: var(--mono);
}

.add-node__body {
  display: grid;
  grid-template-columns: 230px minmax(0, 1fr);
  gap: 14px;
  align-items: stretch;
}

.add-node__aside {
  overflow: auto;
  min-height: 440px;
  max-height: 440px;
  padding: 10px 8px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface-2);
}

.add-node__aside-title {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 2px 8px 10px;
  color: var(--text-3);
  font-size: 12px;
}

.add-node__aside-empty {
  margin: 4px 8px 0;
  color: var(--text-3);
  font-size: 12px;
  line-height: 1.6;
}

.type-node {
  display: flex;
  flex: 1;
  align-items: center;
  gap: 7px;
  padding-right: 6px;
  font-size: 13px;
}

.type-node__icon {
  color: var(--text-3);
}

.type-node__name {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.type-node__count {
  flex: none;
  min-width: 20px;
  padding: 0 5px;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  color: var(--text-3);
  font-family: var(--mono);
  font-size: 11px;
  line-height: 1.7;
  text-align: center;
}

.add-node__main {
  min-width: 0;
}

.add-node__toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 10px;
}

.add-node__search {
  width: 340px;
  max-width: 100%;
}

.add-node__selected {
  flex: none;
  color: var(--text-2);
  font-size: 12px;
}

.add-node__pager {
  display: flex;
  justify-content: flex-end;
  margin-top: 10px;
}

.code-chip {
  display: inline-block;
  padding: 1px 6px;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--surface-3);
  color: var(--accent);
  font-size: 12px;
  line-height: 1.7;
}

.param-count {
  color: var(--text-2);
  font-size: 12px;
}

.status-tag {
  display: inline-block;
  padding: 1px 7px;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  font-size: 11px;
  line-height: 1.7;
}

.status-tag.is-on {
  border-color: var(--lime-line);
  background: var(--lime-soft);
  color: var(--lime);
}

.status-tag.is-off {
  color: var(--text-3);
}

.priority-tag {
  display: inline-block;
  padding: 1px 7px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  color: var(--text-2);
  font-family: var(--mono);
  font-size: 11px;
  line-height: 1.7;
}

.priority-tag.is-p0 {
  border-color: rgba(255, 95, 122, 0.34);
  background: var(--danger-soft);
  color: var(--danger);
}

.priority-tag.is-p1 {
  border-color: rgba(255, 191, 92, 0.34);
  color: var(--warn);
}

.case-id {
  color: var(--text-2);
  font-size: 12px;
}

/* 未选中节点时按钮禁用，使用深色底保证文字可读 */
.add-node__confirm.is-disabled,
.add-node__confirm.is-disabled:hover {
  border-color: var(--line);
  background: var(--surface-3);
  color: var(--text-3);
}
</style>
