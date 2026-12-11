<script setup>
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import hljs from 'highlight.js/lib/common'
import PageHeader from '@/components/PageHeader.vue'
import { useProjectStore } from '@/modules/project/store'
import { queryFunctionDetail } from '@/modules/dynfunc/services/dynfuncService'
import AddNodesDialog from '../components/AddNodesDialog.vue'
import { queryCaseYaml } from '../services/testcaseService'
import {
  copyFlow,
  createFlow,
  deleteFlow,
  queryFlowDetail,
  queryFlows,
  updateFlow
} from '../services/flowService'

defineOptions({ name: 'AutomationFlowLinear' })

const projectStore = useProjectStore()

/** 编排按项目隔离，切换项目后重新拉取 */
const projectId = computed(() => projectStore.state.current?.id ?? null)
const projectName = computed(() => projectStore.state.current?.name ?? '')
const subtitle = computed(() =>
  projectName.value
    ? `当前项目「${projectName.value}」；每个编排对应工作空间 AI-自动化测试编排 目录下的一个 YAML 文件。`
    : '每个项目独立维护自动化编排，请先在项目中心选择项目。'
)

const loading = ref(false)
const flows = ref([])

async function loadFlows() {
  if (!projectId.value) {
    flows.value = []
    return
  }
  loading.value = true
  try {
    flows.value = await queryFlows(projectId.value)
  } catch (err) {
    ElMessage.error(err.message || '编排列表加载失败')
  } finally {
    loading.value = false
  }
}

watch(projectId, () => {
  editMode.value = false
  nodeDialogVisible.value = false
  loadFlows()
})
onMounted(loadFlows)

/* ---------- 新增编排 ---------- */

const formVisible = ref(false)
const formRef = ref(null)
const form = reactive({ name: '', description: '' })

const rules = {
  name: [
    { required: true, message: '请输入编排名称', trigger: 'blur' },
    { max: 200, message: '编排名称长度不能超过 200 位', trigger: 'blur' }
  ],
  description: [{ max: 5000, message: '编排说明长度不能超过 5000 位', trigger: 'blur' }]
}

function openCreate() {
  Object.assign(form, { name: '', description: '' })
  formVisible.value = true
  nextTick(() => formRef.value?.clearValidate())
}

async function submit() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  try {
    const created = await createFlow(projectId.value, { ...form })
    ElMessage.success('编排已创建')
    formVisible.value = false
    loadFlows()
    enterEdit(created)
  } catch (err) {
    ElMessage.error(err.message || '编排创建失败')
  }
}

/* ---------- 查看编排 ---------- */

const detailVisible = ref(false)
const detailLoading = ref(false)
const detail = ref(null)

async function openDetail(row) {
  detail.value = null
  detailVisible.value = true
  detailLoading.value = true
  try {
    detail.value = await queryFlowDetail(projectId.value, row.id)
  } catch (err) {
    ElMessage.error(err.message || '编排详情加载失败')
    detailVisible.value = false
  } finally {
    detailLoading.value = false
  }
}

/* ---------- 编辑视图 ---------- */

const editMode = ref(false)
const editLoading = ref(false)
const saving = ref(false)
/** 基础信息面板默认收起 */
const basicCollapsed = ref(true)
const nodeDialogVisible = ref(false)
const activeNodeIndex = ref(0)
const activeNodeTab = ref('config')
const nodeCodeLoading = ref(false)
const nodeCodeError = ref('')
const nodeCodeContent = ref('')
const nodeCodeMeta = ref('')
const editForm = reactive({
  id: '',
  name: '',
  description: '',
  priority: 'medium',
  caseFlows: [],
  updatedAt: ''
})

const activeNode = computed(() => editForm.caseFlows[activeNodeIndex.value] || null)
const activeNodeInputs = computed(() => activeNode.value?.input_datas || [])
const activeNodeOutputs = computed(() => activeNode.value?.output_datas || [])
const activeNodeId = computed(() => activeNode.value?.source_id || '')
const isCaseNode = computed(() => isCaseNodeType(activeNode.value))
const nodeCodeLines = computed(() => {
  const count = nodeCodeContent.value.split('\n').length
  return Array.from({ length: count }, (_, index) => index + 1)
})

/** 源码高亮：根据当前页签选择 Python / YAML；高亮异常时退回转义后的纯文本 */
const highlightedNodeCode = computed(() => {
  const code = nodeCodeContent.value
  const language = activeNodeTab.value === 'py' ? 'python' : 'yaml'
  try {
    return hljs.highlight(code, { language }).value
  } catch {
    return code.replace(/[<>&]/g, (char) => ({ '<': '&lt;', '>': '&gt;', '&': '&amp;' })[char])
  }
})

