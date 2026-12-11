<template>
  <div class="page">
    <PageHeader
      title="智能体中心"
      subtitle="配置存储于 agent_configs 表，每个智能体在项目工作空间 .aiqe/agents 下拥有独立目录。"
      inline-subtitle
    >
      <span class="badge badge--ok">
        <i class="badge__dot"></i>
        当前项目：{{ projectName }}
      </span>
    </PageHeader>

    <div class="toolbar agent-toolbar">
      <span class="toolbar__title">智能体列表</span>
      <span class="agent-toolbar__count">共 {{ total }} 个</span>
      <span class="toolbar__spacer"></span>
      <el-button :loading="loading" :disabled="!projectId" @click="load">
        <el-icon><Refresh /></el-icon>
        刷新
      </el-button>
      <el-button type="primary" :disabled="!projectId" @click="openCreate">
        <el-icon><Plus /></el-icon>
        新增智能体
      </el-button>
    </div>

    <div v-if="!projectId" class="agent-empty">
      <el-empty description="请先在顶栏选择项目，再管理该项目的智能体" />
    </div>
    <div v-else v-loading="loading" class="agent-body">
      <el-empty
        v-if="!items.length && !loading"
        description="当前项目还没有智能体，点击「新增智能体」创建"
      />
      <div v-else class="agent-grid">
        <article v-for="row in items" :key="row.id" class="agent-card">
          <header class="agent-card__head">
            <div class="agent-card__icon">
              <el-icon :size="18"><Avatar /></el-icon>
            </div>
            <div class="agent-card__heading">
              <div class="agent-card__name" :title="row.name">{{ row.name }}</div>
              <div class="agent-card__path mono" :title="row.workspacePath">
                {{ row.workspacePath }}
              </div>
            </div>
            <el-tag v-if="row.enabled" size="small" type="success" effect="plain">启用</el-tag>
            <el-tag v-else size="small" type="info" effect="plain">停用</el-tag>
          </header>

          <p class="agent-card__desc">{{ row.description || '暂无说明' }}</p>

          <div class="agent-card__meta">
            <div class="meta-item">
              <span class="meta-item__label">绑定模型</span>
              <span class="meta-item__value" :class="{ muted: !row.model }" :title="row.model">
                {{ row.model || '未绑定' }}
              </span>
            </div>
            <div class="meta-item">
              <span class="meta-item__label">Skill 数据</span>
              <span class="meta-item__value" :class="{ muted: !row.skillCount }">
                {{ row.skillCount }} 个
              </span>
            </div>
            <div class="meta-item">
              <span class="meta-item__label">MCP 数据</span>
              <span class="meta-item__value" :class="{ muted: !row.mcpCount }">
                {{ row.mcpCount }} 个
              </span>
            </div>
          </div>

          <footer class="agent-card__foot">
            <span class="muted mono">更新于 {{ row.updatedAt || '—' }}</span>
            <div class="agent-card__actions">
              <el-button size="small" plain @click="openEdit(row)">编辑</el-button>
              <el-button size="small" plain @click="openCopy(row)">复制</el-button>
              <el-button size="small" plain type="danger" @click="handleDelete(row)">
                删除
              </el-button>
            </div>
          </footer>
        </article>
      </div>
    </div>

    <el-dialog v-model="dialogVisible" width="720px" append-to-body>
      <template #header>
        <div class="create-head">
          <div class="create-head__title">{{ editingId ? '编辑智能体' : '新增智能体' }}</div>
          <div class="create-head__sub">
            {{
              editingId
                ? '修改基础信息与绑定关系，保存后整体写回数据库'
                : '在 .aiqe/agents 下新建独立目录，并写入 agent_configs 表'
            }}
          </div>
        </div>
      </template>

      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-position="top"
        class="agent-form"
      >
        <div class="form-section">基本信息</div>
        <el-form-item label="智能体名称" prop="name">
          <el-input
            v-model="form.name"
            maxlength="100"
            show-word-limit
            placeholder="例如：需求分析智能体"
          />
          <div class="field-tip">同一项目下名称不可重复</div>
        </el-form-item>
        <el-form-item label="系统提示词">
          <el-input
            v-model="form.systemPrompt"
            type="textarea"
            :rows="5"
            maxlength="20000"
            resize="vertical"
            placeholder="例如：你是一名资深测试分析师，负责将需求拆解为可执行的测试点"
          />
          <div class="field-tip">写入配置的 system_prompt 字段</div>
        </el-form-item>

        <div class="form-section">资源绑定</div>
        <el-form-item label="绑定模型">
          <el-select
            v-model="form.modelId"
            clearable
            filterable
            :loading="bindingsLoading"
            placeholder="选择要绑定的模型"
            class="agent-form__select"
          >
            <el-option
              v-for="item in models"
              :key="item.id"
              :label="`${item.name}（${item.provider}）`"
              :value="item.id"
            />
          </el-select>
          <div class="field-tip">
            来自模型中心，接口类智能体可选语言模型，Web 类智能体可按需选择带视觉能力的模型
          </div>
        </el-form-item>

        <el-form-item label="绑定数据">
          <el-tabs v-model="activeTab" class="bind-tabs">
            <el-tab-pane label="绑定 SKILL" name="skill">
              <el-select
                v-model="form.skills"
                multiple
                filterable
                clearable
                collapse-tags
                collapse-tags-tooltip
                fit-input-width
                :max-collapse-tags="2"
                :loading="bindingsLoading"
                placeholder="勾选要绑定的 Skill（可多选）"
                no-data-text="当前项目还没有 Skill"
                popper-class="bind-select-popper"
                class="bind-select"
              >
                <el-option
                  v-for="item in skills"
                  :key="item.dirName"
                  :label="item.name"
                  :value="item.dirName"
                >
                  <span
                    class="bind-option__name"
                    @mouseenter="showDesc(item.description, $event)"
                    @mouseleave="hideDesc"
                  >
                    {{ item.name }}
                  </span>
                </el-option>
              </el-select>
              <div class="field-tip">
                来自当前项目 .aiqe/skills/ 下的 Skill（共 {{ skills.length }} 个），已选
                {{ form.skills.length }} 个
              </div>
              <div v-if="form.skills.length" class="selected-list">
                <span v-for="name in form.skills" :key="name" class="selected-chip">
                  {{ skillLabel(name) }}
                  <el-icon
                    :size="12"
                    class="selected-chip__close"
                    @click="removeSelected('skills', name)"
                  >
                    <Close />
                  </el-icon>
                </span>
              </div>
            </el-tab-pane>
            <el-tab-pane label="绑定 MCP" name="mcp">
              <el-select
                v-model="form.mcp"
                multiple
                filterable
                clearable
                collapse-tags
                collapse-tags-tooltip
                fit-input-width
                :max-collapse-tags="2"
                :loading="bindingsLoading"
                placeholder="勾选要绑定的 MCP（可多选）"
                no-data-text="当前项目还没有 MCP"
                popper-class="bind-select-popper"
                class="bind-select"
              >
                <el-option
                  v-for="item in mcpList"
                  :key="item.name"
                  :label="item.name"
                  :value="item.name"
                >
                  <span
                    class="bind-option__name"
                    @mouseenter="showDesc(item.description, $event)"
                    @mouseleave="hideDesc"
                  >
                    {{ item.name }}
                  </span>
                </el-option>
              </el-select>
              <div class="field-tip">
                来自当前项目 .aiqe/mcp/ 下的 MCP（共 {{ mcpList.length }} 个），已选
                {{ form.mcp.length }} 个
              </div>
              <div v-if="form.mcp.length" class="selected-list">
                <span v-for="name in form.mcp" :key="name" class="selected-chip">
                  {{ name }}
                  <el-icon
                    :size="12"
                    class="selected-chip__close"
                    @click="removeSelected('mcp', name)"
                  >
                    <Close />
                  </el-icon>
                </span>
              </div>
            </el-tab-pane>
          </el-tabs>
        </el-form-item>

        <el-form-item label="说明">
          <el-input
            v-model="form.description"
            type="textarea"
            :rows="3"
            maxlength="500"
            show-word-limit
            resize="vertical"
            placeholder="用一句话说明这个智能体做什么（选填）"
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submit">
          {{ editingId ? '保存' : '创建' }}
        </el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="copyVisible" width="520px" append-to-body>
      <template #header>
        <div class="create-head">
          <div class="create-head__title">复制智能体</div>
          <div class="create-head__sub">
            将「{{ copySource?.name }}」的配置复制到其他项目
          </div>
        </div>
      </template>

      <el-form
        ref="copyFormRef"
        :model="copyForm"
        :rules="copyRules"
        label-position="top"
      >
        <el-form-item label="目标项目" prop="projectId">
          <el-select
            v-model="copyForm.projectId"
            filterable
            :loading="projectsLoading"
            placeholder="选择要复制到的项目"
            no-data-text="没有其他可复制的项目"
            class="agent-form__select"
          >
            <el-option
              v-for="item in copyProjects"
              :key="item.id"
              :label="item.name"
              :value="item.id"
            />
          </el-select>
          <div class="field-tip">仅列出当前项目以外的启用项目</div>
        </el-form-item>
        <el-form-item label="复制后名称" prop="name">
          <el-input v-model="copyForm.name" maxlength="100" show-word-limit />
          <div class="field-tip">名称在目标项目中不可重复，可在此修改</div>
        </el-form-item>
        <p class="copy-note">
          复制会保留系统提示词、说明、绑定模型与启用状态；目标项目不存在的 Skill / MCP
          绑定将自动忽略，新智能体使用全新的空工作空间目录。
        </p>
      </el-form>

      <template #footer>
        <el-button @click="copyVisible = false">取消</el-button>
        <el-button type="primary" :loading="copySaving" @click="submitCopy">复制</el-button>
      </template>
    </el-dialog>

    <teleport to="body">
      <div
        v-if="hoverTip.visible"
        class="bind-desc-pop"
        :style="{ left: `${hoverTip.x}px`, top: `${hoverTip.y}px` }"
      >
        {{ hoverTip.text }}
      </div>
    </teleport>
  </div>
