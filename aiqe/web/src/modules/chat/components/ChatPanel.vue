<template>
  <div class="chat-panel">
    <header class="chat-head">
      <el-select
        v-model="agentId"
        class="chat-head__agent"
        size="small"
        clearable
        placeholder="选择智能体"
        data-testid="chat-agent-select"
        :disabled="sending"
        @change="onAgentChange"
      >
        <el-option
          v-for="item in agents"
          :key="item.id"
          :label="item.name"
          :value="item.id"
        />
      </el-select>

      <div class="chat-head__meta" data-testid="chat-agent-info">
        <span class="chat-head__model">模型：{{ currentModelLabel }}</span>
        <span class="chat-head__badge mono">Skill {{ selectedAgent?.skillCount ?? 0 }}</span>
        <span class="chat-head__badge mono">MCP {{ selectedAgent?.mcpCount ?? 0 }}</span>
      </div>
    </header>

    <section class="chat-path">
      <button
        type="button"
        class="chat-path__toggle"
        data-testid="chat-path-toggle"
        @click="pathInfoOpen = !pathInfoOpen"
      >
        <el-icon><FolderOpened /></el-icon>
        <span>路径信息</span>
        <el-icon class="chat-path__arrow" :class="{ 'is-open': pathInfoOpen }">
          <ArrowDown />
        </el-icon>
      </button>
      <div v-if="pathInfoOpen" class="chat-path__body" data-testid="chat-path-info">
        <p>
          <span class="chat-path__label">工作目录：</span>
          <span class="chat-path__value mono" :title="workspacePath">
            {{ workspacePath || '未绑定工作空间' }}
          </span>
        </p>
        <p>
          <span class="chat-path__label">对话归档：</span>
          <span class="chat-path__value mono" :title="archivePath">
            {{ archivePath || '尚未创建会话' }}
          </span>
        </p>
        <p v-if="activeSession">
          <span class="chat-path__label">当前会话：</span>
          <span class="chat-path__value" :title="activeSession.title">
            #{{ activeSession.id }} {{ activeSession.title || '未命名' }}（{{
              activeSession.status === 'running' ? '运行中' : '已停止'
            }}）
          </span>
        </p>
      </div>
    </section>

    <div ref="listRef" class="chat-body">
      <div v-if="!messages.length" class="chat-empty">
        <svg class="chat-empty__art" viewBox="0 0 120 120" aria-hidden="true">
          <rect x="22" y="30" width="76" height="48" rx="8" fill="none" stroke="currentColor" stroke-width="2" opacity="0.55" />
          <path d="M38 78 L38 92 L54 78" fill="none" stroke="currentColor" stroke-width="2" opacity="0.55" stroke-linejoin="round" />
          <rect x="34" y="42" width="52" height="5" rx="2.5" fill="currentColor" opacity="0.5" />
          <rect x="34" y="54" width="36" height="5" rx="2.5" fill="currentColor" opacity="0.32" />
        </svg>
        <p class="chat-empty__title">
          {{
            loadingHistory
              ? '正在加载历史消息…'
              : activeSession
                ? `当前会话「${activeSession.title || '未命名'}」`
                : '发一句话，开始和 AI 对话'
          }}
        </p>
        <p v-if="loadingHistory" class="chat-empty__tip">正在拉取该会话的历史对话，请稍候</p>
        <p v-else-if="activeSession" class="chat-empty__tip">
          {{
            activeSession.status === 'stopped'
              ? '该会话已停止，重新发送前请先新建会话'
              : '会话上下文已就绪，可直接输入消息继续追加对话'
          }}
        </p>
        <p v-else class="chat-empty__tip">例如：帮我写一个登录接口的测试用例</p>
        <p v-if="!activeSession" class="chat-empty__tip">可在下方选择知识库或提示词，再描述你的任务</p>
        <p class="chat-empty__bound">
          已绑定工作空间：{{ projectStore.state.current?.name || '未选择项目' }}
        </p>
      </div>

      <div
        v-for="msg in messages"
        :key="msg.id"
        class="chat-row"
        :class="`chat-row--${msg.role}`"
        data-testid="chat-message"
      >
        <div class="chat-msg">
          <div class="chat-msg__meta">
            <span class="chat-msg__name">{{ msg.role === 'user' ? '我' : 'AIQE 助手' }}</span>
            <span v-if="msg.queued" class="chat-msg__queued">排队中</span>
            <span class="chat-msg__time">{{ msg.time }}</span>
          </div>

          <div v-if="msg.content" class="chat-msg__content" v-html="renderMarkdown(msg.content)"></div>

          <div v-else-if="msg.streaming" class="chat-msg__thinking">
            <span class="chat-msg__dots"><i></i><i></i><i></i></span>
            <span class="chat-msg__thinking-text">{{ msg.status || '思考中…' }}</span>
            <span v-if="waitedText(msg)" class="chat-msg__waited mono">{{ waitedText(msg) }}</span>
          </div>

          <p v-if="msg.streaming && msg.content && msg.status" class="chat-msg__status">
            {{ msg.status }}
          </p>

          <p v-if="msg.stopped" class="chat-msg__stopped">已停止生成，可继续输入追加消息</p>

          <p v-if="msg.error" class="chat-msg__error">{{ msg.error }}</p>
        </div>
      </div>
    </div>

    <footer class="chat-compose">
      <div v-if="selectedKnowledge.length" class="chat-kb-selected" data-testid="chat-kb-selected">
        <span class="chat-kb-selected__label">已选知识库</span>
        <span
          v-for="item in selectedKnowledge"
          :key="item.key"
          class="chat-kb-selected__tag mono"
          :title="item.label"
        >
          {{ item.label }}
        </span>
      </div>

      <div v-if="skillPickerVisible" class="chat-skill-picker" data-testid="chat-skill-picker">
        <div class="chat-skill-picker__head">
          <span>当前智能体技能</span>
          <span class="chat-skill-picker__count mono">共 {{ filteredSkills.length }} 个</span>
        </div>
        <p v-if="!filteredSkills.length" class="chat-skill-picker__empty">没有匹配的技能</p>
        <ul v-else class="chat-skill-list">
          <li v-for="(name, index) in filteredSkills" :key="name">
            <button
              type="button"
              class="chat-skill-item"
              :class="{ 'is-active': index === activeSkillIndex }"
              data-testid="chat-skill-item"
              @mousedown.prevent="applySkill(name)"
            >
              <el-icon :size="13"><MagicStick /></el-icon>
              <span class="chat-skill-item__name">/{{ name }}</span>
            </button>
          </li>
        </ul>
        <p class="chat-skill-picker__tip">↑↓ 选择，Enter 确认，Esc 关闭</p>
      </div>

      <textarea
        ref="inputRef"
        v-model="input"
        class="chat-compose__input"
        data-testid="chat-input"
        rows="3"
        :placeholder="inputPlaceholder"
        @keydown="handleInputKeydown"
        @blur="closeSkillPicker"
      ></textarea>

      <div class="chat-compose__bar">
        <div class="chat-compose__tools">
          <el-popover
            v-model:visible="knowledgePickerVisible"
            placement="top-start"
            :width="320"
            trigger="click"
            popper-class="chat-kb-popper"
            @show="loadKnowledgeTree"
          >
            <template #reference>
              <button
                class="chat-chip"
                type="button"
                data-testid="chat-knowledge-btn"
                :disabled="!projectId"
                title="选择知识库文件夹"
              >
                <el-icon :size="15"><FolderOpened /></el-icon>
                <span>知识库</span>
              </button>
            </template>

            <div class="chat-kb-panel" data-testid="chat-kb-panel">
              <div class="chat-kb-panel__head">
                <span>选择知识库文件夹</span>
                <button
                  v-if="selectedKnowledge.length"
                  type="button"
                  class="chat-kb-panel__clear"
                  @click="clearKnowledge"
                >
                  清空
                </button>
              </div>
              <p v-if="knowledgeLoading" class="chat-kb-panel__state">加载中…</p>
              <p v-else-if="!knowledgeTree.length" class="chat-kb-panel__state">
                当前项目暂无知识库文件夹
              </p>
              <el-tree
                v-else
                ref="knowledgeTreeRef"
                :data="knowledgeTree"
                :props="{ label: 'name', children: 'children' }"
                node-key="key"
                show-checkbox
                check-strictly
                default-expand-all
                :expand-on-click-node="false"
                data-testid="chat-kb-tree"
                @check="handleKnowledgeCheck"
              />
            </div>
          </el-popover>

          <el-popover
            v-model:visible="promptPickerVisible"
            placement="top-start"
            :width="400"
            trigger="click"
            popper-class="chat-prompt-popper"
            :show-arrow="false"
            @show="loadPromptOptions"
          >
            <template #reference>
              <button
                class="chat-chip"
                type="button"
                data-testid="chat-prompt-btn"
                :disabled="sending"
                title="从提示词中心选择提示词填入输入框"
              >
                <el-icon :size="15"><ChatLineSquare /></el-icon>
                <span>提示词</span>
              </button>
            </template>

            <div class="chat-prompt-panel" data-testid="chat-prompt-panel">
              <header class="chat-prompt-panel__head">
                <span>提示词中心</span>
                <span class="chat-prompt-panel__count">共 {{ promptOptions.length }} 条</span>
              </header>

              <p v-if="promptLoading" class="chat-prompt-panel__state">加载中…</p>
              <p v-else-if="!promptOptions.length" class="chat-prompt-panel__state">
                暂无提示词，可前往「提示词中心」维护
              </p>
              <ul v-else class="chat-prompt-list">
                <li v-for="item in promptOptions" :key="item.id">
                  <button
                    type="button"
                    class="chat-prompt-item"
                    data-testid="chat-prompt-item"
                    @click="applyPrompt(item)"
                  >
                    <span class="chat-prompt-item__name">{{ item.name }}</span>
                    <span class="chat-prompt-item__summary">{{ promptSummary(item.content) }}</span>
                  </button>
                </li>
              </ul>
            </div>
          </el-popover>

          <el-select
            v-model="modelId"
            class="chat-compose__model"
            size="small"
            placeholder="模型中心未配置"
            data-testid="chat-model-select"
            :disabled="sending || agentModelLocked"
            @change="rememberModel"
          >
            <el-option
              v-for="item in models"
              :key="item.id"
              :label="item.isDefault ? `${item.name}（默认）` : item.name"
              :value="item.id"
            />
          </el-select>
        </div>

        <div class="chat-compose__send">
          <button
            v-if="sending"
            class="chat-stop"
            data-testid="chat-stop"
            type="button"
            title="停止当前回复，保留已生成内容，会话仍可继续追加"
            @click="stopReply"
          >
            <el-icon :size="14"><VideoPause /></el-icon>
            <span>停止</span>
          </button>
          <button
            class="chat-send"
            data-testid="chat-send"
            type="button"
            :disabled="!input.trim()"
            :title="sending ? '当前回复结束后自动发送' : '发送消息'"
            @click="send"
          >
            <el-icon :size="15"><Position /></el-icon>
            <span>{{ sending ? '追加' : '发送' }}</span>
          </button>
        </div>
      </div>
    </footer>

    <el-drawer
      v-model="historyVisible"
      size="420px"
      append-to-body
      :show-close="false"
      class="chat-history-drawer"
    >
      <template #header>
        <div class="chat-history__titlebar">
          <h3>历史记录</h3>
          <button
            type="button"
            class="chat-history__close"
            data-testid="chat-history-close"
            aria-label="关闭历史记录"
            @click="closeHistory"
          >
            ×
          </button>
        </div>
      </template>
      <div class="chat-history">
        <div class="chat-history__head">
          <span>共 {{ sessions.length }} 条会话</span>
          <el-button size="small" :loading="historyLoading" @click="loadSessions">刷新</el-button>
        </div>
        <el-empty
          v-if="!sessions.length && !historyLoading"
          description="当前项目还没有会话记录"
        />
        <article
          v-for="row in sessions"
          :key="row.id"
          class="chat-history__item"
          :class="{ 'is-active': activeSession?.id === row.id }"
        >
          <header class="chat-history__item-head">
            <strong>{{ row.title }}</strong>
            <el-tag
              size="small"
              effect="plain"
              :type="row.status === 'running' ? 'success' : 'info'"
            >
              {{ row.status === 'running' ? '运行中' : '已停止' }}
            </el-tag>
          </header>
          <p
            class="chat-history__preview"
            :class="{ 'is-empty': !row.firstMessage }"
            :title="row.firstMessage || '暂无提问'"
          >
            {{ row.firstMessage || '暂无提问' }}
          </p>
          <p class="chat-history__meta">
            <span>{{ row.sessionType }}</span>
            <span>{{ row.agentName || '默认对话' }}</span>
            <span>{{ row.createdAt }}</span>
          </p>
          <p class="chat-history__cwd mono" :title="row.cwd">
            {{ row.cwd || '未绑定工作空间' }}
          </p>
          <footer class="chat-history__actions">
            <el-button size="small" plain @click="restoreSession(row)">恢复会话</el-button>
            <el-button
              v-if="row.status === 'running'"
              size="small"
              plain
              type="danger"
              @click="handleStopSession(row)"
            >
              停止
            </el-button>
          </footer>
        </article>
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { read, write } from '@/core/storage'
import { getAgent, listAgents } from '@/modules/agent/services/agentService'
import { getKnowledgeTree } from '@/modules/knowledge/services/knowledgeService'
import { listModels } from '@/modules/model/services/modelService'
import { listPrompts } from '@/modules/prompt/services/promptService'
import { useProjectStore } from '@/modules/project/store'
import { streamChat } from '../services/chatService'
import { createSession, getSession, getSessionMessages, listSessions, stopSession } from '../services/sessionService'
import { renderMarkdown } from '../utils/markdown'