const PRIORITY_OPTIONS = [
  { label: '高', value: 'high' },
  { label: '中', value: 'medium' },
  { label: '低', value: 'low' }
]

function priorityText(value) {
  return PRIORITY_OPTIONS.find((item) => item.value === value)?.label || value || '—'
}

/** 用例节点：type 为用例类型（web/app/api），早期文件为 test-case；其余视为动态函数 */
function isCaseNodeType(node) {
  const type = node?.type
  return Boolean(type) && type !== 'dynamic-function'
}

/** 节点类型文案：测试用例显示「用例」，其余按动态函数处理 */
function nodeTypeLabel(node) {
  return isCaseNodeType(node) ? '用例' : '函数'
}

/** 节点次要信息：函数显示代码，用例显示类型 */
function nodeSubtitle(node) {
  if (!node) return ''
  if (isCaseNodeType(node)) {
    return node.case_type || (node.type === 'test-case' ? '' : node.type)
  }
  return node.source_id || ''
}

function enterEdit(item) {
  editForm.id = item.id
  editForm.name = item.name
  editForm.description = item.description
  editForm.priority = item.priority || 'medium'
  editForm.caseFlows = item.caseFlows || []
  editForm.updatedAt = item.updatedAt
  activeNodeIndex.value = 0
  activeNodeTab.value = 'config'
  nodeCodeContent.value = ''
  nodeCodeError.value = ''
  basicCollapsed.value = true
  editMode.value = true
}

async function openEdit(row) {
  editLoading.value = true
  try {
    enterEdit(await queryFlowDetail(projectId.value, row.id))
  } catch (err) {
    ElMessage.error(err.message || '编排加载失败')
  } finally {
    editLoading.value = false
  }
}

/** 返回列表并刷新，确保看到保存后的名称 */
function closeEdit() {
  nodeDialogVisible.value = false
  editMode.value = false
  loadFlows()
}

/** 弹窗勾选的节点依次追加到节点列表末尾，并选中第一个新增节点 */
function appendNodes(nodes) {
  if (!nodes.length) return
  const start = editForm.caseFlows.length
  editForm.caseFlows.push(...nodes)
  activeNodeIndex.value = start
  activeNodeTab.value = 'config'
  ElMessage.success(`已添加 ${nodes.length} 个节点`)
}

/* ---------- 节点排序 / 删除 / 选中 ---------- */

/** 上移 / 下移：交换相邻节点，并同步当前选中项 */
function moveNode(index, offset) {
  const target = index + offset
  if (target < 0 || target >= editForm.caseFlows.length) return

  const [item] = editForm.caseFlows.splice(index, 1)
  editForm.caseFlows.splice(target, 0, item)

  if (activeNodeIndex.value === index) activeNodeIndex.value = target
  else if (activeNodeIndex.value === target) activeNodeIndex.value = index
}

/** 删除节点（二次确认） */
async function removeNode(index) {
  const node = editForm.caseFlows[index]
  try {
    await ElMessageBox.confirm(
      `确定从当前编排中移除节点「${node?.title || '未命名'}」？保存后生效。`,
      '删除节点',
      { confirmButtonText: '删除', cancelButtonText: '取消', type: 'warning' }
    )
  } catch {
    return
  }

  editForm.caseFlows.splice(index, 1)
  if (index < activeNodeIndex.value) activeNodeIndex.value -= 1
  activeNodeIndex.value = Math.max(
    0,
    Math.min(activeNodeIndex.value, editForm.caseFlows.length - 1)
  )
  ElMessage.success('节点已移除')
}

/** 选中节点：切回配置页签 */
function selectNode(index) {
  activeNodeIndex.value = index
  activeNodeTab.value = 'config'
}

/* ---------- 右侧节点配置 / 源码面板 ---------- */

function addParam(list) {
  list.push({ name: '', value: '' })
}

function removeParam(list, index) {
  list.splice(index, 1)
}

/** 用例节点：从用例 YAML 的步骤中重新识别 {{变量}} 并补齐输入参数 */
async function recognizeCaseVars() {
  const node = activeNode.value
  if (!node || !isCaseNodeType(node)) return
  try {
    const data = await queryCaseYaml(projectId.value, node.case_type, node.source_id)
    const names = []
    const pattern = /\{\{\s*([^{}]+?)\s*\}\}/g
    let match = pattern.exec(data.content || '')
    while (match) {
      const name = match[1].trim()
      if (name && !names.includes(name)) names.push(name)
      match = pattern.exec(data.content || '')
    }
    const existing = new Set((node.input_datas || []).map((item) => item.name))
    const added = names.filter((name) => !existing.has(name))
    added.forEach((name) => {
      node.input_datas.push({ name, value: `{{${name}}}` })
    })
    ElMessage.success(added.length ? `识别到 ${added.length} 个变量` : '未识别到新变量')
  } catch (err) {
    ElMessage.error(err.message || '变量识别失败')
  }
}