</template>

<script setup>
import { computed, onActivated, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import PageHeader from '@/components/PageHeader.vue'
import { useProjectStore } from '@/modules/project/store'
import { listModels } from '@/modules/model/services/modelService'
import { listSkills } from '@/modules/skill/services/skillService'
import { listMcps } from '@/modules/mcp/services/mcpService'
import {
  copyAgent,
  createAgent,
  deleteAgent,
  getAgent,
  listAgents,
  updateAgent
} from '../services/agentService'

const projectStore = useProjectStore()
const projectId = computed(() => projectStore.state.current?.id ?? null)
const projectName = computed(() => projectStore.state.current?.name || '未选择项目')

const loading = ref(false)
const saving = ref(false)
const items = ref([])
const total = ref(0)

const dialogVisible = ref(false)
const editingId = ref(null)
const formRef = ref(null)
const form = reactive({
  name: '',
  systemPrompt: '',
  description: '',
  modelId: null,
  skills: [],
  mcp: []
})

const activeTab = ref('skill')
/** 下拉选项悬停时展示的说明浮层 */
const hoverTip = reactive({ visible: false, text: '', x: 0, y: 0 })
const bindingsLoading = ref(false)
const models = ref([])
const skills = ref([])
const mcpList = ref([])

/** 复制弹窗：选择目标项目与复制后的名称 */
const copyVisible = ref(false)
const copySaving = ref(false)
const copyFormRef = ref(null)
const copySource = ref(null)
const copyForm = reactive({ projectId: null, name: '' })
const projectsLoading = ref(false)
const copyProjects = computed(() =>
  projectStore.state.projects.filter((item) => item.id !== projectId.value)
)

const nameRules = [
  { required: true, message: '请输入智能体名称', trigger: 'blur' },
  { max: 100, message: '名称不能超过 100 位', trigger: 'blur' },
  {
    validator: (rule, value, callback) => {
      const text = (value || '').trim()
      if (!text) return callback()
      if (/[\\/:*?"<>|]/.test(text) || text.includes('..') || text.startsWith('.')) {
        return callback(new Error('名称不能包含 \\ / : * ? " < > |，且不能以点开头'))
      }
      callback()
    },
    trigger: 'blur'
  }
]

const rules = {
  name: nameRules
}

const copyRules = {
  projectId: [{ required: true, message: '请选择目标项目', trigger: 'change' }],
  name: nameRules
}

async function load() {
  if (!projectId.value) {
    items.value = []
    total.value = 0
    return
  }
  loading.value = true
  try {
    const data = await listAgents(projectId.value)
    items.value = data.items
    total.value = data.total
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    loading.value = false
  }
}

function resetForm() {
  form.name = ''
  form.systemPrompt = ''
  form.description = ''
  form.modelId = null
  form.skills = []
  form.mcp = []
  activeTab.value = 'skill'
}

/** 加载可绑定的模型、Skill 与 MCP（均按当前项目） */
async function loadBindings() {
  if (!projectId.value) return
  bindingsLoading.value = true
  try {
    const [modelItems, skillData, mcpData] = await Promise.all([
      listModels(),
      listSkills(projectId.value),
      listMcps(projectId.value)
    ])
    models.value = modelItems
    skills.value = skillData.items
    mcpList.value = mcpData.items
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    bindingsLoading.value = false
  }
}

/** Skill 目录名转换为展示名称 */
function skillLabel(dirName) {
  return skills.value.find((item) => item.dirName === dirName)?.name || dirName
}

/** 移除已选绑定项 */
function removeSelected(key, value) {
  form[key] = form[key].filter((item) => item !== value)
}

/** 悬停下拉选项时定位并展示说明浮层 */
function showDesc(text, event) {
  const rect = event.currentTarget.getBoundingClientRect()
  const width = 320
  let x = rect.right + 12
  if (x + width > window.innerWidth - 8) x = rect.left - width - 12
  hoverTip.text = text || '无说明'
  hoverTip.x = Math.max(8, x)
  hoverTip.y = rect.top
  hoverTip.visible = true
}

/** 隐藏说明浮层 */
function hideDesc() {
  hoverTip.visible = false
}

watch([activeTab, dialogVisible], hideDesc)

function openCreate() {
  editingId.value = null
  resetForm()
  dialogVisible.value = true
  formRef.value?.clearValidate()
  loadBindings()
}

async function openEdit(row) {
  try {
    const [detail] = await Promise.all([getAgent(row.id), loadBindings()])
    editingId.value = row.id
    form.name = detail.name
    form.systemPrompt = detail.systemPrompt || ''
    form.description = detail.description || ''
    form.modelId = detail.modelId
    form.skills = [...(detail.skills || [])]
    form.mcp = [...(detail.mcp || [])]
    activeTab.value = 'skill'
    dialogVisible.value = true
    formRef.value?.clearValidate()
  } catch (error) {
    ElMessage.error(error.message)
  }
}

async function submit() {
  try {
    await formRef.value.validate()
  } catch {
    return
  }
  saving.value = true
  try {
    if (editingId.value) {
      await updateAgent(editingId.value, {
        name: form.name.trim(),
        systemPrompt: form.systemPrompt,
        description: form.description,
        modelId: form.modelId,
        skills: form.skills,
        mcp: form.mcp
      })
      ElMessage.success('智能体已保存')
    } else {
      await createAgent({
        projectId: projectId.value,
        name: form.name.trim(),
        systemPrompt: form.systemPrompt,
        description: form.description,
        modelId: form.modelId,
        skills: form.skills,
        mcp: form.mcp
      })
      ElMessage.success('智能体已创建')
    }
    dialogVisible.value = false
    await load()
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    saving.value = false
  }
}

/** 打开复制弹窗：名称默认「原名-副本」，超长时截断原名 */
async function openCopy(row) {
  copySource.value = row
  copyForm.projectId = null
  const suffix = '-副本'
  copyForm.name = `${row.name.slice(0, 100 - suffix.length)}${suffix}`
  copyVisible.value = true
  copyFormRef.value?.clearValidate()
  projectsLoading.value = true
  try {
    await projectStore.loadProjects()
    copyForm.projectId = copyProjects.value[0]?.id ?? null
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    projectsLoading.value = false
  }
}

/** 提交复制：目标项目缺失的绑定由后端过滤，成功后就提示被忽略项 */
async function submitCopy() {
  try {
    await copyFormRef.value.validate()
  } catch {
    return
  }
  copySaving.value = true
  try {
    const result = await copyAgent(copySource.value.id, {
      projectId: copyForm.projectId,
      name: copyForm.name.trim()
    })
    const targetName =
      copyProjects.value.find((item) => item.id === copyForm.projectId)?.name || ''
    ElMessage.success(`智能体已复制到「${targetName}」`)
    const ignored = []
    if (result.skippedSkills.length) {
      ignored.push(`Skill：${result.skippedSkills.join('、')}`)
    }
    if (result.skippedMcp.length) {
      ignored.push(`MCP：${result.skippedMcp.join('、')}`)
    }
    if (ignored.length) {
      ElMessage.warning(`目标项目缺少以下绑定，已自动忽略：${ignored.join('；')}`)
    }
    copyVisible.value = false
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    copySaving.value = false
  }
}

async function handleDelete(row) {
  try {
    await ElMessageBox.confirm(
      `删除后将同时移除数据库记录与目录 ${row.workspacePath || '.aiqe/agents/'}，且无法恢复，是否继续？`,
      '删除智能体',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' }
    )
  } catch {
    return
  }
  try {
    await deleteAgent(row.id)
    ElMessage.success('智能体已删除')
    await load()
  } catch (error) {
    ElMessage.error(error.message)
  }
}

watch(projectId, load)
onMounted(load)
onActivated(load)
</script>

<style scoped>
.agent-toolbar {
  margin-bottom: 14px;
}

.agent-toolbar__count {
  margin-left: 10px;
  font-size: 12.5px;
  color: var(--text-3);
}

.agent-body {
  min-height: 200px;
}

.agent-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(330px, 1fr));
  gap: 14px;
}