const projectStore = useProjectStore()
const projectId = computed(() => projectStore.state.current?.id ?? null)

const messages = ref([])
const input = ref('')
const inputRef = ref(null)
const sending = ref(false)
// 待发送队列：AI 回复期间提交的内容先排队，回复结束或被停止后按顺序发送
const pending = ref([])
const listRef = ref(null)
// 恢复会话时加载历史消息的状态；historyToken 用于作废过期的加载结果
const loadingHistory = ref(false)
let historyToken = 0

/** 输入框占位提示：回复期间提示可继续输入并追加 */
const inputPlaceholder = computed(() =>
  sending.value
    ? 'AI 正在回复，可继续输入，回车追加到当前会话'
    : '输入你的问题…  输入 "/" 可加载技能'
)

/* ---------- 知识库选择 ---------- */

const KNOWLEDGE_ROOT = 'AI-知识库'

const knowledgePickerVisible = ref(false)
const knowledgeLoading = ref(false)
const knowledgeTree = ref([])
const knowledgeTreeRef = ref(null)
const selectedKnowledge = ref([])

/** 树节点补上唯一 key 与工作空间相对路径（根节点 path 为空，key 用 __root__ 兜底） */
function decorateKnowledgeNode(node) {
  return {
    key: node.path || '__root__',
    name: node.name,
    path: node.path,
    fullPath: node.path ? `${KNOWLEDGE_ROOT}/${node.path}` : KNOWLEDGE_ROOT,
    children: (node.children || []).map(decorateKnowledgeNode)
  }
}