async function copyNodeId() {
  if (!activeNodeId.value) return
  try {
    await navigator.clipboard.writeText(activeNodeId.value)
    ElMessage.success('ID 已复制')
  } catch {
    ElMessage.error('复制失败，请手动选择复制')
  }
}

/** 读取当前节点对应的用例 YAML / 函数脚本 */
async function loadNodeCode() {
  nodeCodeContent.value = ''
  nodeCodeError.value = ''
  nodeCodeMeta.value = ''
  const node = activeNode.value
  if (!node || activeNodeTab.value === 'config') return

  nodeCodeLoading.value = true
  try {
    if (isCaseNodeType(node)) {
      const caseType = node.case_type || node.type
      const data = await queryCaseYaml(projectId.value, caseType, node.source_id)
      nodeCodeMeta.value = data.casePath || ''
      nodeCodeContent.value = data.content || ''
      if (!nodeCodeContent.value) nodeCodeError.value = '用例 YAML 内容为空'
    } else {
      const detail = await queryFunctionDetail(projectId.value, node.source_id)
      nodeCodeMeta.value = `${node.source_id}.py`
      nodeCodeContent.value = detail.body || ''
      if (!nodeCodeContent.value) nodeCodeError.value = '函数脚本为空'
    }
  } catch (err) {
    nodeCodeError.value = err.message || '文件读取失败'
  } finally {
    nodeCodeLoading.value = false
  }
}

watch([activeNodeIndex, activeNodeTab], () => {
  if (editMode.value && activeNodeTab.value !== 'config') loadNodeCode()
})

async function saveFlow() {
  if (!editForm.name.trim()) {
    ElMessage.warning('请输入编排名称')
    return
  }
  saving.value = true
  try {
    const updated = await updateFlow(projectId.value, editForm.id, {
      name: editForm.name,
      description: editForm.description,
      priority: editForm.priority,
      caseFlows: editForm.caseFlows
    })
    enterEdit(updated)
    ElMessage.success('编排已保存')
    loadFlows()
  } catch (err) {
    ElMessage.error(err.message || '编排保存失败')
  } finally {
    saving.value = false
  }
}

/* ---------- 复制 / 删除 ---------- */

async function handleCopy(row) {
  try {
    await copyFlow(projectId.value, row.id)
    ElMessage.success(`已复制为「${row.name}-副本」`)
    loadFlows()
  } catch (err) {
    ElMessage.error(err.message || '编排复制失败')
  }
}

async function handleDelete(row) {
  try {
    await ElMessageBox.confirm(
      `确定删除编排「${row.name}」？对应的 YAML 文件将从工作空间移除。`,
      '删除确认',
      { confirmButtonText: '删除', cancelButtonText: '取消', type: 'warning' }
    )
  } catch {
    return
  }

  try {
    await deleteFlow(projectId.value, row.id)
    ElMessage.success('编排已删除')
    loadFlows()
  } catch (err) {
    ElMessage.error(err.message || '编排删除失败')
  }
}
</script>