.agent-card {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 16px 18px;
  border: 1px solid var(--line);
  border-radius: var(--radius-lg);
  background: var(--surface);
  transition: border-color 0.2s ease, transform 0.2s ease;
}

.agent-card:hover {
  border-color: var(--accent);
  transform: translateY(-2px);
}

.agent-card__head {
  display: flex;
  align-items: center;
  gap: 10px;
}

.agent-card__icon {
  display: grid;
  place-items: center;
  flex-shrink: 0;
  width: 36px;
  height: 36px;
  border-radius: 10px;
  color: var(--accent);
  background: var(--accent-soft, rgba(0, 200, 255, 0.12));
}

.agent-card__heading {
  min-width: 0;
  flex: 1;
}

.agent-card__name {
  overflow: hidden;
  font-size: 14px;
  font-weight: 700;
  color: var(--text);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.agent-card__path {
  overflow: hidden;
  margin-top: 2px;
  font-size: 11.5px;
  color: var(--text-3);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.agent-card__desc {
  display: -webkit-box;
  overflow: hidden;
  margin: 0;
  min-height: 38px;
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--text-2);
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.agent-card__meta {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
  padding: 10px 12px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--bg-deep);
}

.meta-item {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.meta-item__label {
  font-size: 11.5px;
  color: var(--text-3);
}

.meta-item__value {
  overflow: hidden;
  font-family: var(--font-mono);
  font-size: 12.5px;
  color: var(--text);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.agent-card__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding-top: 2px;
  font-size: 12px;
}

.agent-card__actions {
  display: flex;
  gap: 6px;
}

.create-head__title {
  font-size: 17px;
  font-weight: 700;
  color: var(--text);
}

.create-head__sub {
  margin-top: 4px;
  font-size: 12.5px;
  color: var(--text-3);
}

.field-tip {
  margin-top: 5px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--text-3);
}

.copy-note {
  margin: 4px 0 0;
  padding: 10px 12px;
  border: 1px dashed var(--line);
  border-radius: 8px;
  background: var(--bg-deep);
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--text-2);
}