/** 每次打开弹层都重新拉取目录结构，并回显已勾选项 */
async function loadKnowledgeTree() {
  if (!projectId.value) {
    knowledgeTree.value = []
    return
  }
  knowledgeLoading.value = true
  try {
    knowledgeTree.value = [decorateKnowledgeNode(await getKnowledgeTree(projectId.value))]
    await nextTick()
    knowledgeTreeRef.value?.setCheckedKeys(selectedKnowledge.value.map((item) => item.key))
  } catch (error) {
    knowledgeTree.value = []
    ElMessage.error(error.message || '知识库加载失败')
  } finally {
    knowledgeLoading.value = false
  }
}

/** 勾选变化：只保留文件夹清单用于展示与注入 */
function handleKnowledgeCheck() {
  const nodes = knowledgeTreeRef.value?.getCheckedNodes() || []
  selectedKnowledge.value = nodes.map((node) => ({ key: node.key, label: node.fullPath }))
}

function clearKnowledge() {
  selectedKnowledge.value = []
  knowledgeTreeRef.value?.setCheckedKeys([])
}

/** 未选知识库时保持原样，选中时把注入指令前置到用户输入 */
function buildOutgoingMessage(text) {
  if (!selectedKnowledge.value.length) return text
  const lines = selectedKnowledge.value.map((item, index) => `${index + 1}. ${item.label}`)
  return [
    '任务执行需要参考以下知识库内容：',
    ...lines,
    '请优先读取并依据上述知识库中的相关内容完成任务；引用结论时注明来源文件。',
    '',
    text
  ].join('\n')
}

/* ---------- 「/」技能选择 ---------- */

const skillPickerVisible = ref(false)
const skillQuery = ref('')
const activeSkillIndex = ref(0)

/** 当前智能体绑定的技能，按 / 后的关键字过滤 */
const filteredSkills = computed(() => {
  const skills = agentDetail.value?.skills || []
  const query = skillQuery.value.trim().toLowerCase()
  return query ? skills.filter((name) => name.toLowerCase().includes(query)) : skills
})

watch(input, (value) => {
  // 仅匹配「/关键字」且不含空白，选中技能后带空格不会再次唤起
  const match = /^\/([^\s]*)$/.exec(value)
  if (!match || !agentDetail.value?.skills?.length) {
    skillPickerVisible.value = false
    return
  }
  skillQuery.value = match[1]
  activeSkillIndex.value = 0
  skillPickerVisible.value = true
})

function closeSkillPicker() {
  skillPickerVisible.value = false
}

/** 选中技能：把 /技能名 填入输入框，光标留在其后继续补充需求 */
function applySkill(name) {
  input.value = `/${name} `
  skillPickerVisible.value = false
  nextTick(() => inputRef.value?.focus())
}

/** 技能弹层打开时接管上下键 / Enter / Esc，其余情况按 Enter 发送 */
function handleInputKeydown(event) {
  if (skillPickerVisible.value) {
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault()
      const total = filteredSkills.value.length
      if (!total) return
      const step = event.key === 'ArrowDown' ? 1 : -1
      activeSkillIndex.value = (activeSkillIndex.value + step + total) % total
      return
    }
    if (event.key === 'Enter') {
      event.preventDefault()
      const skill = filteredSkills.value[activeSkillIndex.value]
      if (skill) applySkill(skill)
      return
    }
    if (event.key === 'Escape') {
      event.preventDefault()
      skillPickerVisible.value = false
      return
    }
  }

  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    send()
  }
}