<template>
  <div class="page">
    <PageHeader v-if="!editMode" title="自动化流程编排" :subtitle="subtitle">
      <el-button :disabled="!projectId" :loading="loading" @click="loadFlows">
        <el-icon><Refresh /></el-icon>
        刷新
      </el-button>
      <el-button type="primary" :disabled="!projectId" @click="openCreate">
        <el-icon><Plus /></el-icon>
        新增编排
      </el-button>
    </PageHeader>

    <div v-if="!projectId" class="panel">
      <div class="empty">
        <span class="empty__icon">
          <el-icon :size="20"><Share /></el-icon>
        </span>
        <strong>NO PROJECT</strong>
        <span>请先在项目中心选择当前项目，再管理自动化流程编排。</span>
      </div>
    </div>

    <div v-else-if="editMode" v-loading="editLoading" class="panel flow-editor">
      <section class="flow-basic">
        <div class="flow-basic__head">
          <button
            type="button"
            class="flow-basic__collapse"
            :aria-expanded="!basicCollapsed"
            @click="basicCollapsed = !basicCollapsed"
          >
            <el-icon><Document /></el-icon>
            <span class="flow-basic__title">基础信息</span>
            <span class="flow-basic__name" :title="editForm.name">
              {{ editForm.name || '未命名编排' }}
            </span>
            <el-icon class="flow-basic__caret">
              <ArrowDown v-if="basicCollapsed" />
              <ArrowUp v-else />
            </el-icon>
          </button>
          <div class="flow-basic__actions">
            <el-button @click="closeEdit">
              <el-icon><ArrowLeft /></el-icon>
              返回列表
            </el-button>
            <el-button type="primary" :loading="saving" @click="saveFlow">保存</el-button>
          </div>
        </div>

        <div v-show="!basicCollapsed" class="flow-basic__body">
          <div class="flow-basic__grid">
            <div class="flow-basic__field">
              <label class="flow-basic__label">编排名称 <em>*</em></label>
              <el-input
                v-model="editForm.name"
                maxlength="200"
                show-word-limit
                spellcheck="false"
                placeholder="请输入编排名称"
              />
            </div>
            <div class="flow-basic__field flow-basic__field--priority">
              <label class="flow-basic__label">用例等级</label>
              <el-select v-model="editForm.priority">
                <el-option
                  v-for="item in PRIORITY_OPTIONS"
                  :key="item.value"
                  :label="item.label"
                  :value="item.value"
                />
              </el-select>
            </div>
            <div class="flow-basic__field flow-basic__field--id">
              <label class="flow-basic__label">ID</label>
              <div class="flow-basic__id mono" :title="editForm.id">{{ editForm.id }}</div>
            </div>
          </div>

          <div class="flow-basic__field">
            <label class="flow-basic__label">说明</label>
            <el-input
              v-model="editForm.description"
              type="textarea"
              :rows="2"
              maxlength="5000"
              show-word-limit
              placeholder="选填，简要说明该编排的用途"
            />
          </div>
        </div>
      </section>

      <section class="node-section">
        <div class="node-section__head">
          <strong class="node-section__title">
            节点
            <span class="node-section__count">({{ editForm.caseFlows.length }})</span>
          </strong>
          <el-button type="primary" size="small" @click="nodeDialogVisible = true">
            <el-icon><Plus /></el-icon>
            添加节点
          </el-button>
        </div>

        <div v-if="!editForm.caseFlows.length" class="flow-editor__canvas">
          <div class="empty">
            <span class="empty__icon">
              <el-icon :size="20"><Share /></el-icon>
            </span>
            <strong>暂无节点</strong>
            <span>暂无节点，点击右上角「添加节点」开始编排</span>
          </div>
        </div>

        <div v-else class="node-workspace">
          <aside class="node-sidebar">
            <div
              v-for="(node, index) in editForm.caseFlows"
              :key="index"
              class="node-item"
              :class="{
                'is-active': index === activeNodeIndex,
                'node-item--case': isCaseNodeType(node)
              }"
              role="button"
              tabindex="0"
              @click="selectNode(index)"
              @keyup.enter="selectNode(index)"
            >
              <div class="node-item__row">
                <span class="node-item__index">{{ index + 1 }}</span>
                <span class="node-item__main">
                  <span class="node-item__head">
                    <span
                      class="node-tag"
                      :class="isCaseNodeType(node) ? 'node-tag--case' : 'node-tag--func'"
                    >
                      {{ nodeTypeLabel(node) }}
                    </span>
                    <strong class="node-item__title" :title="node.title">{{ node.title }}</strong>
                  </span>
                </span>
                <span class="node-item__actions" @click.stop>
                  <button
                    type="button"
                    class="node-action"
                    title="上移"
                    :disabled="index === 0"
                    @click="moveNode(index, -1)"
                  >
                    <el-icon><Top /></el-icon>
                  </button>
                  <button
                    type="button"
                    class="node-action"
                    title="下移"
                    :disabled="index === editForm.caseFlows.length - 1"
                    @click="moveNode(index, 1)"
                  >
                    <el-icon><Bottom /></el-icon>
                  </button>
                  <button
                    type="button"
                    class="node-action node-action--danger"
                    title="删除"
                    @click="removeNode(index)"
                  >
                    <el-icon><Delete /></el-icon>
                  </button>
                </span>
              </div>
              <span class="node-item__code mono" :title="nodeSubtitle(node)">{{ nodeSubtitle(node) }}</span>
            </div>
          </aside>

          <section v-if="activeNode" class="node-detail">
            <div class="node-detail__head">
              <span
                class="node-tag"
                :class="isCaseNode ? 'node-tag--case' : 'node-tag--func'"
              >
                {{ nodeTypeLabel(activeNode) }}
              </span>
              <strong class="node-detail__title">{{ activeNode.title }}</strong>
              <span class="node-detail__meta">
                <span class="node-detail__meta-label">ID:</span>
                <span class="mono">{{ activeNodeId || '—' }}</span>
                <button
                  v-if="activeNodeId"
                  type="button"
                  class="node-detail__copy"
                  title="复制 ID"
                  @click="copyNodeId"
                >
                  <el-icon><CopyDocument /></el-icon>
                </button>
              </span>
            </div>

            <div class="node-detail__tip">
              <el-icon><InfoFilled /></el-icon>
              <span>配置修改后即时生效；点击右上角「保存」后才会写入编排 yaml 文件。</span>
            </div>

            <el-tabs v-model="activeNodeTab" class="node-tabs">
              <el-tab-pane label="配置" name="config">
                <div class="param-block">
                  <div class="param-block__head">
                    <span class="param-block__title">输入参数 ({{ activeNodeInputs.length }})</span>
                    <span class="param-block__actions">
                      <el-button
                        v-if="isCaseNode"
                        link
                        type="primary"
                        size="small"
                        @click="recognizeCaseVars"
                      >
                        <el-icon><Refresh /></el-icon>
                        识别变量
                      </el-button>
                      <el-button
                        link
                        type="primary"
                        size="small"
                        @click="addParam(activeNode.input_datas)"
                      >
                        <el-icon><Plus /></el-icon>
                        添加输入
                      </el-button>
                    </span>
                  </div>

                  <div v-if="!activeNodeInputs.length" class="param-block__empty">
                    （暂无输入参数）
                  </div>
                  <div v-else class="param-table">
                    <div class="param-table__head">
                      <span>名称</span>
                      <span>值</span>
                      <span></span>
                    </div>
                    <div
                      v-for="(item, index) in activeNode.input_datas"
                      :key="`in-${index}`"
                      class="param-table__row"
                    >
                      <el-input v-model="item.name" size="small" placeholder="如 手机号" />
                      <el-input
                        v-model="item.value"
                        size="small"
                        placeholder="值或变量引用"
                      />
                      <button
                        type="button"
                        class="param-del"
                        title="删除参数"
                        @click="removeParam(activeNode.input_datas, index)"
                      >
                        <el-icon><Delete /></el-icon>
                      </button>
                    </div>
                  </div>
                </div>

                <div class="param-block">
                  <div class="param-block__head">
                    <span class="param-block__title">
                      输出参数 ({{ activeNodeOutputs.length }})
                    </span>
                    <span class="param-block__actions">
                      <el-button
                        link
                        type="primary"
                        size="small"
                        @click="addParam(activeNode.output_datas)"
                      >
                        <el-icon><Plus /></el-icon>
                        添加输出
                      </el-button>
                    </span>
                  </div>

                  <div v-if="!activeNodeOutputs.length" class="param-block__empty">
                    （暂无输出参数）
                  </div>
                  <div v-else class="param-table">
                    <div class="param-table__head">
                      <span>名称</span>
                      <span>值</span>
                      <span></span>
                    </div>
                    <div
                      v-for="(item, index) in activeNode.output_datas"
                      :key="`out-${index}`"
                      class="param-table__row"
                    >
                      <el-input v-model="item.name" size="small" placeholder="如 手机号" />
                      <el-input
                        v-model="item.value"
                        size="small"
                        placeholder="变量名，如 phone_number"
                      />
                      <button
                        type="button"
                        class="param-del"
                        title="删除参数"
                        @click="removeParam(activeNode.output_datas, index)"
                      >
                        <el-icon><Delete /></el-icon>
                      </button>
                    </div>
                  </div>
                </div>

                <p class="node-detail__hint">
                  <el-icon><InfoFilled /></el-icon>
                  <span>
                    值可以是字面量（如 13800138000）或引用上游输出（<code v-pre>{{手机号}}</code>）。
                  </span>
                </p>
              </el-tab-pane>

              <el-tab-pane v-if="isCaseNode" label="Yaml" name="yaml">
                <div v-loading="nodeCodeLoading" class="code-view">
                  <p v-if="nodeCodeMeta" class="code-view__meta mono">{{ nodeCodeMeta }}</p>
                  <p v-if="nodeCodeError" class="code-view__error">{{ nodeCodeError }}</p>
                  <div v-else class="code-view__body">
                    <pre class="code-view__gutter">{{ nodeCodeLines.join('\n') }}</pre>
                    <pre class="code-view__pre"><code class="fn-code-render" v-html="highlightedNodeCode"></code></pre>
                  </div>
                </div>
              </el-tab-pane>

              <el-tab-pane v-else label="py 脚本" name="py">
                <div v-loading="nodeCodeLoading" class="code-view">
                  <p v-if="nodeCodeMeta" class="code-view__meta mono">{{ nodeCodeMeta }}</p>
                  <p v-if="nodeCodeError" class="code-view__error">{{ nodeCodeError }}</p>
                  <div v-else class="code-view__body">
                    <pre class="code-view__gutter">{{ nodeCodeLines.join('\n') }}</pre>
                    <pre class="code-view__pre"><code class="fn-code-render" v-html="highlightedNodeCode"></code></pre>
                  </div>
                </div>
              </el-tab-pane>
            </el-tabs>
          </section>
        </div>
      </section>

      <AddNodesDialog
        v-model="nodeDialogVisible"
        :project-id="projectId"
        @confirm="appendNodes"
      />
    </div>

    <div v-else class="panel">
      <el-table v-loading="loading" :data="flows" style="width: 100%">
        <el-table-column prop="name" label="编排名称" min-width="200" show-overflow-tooltip>
          <template #default="{ row }">
            <span class="cell-strong">{{ row.name }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="description" label="说明" min-width="260" show-overflow-tooltip>
          <template #default="{ row }">
            <span :class="{ muted: !row.description }">{{ row.description || '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="节点数" width="100">
          <template #default="{ row }">
            <span class="badge" :class="{ 'badge--ok': row.nodeCount > 0 }">{{ row.nodeCount }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="updatedAt" label="更新时间" width="180">
          <template #default="{ row }">
            <span class="mono muted">{{ row.updatedAt || '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="244" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="openDetail(row)">查看</el-button>
            <el-button link type="primary" size="small" @click="openEdit(row)">编辑</el-button>
            <el-button link type="primary" size="small" class="action-copy" @click="handleCopy(row)">复制</el-button>
            <el-button link type="danger" size="small" @click="handleDelete(row)">删除</el-button>
          </template>
        </el-table-column>
        <template #empty>
          <div class="empty">
            <span class="empty__icon">
              <el-icon :size="20"><Share /></el-icon>
            </span>
            <strong>NO FLOW</strong>
            <span>暂无编排，点击右上角「新增编排」开始创建。</span>
          </div>
        </template>
      </el-table>
    </div>

    <el-dialog v-model="formVisible" title="新增编排" width="520px" append-to-body>
      <el-form ref="formRef" :model="form" :rules="rules" label-position="top">
        <el-form-item label="编排名称" prop="name">
          <el-input
            v-model="form.name"
            maxlength="80"
            placeholder="例如 登录成功 → 实现搜索功能"
            spellcheck="false"
          />
        </el-form-item>
        <el-form-item label="说明" prop="description">
          <el-input
            v-model="form.description"
            type="textarea"
            :rows="3"
            maxlength="500"
            show-word-limit
            placeholder="选填，简要说明该编排的用途"
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" @click="submit">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="detailVisible" title="编排详情" width="720px" append-to-body>
      <div v-loading="detailLoading" class="flow-detail">
        <table v-if="detail" class="flow-detail__table">
          <tbody>
            <tr>
              <th>编排名称</th>
              <td>{{ detail.name }}</td>
            </tr>
            <tr>
              <th>优先级</th>
              <td>
                <span class="flow-priority">{{ priorityText(detail.priority) }}</span>
              </td>
            </tr>
            <tr>
              <th>说明</th>
              <td :class="{ muted: !detail.description }">{{ detail.description || '—' }}</td>
            </tr>
            <tr>
              <th>标签</th>
              <td>
                <template v-if="detail.tags.length">
                  <span v-for="tag in detail.tags" :key="tag" class="flow-tag">{{ tag }}</span>
                </template>
                <span v-else class="muted">—</span>
              </td>
            </tr>
            <tr>
              <th>节点数</th>
              <td>{{ detail.nodeCount }}</td>
            </tr>
            <tr>
              <th>更新时间</th>
              <td class="mono">{{ detail.updatedAt || '—' }}</td>
            </tr>
            <tr>
              <th>ID</th>
              <td class="mono">{{ detail.id }}</td>
            </tr>
          </tbody>
        </table>

        <div class="flow-detail__hint">
          <el-icon><InfoFilled /></el-icon>
          <span>节点编辑功能开发中。当前仅展示摘要，文件内容可在工作空间页查看。</span>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<style scoped>
.flow-detail__table {
  width: 100%;
  border: 1px solid var(--line);
  border-collapse: collapse;
  font-size: 13px;
}

.flow-detail__table th,
.flow-detail__table td {
  padding: 11px 14px;
  border-bottom: 1px solid var(--line);
  text-align: left;
  vertical-align: top;
  line-height: 1.6;
  overflow-wrap: anywhere;
}

.flow-detail__table tr:last-child th,
.flow-detail__table tr:last-child td {
  border-bottom: 0;
}

.flow-detail__table th {
  width: 128px;
  color: var(--text-2);
  background: var(--surface-2);
  font-weight: 500;
  white-space: nowrap;
}

.flow-detail__table td {
  color: var(--text);
}

.flow-priority {
  display: inline-block;
  padding: 1px 8px;
  border: 1px solid var(--line-strong);
  border-radius: 3px;
  background: var(--surface-2);
  color: var(--text);
  font-family: var(--mono);
  font-size: 12px;
  line-height: 1.6;
}

.flow-tag {
  display: inline-block;
  margin: 0 6px 4px 0;
  padding: 1px 8px;
  border: 1px solid var(--line-strong);
  border-radius: 3px;
  color: var(--accent);
  font-size: 12px;
  line-height: 1.6;
}

.flow-detail__hint {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 14px;
  padding: 9px 12px;
  border: 1px solid var(--line);
  border-radius: 3px;
  background: var(--surface-2);
  color: var(--text-2);
  font-size: 12px;
  line-height: 1.6;
}

/* ---------- 编辑视图 ---------- */

.flow-editor {
  padding: 18px 20px 24px;
}

.flow-basic {
  overflow: hidden;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface-2);
}

.flow-basic__head {
  display: flex;
  align-items: center;
  gap: 12px;
  padding-right: 14px;
}

/* 基础信息折叠按钮：占满左侧，点击切换展开/收起 */
.flow-basic__collapse {
  display: flex;
  flex: 1;
  align-items: center;
  gap: 7px;
  min-width: 0;
  padding: 15px 18px;
  border: 0;
  background: transparent;
  color: var(--text);
  font-family: inherit;
  font-size: 13.5px;
  font-weight: 600;
  text-align: left;
  cursor: pointer;
  transition: background 0.15s;
}

.flow-basic__collapse:hover {
  background: var(--surface-3);
}

.flow-basic__collapse .el-icon {
  flex: none;
  color: var(--accent);
}

.flow-basic__actions {
  display: flex;
  flex: none;
  align-items: center;
  gap: 8px;
}

.flow-basic__name {
  overflow: hidden;
  max-width: 60%;
  margin-left: 2px;
  color: var(--text-2);
  font-size: 13px;
  font-weight: 400;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.flow-basic__caret {
  margin-left: auto;
  color: var(--text-3) !important;
}

.flow-basic__body {
  padding: 0 18px 16px;
}

.flow-basic__grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 150px 300px;
  gap: 14px;
}

.flow-basic__field {
  display: flex;
  flex-direction: column;
  gap: 7px;
  margin-bottom: 14px;
}

.flow-basic__label {
  color: var(--text-2);
  font-size: 12px;
}

.flow-basic__label em {
  margin-left: 2px;
  color: var(--danger);
  font-style: normal;
}

.flow-basic__id {
  display: flex;
  align-items: center;
  height: 32px;
  padding: 0 11px;
  overflow: hidden;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--surface-3);
  color: var(--text-2);
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.node-section {
  margin-top: 16px;
  padding: 16px 18px 18px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface-2);
}

.node-section__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 14px;
}

.node-section__title {
  color: var(--text);
  font-size: 13.5px;
  font-weight: 600;
}

.node-section__count {
  margin-left: 4px;
  color: var(--text-3);
  font-family: var(--mono);
  font-size: 12px;
  font-weight: 400;
}

.flow-editor__canvas {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 16px;
  min-height: 220px;
  border: 1px dashed var(--line-strong);
  border-radius: var(--radius);
  background: var(--surface-3);
}

.node-workspace {
  display: grid;
  grid-template-columns: 300px minmax(0, 1fr);
  gap: 14px;
  align-items: start;
}

.node-sidebar {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 560px;
  overflow: auto;
}

.node-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
  width: 100%;
  padding: 9px 10px 10px;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--surface-3);
  color: inherit;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s;
}

.node-item:hover {
  border-color: var(--line-strong);
}

.node-item.is-active {
  border-color: var(--accent-line);
  background: var(--accent-soft);
}

.node-item--case.is-active {
  border-color: var(--lime-line);
  background: var(--lime-soft);
}

.node-item__row {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  min-width: 0;
}

.node-item__actions {
  display: flex;
  flex: none;
  align-items: center;
  gap: 2px;
  margin-left: auto;
  opacity: 0;
  transition: opacity 0.15s;
}

.node-item.is-active .node-item__actions,
.node-item:hover .node-item__actions {
  opacity: 1;
}

.node-action {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  padding: 0;
  border: 1px solid transparent;
  border-radius: 4px;
  background: transparent;
  color: var(--text-2);
  font-size: 13px;
  cursor: pointer;
}

.node-action:hover:not(:disabled) {
  border-color: var(--line-strong);
  background: var(--surface-2);
  color: var(--text);
}

.node-action--danger:hover:not(:disabled) {
  border-color: var(--action-danger-border);
  background: var(--danger-soft);
  color: var(--danger);
}

.node-action:disabled {
  opacity: 0.3;
  cursor: not-allowed;
}

.node-item__index {
  display: flex;
  flex: none;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  margin-top: 1px;
  border: 1px solid var(--accent-line);
  border-radius: 4px;
  background: var(--accent-soft);
  color: var(--accent);
  font-family: var(--mono);
  font-size: 11px;
}

.node-item--case .node-item__index {
  border-color: var(--lime-line);
  background: var(--lime-soft);
  color: var(--lime);
}

.node-item__main {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.node-item__head {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.node-item__title {
  overflow: hidden;
  color: var(--text);
  font-size: 13px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.node-item__code {
  overflow: hidden;
  padding-left: 28px;
  color: var(--text-3);
  font-size: 11px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.node-tag {
  flex: none;
  padding: 1px 7px;
  border: 1px solid var(--accent-line);
  border-radius: var(--radius-sm);
  background: var(--accent-soft);
  color: var(--accent);
  font-size: 11px;
  line-height: 1.6;
}

.node-tag--func {
  border-color: var(--accent-line);
  background: var(--accent-soft);
  color: var(--accent);
}

.node-tag--case {
  border-color: var(--lime-line);
  background: var(--lime-soft);
  color: var(--lime);
}

.node-detail {
  min-width: 0;
  padding: 14px 16px 16px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface-3);
}

.node-detail__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.node-detail__title {
  color: var(--text);
  font-size: 14px;
  font-weight: 600;
}

.node-detail__meta {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  margin-left: auto;
  color: var(--text-2);
  font-size: 12px;
}

.node-detail__meta-label {
  flex: none;
  color: var(--text-3);
}

.node-detail__meta .mono {
  overflow: hidden;
  max-width: 300px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.node-detail__copy {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  padding: 0;
  border: 0;
  border-radius: 4px;
  background: transparent;
  color: var(--text-3);
  cursor: pointer;
}

.node-detail__copy:hover {
  background: var(--accent-soft);
  color: var(--accent);
}

.node-detail__tip {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 12px;
  padding: 9px 12px;
  border: 1px solid var(--accent-line);
  border-radius: var(--radius-sm);
  background: var(--accent-soft);
  color: var(--text-2);
  font-size: 12px;
  line-height: 1.6;
}

.node-detail__tip .el-icon {
  flex: none;
  color: var(--accent);
}

.node-tabs {
  margin-top: 10px;
}

.node-tabs :deep(.el-tabs__header) {
  margin-bottom: 14px;
}

.param-block {
  margin-bottom: 18px;
}

.param-block__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.param-block__title {
  color: var(--text-2);
  font-size: 12px;
}

.param-block__actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

.param-block__empty {
  padding: 14px;
  border: 1px dashed var(--line-strong);
  border-radius: var(--radius-sm);
  color: var(--text-3);
  font-size: 12px;
  text-align: center;
}

.param-table {
  overflow: hidden;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
}

.param-table__head,
.param-table__row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.6fr) 30px;
  gap: 10px;
  align-items: center;
  padding: 6px 10px;
}

.param-table__head {
  background: var(--surface-2);
  color: var(--text-3);
  font-size: 11.5px;
}

.param-table__row {
  border-top: 1px solid var(--line);
}

.param-del {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  padding: 0;
  border: 0;
  border-radius: 4px;
  background: transparent;
  color: var(--text-3);
  cursor: pointer;
}

.param-del:hover {
  background: var(--danger-soft);
  color: var(--danger);
}

.node-detail__hint {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  margin: 4px 0 0;
  color: var(--text-3);
  font-size: 12px;
  line-height: 1.7;
}

.node-detail__hint .el-icon {
  flex: none;
  margin-top: 3px;
}

.node-detail__hint code {
  color: var(--accent);
  font-family: var(--mono);
}

.code-view {
  min-height: 300px;
  padding: 10px 0;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--bg-deep);
}

.code-view__meta {
  margin: 0 14px 8px;
  color: var(--text-3);
  font-size: 11.5px;
}

.code-view__error {
  margin: 0 14px;
  padding: 10px 12px;
  border: 1px solid var(--action-danger-border);
  border-radius: var(--radius-sm);
  background: var(--danger-soft);
  color: var(--danger);
  font-size: 12px;
}

.code-view__body {
  display: flex;
  max-height: 420px;
  overflow: auto;
}

.code-view__gutter,
.code-view__pre {
  margin: 0;
  padding: 0 12px;
  font-family: var(--mono);
  font-size: 12px;
  line-height: 1.7;
  white-space: pre;
}

.code-view__gutter {
  position: sticky;
  left: 0;
  z-index: 1;
  flex: none;
  padding-right: 10px;
  border-right: 1px solid var(--line);
  background: var(--bg-deep);
  color: var(--text-3);
  text-align: right;
  user-select: none;
}

.code-view__pre {
  flex: 1;
  color: var(--text-2);
}

.code-view__pre code {
  color: inherit;
  font: inherit;
}

@media (max-width: 960px) {
  .flow-basic__grid {
    grid-template-columns: 1fr;
  }

  .node-workspace {
    grid-template-columns: 1fr;
  }

  .node-sidebar {
    max-height: none;
  }
}
</style>