.agent-form__select {
  width: 100%;
}

.form-section {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 6px 0 14px;
  font-size: 13px;
  font-weight: 700;
  color: var(--text);
}

.form-section::before {
  content: '';
  width: 3px;
  height: 13px;
  border-radius: 2px;
  background: var(--accent);
}

.form-section:not(:first-child) {
  margin-top: 10px;
}

.bind-tabs {
  width: 100%;
  min-width: 0;
}

.bind-tabs :deep(.el-tabs__header) {
  margin-bottom: 10px;
}

.bind-tabs :deep(.el-tabs__content) {
  min-width: 0;
  overflow: hidden;
}

.bind-select {
  width: 100%;
}

.bind-option__name {
  display: block;
  width: 100%;
  overflow: hidden;
  font-size: 13px;
  line-height: 1.4;
  color: var(--text);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.selected-list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;
}

.selected-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 8px;
  border: 1px solid var(--accent);
  border-radius: 6px;
  background: var(--accent-soft, rgba(0, 220, 255, 0.08));
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--text);
}

.selected-chip__close {
  color: var(--text-3);
  cursor: pointer;
  transition: color 0.15s ease;
}

.selected-chip__close:hover {
  color: var(--accent);
}

.agent-empty {
  padding: 12px 0;
}
</style>

<style>
.bind-select-popper .el-select-dropdown__item {
  height: auto;
  padding: 6px 12px;
  overflow: hidden;
  line-height: 1.4;
}

.bind-desc-pop {
  position: fixed;
  z-index: 3000;
  width: 320px;
  padding: 10px 12px;
  border: 1px solid var(--tip-border);
  border-radius: 8px;
  background: var(--tip-bg);
  box-shadow: var(--tip-shadow);
  color: var(--tip-text-2);
  font-size: 12.5px;
  line-height: 1.6;
  word-break: break-word;
  white-space: normal;
  pointer-events: none;
}
</style>