/* ---------- 提示词快捷选择 ---------- */

const promptPickerVisible = ref(false)
const promptOptions = ref([])
const promptLoading = ref(false)

/** 内容摘要最多展示 80 字，超出部分省略 */
function promptSummary(content) {
  const text = (content || '').replace(/\s+/g, ' ').trim()
  return text.length > 80 ? `${text.slice(0, 80)}…` : text
}

/** 每次打开弹层都拉取最新提示词，避免与提示词中心维护结果不一致 */
async function loadPromptOptions() {
  promptLoading.value = true
  try {
    promptOptions.value = await listPrompts()
  } catch (error) {
    promptOptions.value = []
    ElMessage.error(error.message || '提示词加载失败')
  } finally {
    promptLoading.value = false
  }
}

/** 选中提示词：内容填入输入框（已有草稿时追加），用户可继续补充后发送 */
function applyPrompt(prompt) {
  const content = prompt.content || ''
  const draft = input.value.trim()
  input.value = draft ? `${draft.replace(/\s+$/, '')}\n\n${content}` : content
  promptPickerVisible.value = false
  nextTick(() => inputRef.value?.focus())
  ElMessage.success(`已填入提示词「${prompt.name}」`)
}

/* ---------- 模型选择 ---------- */

const models = ref([])
const modelId = ref(null)
const MODEL_STORAGE_KEY = 'chat:modelId'

/** 记住用户手动选择的模型；未选时后端自动使用默认模型 */
function rememberModel(value) {
  write(MODEL_STORAGE_KEY, value ?? '')
}

/** 加载模型中心列表：优先恢复上次选择，否则选中默认模型 */
async function loadModels() {
  try {
    models.value = await listModels()
  } catch {
    models.value = []
    return
  }
  const saved = Number(read(MODEL_STORAGE_KEY, '')) || null
  const matched = models.value.some((item) => item.id === saved)
  modelId.value = matched
    ? saved
    : models.value.find((item) => item.isDefault)?.id ?? null
}

/* ---------- 智能体选择 ---------- */

const agents = ref([])
const agentId = ref(null)
const agentDetail = ref(null)

const selectedAgent = computed(
  () => agents.value.find((item) => item.id === agentId.value) ?? null
)

/** 智能体绑定了模型时，模型由智能体决定，模型下拉只读展示 */
const agentModelLocked = computed(() => Boolean(selectedAgent.value?.modelId))

/** 顶部展示的模型名：智能体绑定模型优先，其次当前选择/默认模型 */
const currentModelLabel = computed(() => {
  if (selectedAgent.value?.model) return selectedAgent.value.model
  const hit =
    models.value.find((item) => item.id === modelId.value) ||
    models.value.find((item) => item.isDefault)
  return hit?.name || '未绑定'
})

/** 加载当前项目的智能体；切换项目后清空选择并重新拉取 */
async function loadAgents() {
  if (!projectId.value) {
    agents.value = []
    agentId.value = null
    return
  }
  try {
    agents.value = (await listAgents(projectId.value)).items
  } catch {
    agents.value = []
  }
  if (!agents.value.some((item) => item.id === agentId.value)) agentId.value = null
}

/** 智能体详情：Skill / MCP 列表与系统提示词，用于只读展示 */
async function loadAgentDetail(id) {
  agentDetail.value = null
  if (!id) return
  try {
    agentDetail.value = await getAgent(id)
  } catch {
    agentDetail.value = null
  }
}

/* ---------- 会话 ---------- */

const activeSession = ref(null)
const sessions = ref([])
const historyVisible = ref(false)
const historyLoading = ref(false)
const sessionId = ref('')

/** 路径信息折叠状态与展示值 */
const pathInfoOpen = ref(true)
const workspacePath = computed(() => projectStore.state.current?.workspacePath || '')
const archivePath = computed(() => activeSession.value?.cwd || '')

const SESSION_STORAGE_KEY = 'chat:activeSession'

/** 当前项目记录最近使用的会话主键，刷新后可恢复 */
function sessionStorageKey() {
  return `${SESSION_STORAGE_KEY}:${projectId.value ?? 'global'}`
}

function rememberSession(row) {
  write(sessionStorageKey(), row?.id ?? '')
}

/** 应用一条会话记录：固定 acp_session_id，按记录恢复智能体 */
function applySession(row) {
  activeSession.value = row
  sessionId.value = row.acpSessionId
  agentId.value = row.agentId ?? null
  rememberSession(row)
  loadAgentDetail(row.agentId)
  if (row.agentId && selectedAgent.value?.modelId) modelId.value = selectedAgent.value.modelId
}

/** 解除当前会话上下文（切换项目 / 智能体时） */
function resetSessionContext() {
  activeSession.value = null
  sessionId.value = ''
  pending.value = []
  historyToken += 1
  loadingHistory.value = false
  rememberSession(null)
}

/** 选中智能体：刷新 Skill / MCP 展示，并另起新会话避免能力与 cwd 串台 */
async function onAgentChange() {
  if (selectedAgent.value?.modelId) modelId.value = selectedAgent.value.modelId
  await loadAgentDetail(agentId.value)
  if (activeSession.value) {
    resetSessionContext()
    messages.value = []
    ElMessage.info('已切换智能体，发送消息时将创建新会话')
  }
}

onMounted(async () => {
  loadModels()
  await loadAgents()
  await restoreActiveSession()
})

let seq = 0

function createSessionId() {
  if (window.crypto?.randomUUID) return window.crypto.randomUUID()
  return `${Date.now()}-${Math.random().toString(16).slice(2, 10)}`
}

/** 恢复上次使用的会话记录（仍存在时），并回显历史消息 */
async function restoreActiveSession() {
  const saved = Number(read(sessionStorageKey(), '')) || null
  if (!saved) return
  try {
    applySession(await getSession(saved))
    await loadHistory()
  } catch {
    rememberSession(null)
  }
}

/** 历史消息映射为气泡：时间只保留时分 */
function mapHistoryMessages(items) {
  return items.map((item) => ({
    id: ++seq,
    role: item.role === 'user' ? 'user' : 'agent',
    content: item.content,
    time: (item.createdAt || '').slice(11, 16),
    streaming: false,
    error: ''
  }))
}

/** 拉取当前会话的历史消息并回显；已切换会话或已发送新消息时丢弃过期结果 */
async function loadHistory() {
  const row = activeSession.value
  if (!row?.id) {
    messages.value = []
    return
  }
  const token = ++historyToken
  loadingHistory.value = true
  try {
    const history = await getSessionMessages(row.id)
    if (token !== historyToken) return
    messages.value = mapHistoryMessages(history.items)
    await nextTick()
    scrollToBottom(true)
  } catch (error) {
    if (token === historyToken) ElMessage.error(error.message || '历史消息加载失败')
  } finally {
    if (token === historyToken) loadingHistory.value = false
  }
}

/**
 * 发送前确保会话已建立
 *
 * 选了项目时创建会话记录（cwd 由后端按智能体工作空间确定）；
 * 未选项目时退回本地随机会话标识，保持原有纯对话行为。
 * isCancelled 用于识别请求期间用户已停止或切换会话，避免新建结果覆盖恢复的会话。
 */
async function ensureSession(isCancelled) {
  if (activeSession.value?.acpSessionId) return activeSession.value
  if (!projectId.value) {
    if (!sessionId.value) sessionId.value = createSessionId()
    return null
  }
  const created = await createSession({
    projectId: projectId.value,
    agentId: agentId.value
  })
  if (isCancelled?.()) return null
  applySession(created)
  return created
}

/** 新建会话：创建会话记录并清空界面消息 */
async function newSession() {
  if (sending.value) return
  historyToken += 1
  loadingHistory.value = false
  if (!projectId.value) {
    resetSessionContext()
    sessionId.value = createSessionId()
    messages.value = []
    return
  }
  try {
    const created = await createSession({
      projectId: projectId.value,
      agentId: agentId.value
    })
    applySession(created)
    messages.value = []
    pending.value = []
  } catch (error) {
    ElMessage.error(error.message || '新建会话失败')
  }
}

/** 打开历史记录抽屉并刷新列表 */
async function openHistory() {
  historyVisible.value = true
  await loadSessions()
}

/** 关闭历史记录抽屉：使用自带按钮显式收敛状态，避免依赖组件头部关闭逻辑 */
function closeHistory() {
  historyVisible.value = false
}

async function loadSessions() {
  if (!projectId.value) {
    sessions.value = []
    return
  }
  historyLoading.value = true
  try {
    sessions.value = (await listSessions({ projectId: projectId.value })).items
  } catch (error) {
    ElMessage.error(error.message || '历史记录加载失败')
  } finally {
    historyLoading.value = false
  }
}

/** 恢复历史会话：换回其 acp_session_id 与 cwd，并回显历史消息 */
async function restoreSession(row) {
  // 回复期间恢复会话：先中断当前回复并丢弃排队消息，避免恢复动作被静默忽略
  if (sending.value) {
    stopReply()
    pending.value = []
  }
  pending.value = []
  applySession(row)
  messages.value = []
  historyVisible.value = false
  if (row.status === 'stopped') {
    ElMessage.warning('该会话已停止，重新发送前请先新建会话')
  } else {
    ElMessage.success(`已恢复会话「${row.title}」`)
  }
  await loadHistory()
}

/** 停止会话：状态置 stopped，后续对话后端返回 409 */
async function handleStopSession(row) {
  try {
    const stopped = await stopSession(row.id, '用户手动停止')
    sessions.value = sessions.value.map((item) => (item.id === stopped.id ? stopped : item))
    if (activeSession.value?.id === stopped.id) activeSession.value = stopped
    ElMessage.success('会话已停止')
  } catch (error) {
    ElMessage.error(error.message || '停止会话失败')
  }
}

// 切换项目时换用该项目自己的智能体列表与会话记录
watch(projectId, async () => {
  messages.value = []
  agentId.value = null
  agentDetail.value = null
  knowledgeTree.value = []
  selectedKnowledge.value = []
  resetSessionContext()
  await loadAgents()
  await restoreActiveSession()
})

/** 当前时间，精确到秒 */
function nowText() {
  return new Date().toLocaleTimeString('zh-CN', { hour12: false })
}

/**
 * 滚动到底部
 *
 * 用户主动向上翻阅历史时不打断，只有贴近底部（80px 内）才跟随新内容。
 */
function scrollToBottom(force = false) {
  nextTick(() => {
    const el = listRef.value
    if (!el) return
    const nearBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 80
    if (force || nearBottom) el.scrollTop = el.scrollHeight
  })
}

/* ---------- 发送 / 追加 / 停止 ---------- */

let abortController = null

// 流式期间每秒刷新一次，用于在气泡上展示已等待时长
const elapsedTick = ref(Date.now())
let elapsedTimer = null

watch(sending, (active) => {
  clearInterval(elapsedTimer)
  elapsedTimer = null
  if (!active) return
  elapsedTick.value = Date.now()
  elapsedTimer = setInterval(() => {
    elapsedTick.value = Date.now()
  }, 1000)
})

onBeforeUnmount(() => clearInterval(elapsedTimer))

/** 已等待时长提示：超过 3 秒才展示，避免正常回复时一闪而过 */
function waitedText(msg) {
  if (!msg.startedAt) return ''
  const seconds = Math.floor((elapsedTick.value - msg.startedAt) / 1000)
  return seconds >= 3 ? `已等待 ${seconds} 秒` : ''
}

/**
 * 提交输入框内容
 *
 * 空闲时立即发送；AI 回复期间提交则进入队列，气泡标记「排队中」，
 * 待当前回复结束后自动按顺序发送，会话上下文保持不变。
 */
async function send() {
  const text = input.value.trim()
  if (!text) return

  // 用户已开始新一轮对话，此前未完成的历史加载结果不再回填
  historyToken += 1
  loadingHistory.value = false

  const outgoing = buildOutgoingMessage(text)
  const entry = {
    id: ++seq,
    role: 'user',
    content: outgoing,
    time: nowText(),
    queued: sending.value
  }
  messages.value.push(entry)
  input.value = ''
  pending.value.push({ message: outgoing, entry })
  scrollToBottom(true)

  if (!sending.value) await drainQueue()
}

/** 依次消费待发送队列，每轮回复结束后再发下一条 */
async function drainQueue() {
  while (pending.value.length) {
    const next = pending.value.shift()
    await runTurn(next.message, next.entry)
  }
}

/** 执行一轮对话：按 SSE 增量渲染回复，支持中途停止 */
async function runTurn(message, entry) {
  entry.queued = false
  entry.time = nowText()

  const reply = {
    id: ++seq,
    role: 'agent',
    content: '',
    time: nowText(),
    streaming: true,
    stopped: false,
    error: '',
    // 当前阶段提示（思考 / 工具调用）与开始时间，用于展示进度与已等待时长
    status: '',
    startedAt: Date.now()
  }
  messages.value.push(reply)

  const controller = new AbortController()
  abortController = controller
  sending.value = true
  scrollToBottom(true)

  try {
    await ensureSession(() => controller.signal.aborted)
    // 建会话期间已被停止或恢复其它会话：本轮不再发起请求
    if (controller.signal.aborted) {
      reply.stopped = true
      return
    }
    await streamChat(
      {
        message,
        sessionId: sessionId.value,
        projectId: projectId.value,
        workspace: workspacePath.value,
        modelId: modelId.value,
        agentId: agentId.value
      },
      (delta) => {
        reply.content += delta
        reply.status = ''
        scrollToBottom()
      },
      {
        signal: controller.signal,
        // 阶段提示：正在思考 / 准备调用工具 / 正在执行工具，用于展示实时进度
        onStatus: (status) => {
          reply.status = status.text || ''
        }
      }
    )
    if (!reply.content) reply.error = '模型未返回文本内容，请重试或更换模型。'
  } catch (error) {
    // 用户主动停止：保留已生成内容，会话仍可继续追加消息
    if (controller.signal.aborted) reply.stopped = true
    else reply.error = error.message || '对话失败，请稍后重试。'
  } finally {
    reply.streaming = false
    reply.status = ''
    sending.value = false
    abortController = null
    scrollToBottom()
  }
}

/** 停止本轮回复：中断 SSE 流，会话状态保持不变 */
function stopReply() {
  if (!abortController || !sending.value) return
  abortController.abort()
}

defineExpose({ newSession, openHistory, sending })
</script>

<style scoped>
.chat-panel {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-height: 0;
  container-type: inline-size;
}

/* ---------- 头部：智能体 / 模型概要 ---------- */
.chat-head {
  flex: none;
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 10px;
}

.chat-head__agent {
  width: 100%;
}

.chat-head__agent :deep(.el-select__wrapper) {
  min-height: 36px;
}

.chat-head__meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 12.5px;
  color: var(--text-2);
}

.chat-head__model {
  color: var(--text-2);
}

.chat-head__badge {
  padding: 1px 8px;
  border: 1px solid var(--accent-line);
  border-radius: var(--radius-sm);
  background: var(--accent-soft);
  color: var(--accent);
  font-size: 11.5px;
  letter-spacing: 0.04em;
}

/* ---------- 路径信息 ---------- */
.chat-path {
  flex: none;
  margin-bottom: 10px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface-2);
}

.chat-path__toggle {
  display: flex;
  align-items: center;
  gap: 6px;
  width: 100%;
  padding: 8px 10px;
  border: none;
  background: transparent;
  color: var(--text-2);
  font-size: 12.5px;
  text-align: left;
  cursor: pointer;
}

.chat-path__toggle:hover {
  color: var(--accent);
}

.chat-path__arrow {
  margin-left: auto;
  font-size: 12px;
  transition: transform 0.18s var(--ease);
}

.chat-path__arrow.is-open {
  transform: rotate(180deg);
}

.chat-path__body {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 0 10px 9px;
  font-size: 12px;
  color: var(--text-3);
}

.chat-path__body p {
  display: flex;
  min-width: 0;
}

.chat-path__label {
  flex: none;
  color: var(--text-3);
}

.chat-path__value {
  min-width: 0;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
  color: var(--text-2);
}

/* ---------- 知识库选择 ---------- */

.chat-kb-selected {
  flex: none;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 10px;
  padding: 6px 10px;
  border: 1px dashed var(--line);
  border-radius: var(--radius-sm);
  background: var(--surface-2);
}

.chat-kb-selected__label {
  font-size: 12px;
  color: var(--text-3);
}

.chat-kb-selected__tag {
  max-width: 100%;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
  padding: 1px 8px;
  border: 1px solid var(--accent-line);
  border-radius: 999px;
  background: var(--accent-soft);
  color: var(--accent);
  font-size: 11.5px;
}

.chat-kb-panel__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-bottom: 8px;
  margin-bottom: 6px;
  border-bottom: 1px solid var(--line);
  font-size: 13px;
  font-weight: 600;
  color: var(--text);
}

.chat-kb-panel__clear {
  padding: 0;
  border: none;
  background: transparent;
  color: var(--accent);
  font-size: 12px;
  cursor: pointer;
}

.chat-kb-panel__state {
  padding: 16px 0;
  text-align: center;
  font-size: 12.5px;
  color: var(--text-3);
}

.chat-kb-panel :deep(.el-tree) {
  max-height: 280px;
  overflow: auto;
  overscroll-behavior: contain;
  background: transparent;
  color: var(--text-2);
}

.chat-kb-panel :deep(.el-tree-node__content) {
  height: 30px;
  border-radius: var(--radius-sm);
}

.chat-kb-panel :deep(.el-tree-node__content:hover) {
  background: var(--surface-2);
}

:global(.chat-kb-popper) {
  max-width: calc(100vw - 24px);
}

.chat-history {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

/* 抽屉会被 teleport 到 body，拿不到 scoped 标记，这里用全局选择器 */
:global(.chat-history-drawer) {
  /* 窄窗口下不超出视口，避免右侧按钮被裁掉 */
  max-width: 100vw;
}

/* 头部固定在滚动区外，右侧留出滚动条宽度，防止滚动条盖住按钮 */
:global(.chat-history-drawer .el-drawer__header) {
  padding: 16px 28px 10px 20px;
  margin-bottom: 0;
}

:global(.chat-history-drawer .el-drawer__body) {
  padding: 0 28px 20px 20px;
}

.chat-history__titlebar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
}

.chat-history__titlebar h3 {
  font-size: 16px;
  font-weight: 600;
  color: var(--text);
}

.chat-history__close {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  border-radius: var(--radius-sm);
  color: var(--text-2);
  font-size: 20px;
  line-height: 1;
  transition: color 0.2s var(--ease), background 0.2s var(--ease);
}

.chat-history__close:hover {
  color: var(--accent);
  background: var(--surface-2);
}

.chat-history__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 13px;
  color: var(--text-2);
}

.chat-history__item {
  padding: 10px 12px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface-2);
  transition: border-color 0.2s var(--ease);
}

.chat-history__item.is-active {
  border-color: var(--accent-line);
  background: var(--accent-soft);
}

.chat-history__item-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.chat-history__item-head strong {
  font-size: 13.5px;
  color: var(--text);
}

/* 首条提问预览：两行截断，便于识别每个会话聊了什么 */
.chat-history__preview {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
  margin-top: 6px;
  font-size: 12.5px;
  line-height: 1.5;
  color: var(--text-2);
  word-break: break-word;
}

.chat-history__preview.is-empty {
  color: var(--text-3);
}

.chat-history__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 6px;
  font-size: 12px;
  color: var(--text-3);
}

.chat-history__cwd {
  margin-top: 4px;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
  font-size: 11.5px;
  color: var(--text-3);
}

.chat-history__actions {
  display: flex;
  gap: 8px;
  margin-top: 8px;
}

/* ---------- 消息区 ---------- */
.chat-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 16px;
  border: 1px solid var(--line);
  border-radius: var(--radius-lg);
  background:
    linear-gradient(rgba(122, 196, 255, 0.035) 1px, transparent 1px) 0 0 / 100% 36px,
    var(--surface);
}

.chat-empty {
  margin: auto;
  max-width: 340px;
  padding: 10px 0;
  text-align: center;
  color: var(--text-3);
}

.chat-empty__art {
  width: 78px;
  height: 78px;
  margin-bottom: 8px;
  color: var(--text-3);
}

.chat-empty__title {
  font-size: 15px;
  color: var(--text-2);
  letter-spacing: 0.03em;
}

.chat-empty__tip {
  margin-top: 5px;
  font-size: 12.5px;
  line-height: 1.7;
}

.chat-empty__bound {
  margin-top: 10px;
  font-size: 12.5px;
  color: var(--text-3);
}

.chat-row {
  display: flex;
}

.chat-row--user {
  justify-content: flex-end;
}

.chat-msg {
  max-width: 88%;
  padding: 10px 14px 12px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface-2);
}

.chat-row--user .chat-msg {
  background: var(--accent-soft);
  border-color: var(--accent-line);
}

.chat-msg__meta {
  display: flex;
  align-items: baseline;
  gap: 10px;
  margin-bottom: 6px;
}

.chat-row--user .chat-msg__meta {
  justify-content: flex-end;
}

.chat-msg__name {
  font-family: var(--mono);
  font-size: 12px;
  letter-spacing: 0.08em;
  color: var(--accent);
}

.chat-msg__time {
  font-family: var(--mono);
  font-size: 11.5px;
  color: var(--text-3);
}

.chat-msg__queued {
  padding: 1px 7px;
  border: 1px solid var(--accent-line);
  border-radius: var(--radius-sm);
  background: var(--accent-soft);
  font-size: 11px;
  color: var(--accent);
}

.chat-msg__content {
  font-size: 14px;
  line-height: 1.75;
  color: var(--text);
  word-break: break-word;
}

.chat-msg__thinking {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 13px;
  color: var(--text-3);
}

/* 阶段提示可能带工具名，长名称需要换行而不是撑破气泡 */
.chat-msg__thinking-text {
  min-width: 0;
  word-break: break-word;
}

.chat-msg__waited {
  font-size: 11.5px;
  color: var(--text-3);
}

.chat-msg__status {
  margin-top: 8px;
  font-size: 12px;
  color: var(--accent);
}

.chat-msg__dots {
  display: inline-flex;
  gap: 4px;
}

.chat-msg__dots i {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--accent);
  animation: chatBlink 1s infinite ease-in-out;
}

.chat-msg__dots i:nth-child(2) {
  animation-delay: 0.18s;
}

.chat-msg__dots i:nth-child(3) {
  animation-delay: 0.36s;
}

@keyframes chatBlink {
  0%,
  80%,
  100% {
    opacity: 0.2;
    transform: translateY(0);
  }
  40% {
    opacity: 1;
    transform: translateY(-2px);
  }
}

.chat-msg__error {
  margin-top: 8px;
  font-size: 13px;
  color: var(--danger);
}

.chat-msg__stopped {
  margin-top: 8px;
  font-size: 12.5px;
  color: var(--text-3);
}

/* Markdown 渲染结果（v-html 内容，需用 :deep 穿透 scoped） */
.chat-msg__content :deep(.chat-md__inline) {
  padding: 1px 5px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  background: var(--surface-3);
  font-family: var(--mono);
  font-size: 12.5px;
  color: var(--accent-2);
}

.chat-msg__content :deep(.chat-md__code) {
  margin: 8px 0;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  overflow: hidden;
  background: var(--bg-deep);
}

.chat-msg__content :deep(.chat-md__code-bar) {
  padding: 4px 10px;
  border-bottom: 1px solid var(--line);
  background: var(--surface-3);
  font-family: var(--mono);
  font-size: 11.5px;
  letter-spacing: 0.08em;
  color: var(--text-3);
}

.chat-msg__content :deep(.chat-md__code pre) {
  margin: 0;
  padding: 10px 12px;
  overflow-x: auto;
}

.chat-msg__content :deep(.chat-md__code code) {
  font-family: var(--mono);
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--text-2);
  background: transparent;
}

/* ---------- 输入区 ---------- */
.chat-compose {
  position: relative;
  flex: none;
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 12px;
}

.chat-compose .chat-kb-selected {
  margin-bottom: 0;
}

.chat-compose__input {
  width: 100%;
  min-height: 76px;
  max-height: 150px;
  padding: 10px 12px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-lg);
  background: var(--bg-deep);
  color: var(--text);
  font-family: var(--font);
  font-size: 13.5px;
  line-height: 1.65;
  resize: none;
  overflow-y: auto;
  outline: none;
  transition: border-color 0.2s var(--ease), box-shadow 0.2s var(--ease);
}

.chat-compose__input:focus {
  border-color: var(--accent-line);
  box-shadow: 0 0 0 2px var(--accent-soft);
}

.chat-compose__input:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.chat-compose__input::placeholder {
  color: var(--text-3);
}

/* ---------- 「/」技能选择 ---------- */
.chat-skill-picker {
  position: absolute;
  left: 0;
  right: 0;
  bottom: calc(100% + 6px);
  z-index: 30;
  max-height: 240px;
  overflow: auto;
  overscroll-behavior: contain;
  padding: 6px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius);
  background: var(--surface-3);
  box-shadow: 0 14px 32px rgba(0, 0, 0, 0.45);
}

.chat-skill-picker__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 2px 6px 6px;
  border-bottom: 1px solid var(--line);
  font-size: 12px;
  color: var(--text-3);
}

.chat-skill-picker__count {
  font-size: 11px;
}

.chat-skill-picker__empty {
  padding: 12px 6px;
  text-align: center;
  font-size: 12.5px;
  color: var(--text-3);
}

.chat-skill-list {
  list-style: none;
  margin: 4px 0 0;
  padding: 0;
}

.chat-skill-item {
  display: flex;
  align-items: center;
  gap: 7px;
  width: 100%;
  padding: 6px 8px;
  border: none;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--text-2);
  font-size: 12.5px;
  text-align: left;
  cursor: pointer;
}

.chat-skill-item:hover,
.chat-skill-item.is-active {
  background: var(--accent-soft);
  color: var(--accent);
}

.chat-skill-item__name {
  font-family: var(--mono);
  letter-spacing: 0.02em;
}

.chat-skill-picker__tip {
  padding: 6px 6px 2px;
  font-size: 11px;
  color: var(--text-3);
}

.chat-compose__bar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 8px;
}

.chat-compose__tools {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  flex: 1 1 auto;
  gap: 6px;
  min-width: 0;
}

.chat-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 14px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-lg);
  background: var(--surface-3);
  color: var(--text-2);
  font-size: 13px;
  cursor: pointer;
  transition: border-color 0.2s var(--ease), color 0.2s var(--ease), background 0.2s var(--ease);
}

.chat-chip:hover:not(:disabled) {
  border-color: var(--accent-line);
  background: var(--accent-soft);
  color: var(--accent);
}

.chat-chip:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.chat-compose__model {
  flex: 1 1 140px;
  width: auto;
  min-width: 0;
  max-width: 210px;
}

.chat-compose__model :deep(.el-select__wrapper) {
  min-height: 32px;
  padding: 0 10px;
  border-radius: var(--radius-lg);
  background: var(--surface-3);
  box-shadow: 0 0 0 1px var(--line-strong) inset;
}

.chat-compose__model :deep(.el-select__placeholder) {
  font-size: 12.5px;
  color: var(--text-3);
}

.chat-prompt-panel__head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  padding-bottom: 8px;
  margin-bottom: 8px;
  border-bottom: 1px solid var(--line);
  font-size: 13px;
  font-weight: 600;
  color: var(--text);
}

.chat-prompt-panel__count {
  font-family: var(--mono);
  font-size: 11.5px;
  font-weight: 400;
  color: var(--text-3);
}

.chat-prompt-panel__state {
  padding: 16px 0;
  text-align: center;
  font-size: 12.5px;
  color: var(--text-3);
}

.chat-prompt-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  max-height: 320px;
  overflow-y: auto;
  overscroll-behavior: contain;
}

.chat-prompt-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
  width: 100%;
  padding: 8px 10px;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--surface-2);
  text-align: left;
  cursor: pointer;
  transition: border-color 0.2s var(--ease), background 0.2s var(--ease);
}

.chat-prompt-item:hover {
  border-color: var(--accent-line);
  background: var(--accent-soft);
}

.chat-prompt-item__name {
  font-size: 13px;
  font-weight: 600;
  color: var(--text);
}

.chat-prompt-item__summary {
  display: -webkit-box;
  overflow: hidden;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  font-size: 12px;
  line-height: 1.5;
  color: var(--text-3);
  word-break: break-word;
}

/* 弹层 teleport 到 body，宽度不超过视口 */
:global(.chat-prompt-popper) {
  max-width: calc(100vw - 24px);
  padding: 10px 12px;
}

.chat-compose__send {
  flex: none;
  display: flex;
  align-items: center;
  gap: 8px;
  margin-left: auto;
}

.chat-stop {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  height: 32px;
  padding: 0 14px;
  border: 1px solid var(--danger);
  border-radius: var(--radius-lg);
  background: var(--danger-soft);
  color: var(--danger);
  font-size: 13px;
  cursor: pointer;
  transition: background 0.2s var(--ease), color 0.2s var(--ease);
}

.chat-stop:hover {
  background: var(--danger);
  color: var(--bg-deep);
}

.chat-send {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  height: 32px;
  padding: 0 18px;
  border: 1px solid var(--accent-line);
  border-radius: var(--radius-lg);
  background: var(--accent-soft);
  color: var(--accent);
  font-size: 13px;
  cursor: pointer;
  transition: background 0.2s var(--ease), color 0.2s var(--ease), opacity 0.2s var(--ease);
}

.chat-send:hover:not(:disabled) {
  background: var(--accent);
  color: var(--bg-deep);
}

.chat-send:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

/* 窄容器（右侧对话坞）：工具行分两行，发送按钮整行展示 */
@container (max-width: 420px) {
  .chat-compose__tools {
    flex: 1 1 100%;
  }

  .chat-chip {
    flex: 1 1 0;
    justify-content: center;
  }

  .chat-compose__model {
    flex: 1 1 100%;
    max-width: none;
  }

  .chat-compose__send {
    width: 100%;
  }

  .chat-stop,
  .chat-send {
    flex: 1 1 0;
    width: auto;
    height: 34px;
    justify-content: center;
  }
}
</style>
