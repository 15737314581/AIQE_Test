<template>
  <div class="page mcp-detail">
    <PageHeader
      title="MCP 详情"
      subtitle="查看并编辑当前项目的 MCP 配置，保存后立即写回工作空间。"
      inline-subtitle
    >
      <el-button @click="goBack">返回列表</el-button>
    </PageHeader>

    <div class="detail-stat">
      <span class="detail-stat__label">当前项目 MCP 总数</span>
      <span class="detail-stat__value">{{ total }}</span>
      <span class="detail-stat__hint">
        存放位置 <code>.aiqe/mcp/{{ form.name || route.params.name }}.json</code>
      </span>
    </div>

    <div v-loading="loading" class="detail-stack">
      <section v-if="notFound" class="detail-section">
        <el-empty description="MCP 不存在或已被删除" />
      </section>

      <template v-else>
        <section class="detail-section">
          <header class="detail-section__head detail-section__head--static">
            <el-icon class="detail-section__icon"><Connection /></el-icon>
            <span class="detail-section__title">配置信息</span>
            <span class="detail-section__chip mono">{{ form.name || route.params.name }}</span>
            <span class="detail-section__spacer"></span>
            <el-button
              type="primary"
              size="small"
              class="detail-save-btn"
              :loading="saving"
              :disabled="!dirty || !projectId"
              @click="save"
            >
              保存
            </el-button>
          </header>

          <div class="detail-section__body">
            <el-form :model="form" label-position="top" class="mcp-form">
              <div class="mcp-grid">
                <el-form-item label="MCP 名称">
                  <el-input
                    ref="nameRef"
                    v-model="form.name"
                    maxlength="100"
                    show-word-limit
                    placeholder="例如：example-server"
                  />
                  <div class="field-tip">
                    修改名称会同步重命名配置文件，已存在同名 MCP 时保存失败
                  </div>
                </el-form-item>
                <el-form-item label="类型">
                  <el-select v-model="form.type" class="mcp-form__select">
                    <el-option label="命令（command）" value="command" />
                    <el-option label="HTTP（http）" value="http" />
                  </el-select>
                </el-form-item>
              </div>

              <template v-if="form.type === 'command'">
                <div class="mcp-grid mcp-grid--command">
                  <el-form-item label="启动命令（command）">
                    <el-input v-model="form.command" placeholder="例如：npx" />
                  </el-form-item>
                  <el-form-item label="参数（args）">
                    <el-input
                      v-model="argsText"
                      type="textarea"
                      :rows="4"
                      resize="vertical"
                      placeholder="每行一个参数，例如：&#10;-y&#10;mcp-server-example"
                    />
                    <div class="field-tip">每行一个参数，按顺序写入配置的 args 数组</div>
                  </el-form-item>
                </div>
              </template>
              <el-form-item v-else label="服务地址（url）">
                <el-input v-model="form.url" placeholder="例如：https://example.com/mcp" />
                <div class="field-tip">写入配置的 url 字段</div>
              </el-form-item>

              <el-form-item label="环境变量">
                <div class="kv-editor">
                  <div v-for="(pair, index) in form.envPairs" :key="index" class="kv-row">
                    <el-input v-model="pair.key" placeholder="键，例如 API_KEY" />
                    <el-input v-model="pair.value" placeholder="值" />
                    <el-button text type="danger" @click="removePair(index)">
                      <el-icon><Delete /></el-icon>
                    </el-button>
                  </div>
                  <button type="button" class="kv-add" @click="addPair">
                    <el-icon><Plus /></el-icon>
                    添加一项
                  </button>
                </div>
                <div class="field-tip">写入配置的 env 字段（键值对）</div>
              </el-form-item>

              <el-form-item label="说明">
                <el-input
                  v-model="form.description"
                  type="textarea"
                  :rows="4"
                  maxlength="500"
                  show-word-limit
                  placeholder="用一句话说明这个 MCP 做什么"
                />
              </el-form-item>
            </el-form>

            <div class="mcp-meta">
              <span>更新时间：<b class="mono">{{ updatedAt || '—' }}</b></span>
              <span v-if="dirty" class="badge badge--warn">有未保存修改</span>
              <span v-else class="badge badge--ok">已保存</span>
            </div>
          </div>
        </section>

        <section class="detail-section">
          <header class="detail-section__head detail-section__head--static">
            <el-icon class="detail-section__icon"><Document /></el-icon>
            <span class="detail-section__title">配置文件 JSON</span>
            <span class="detail-section__spacer"></span>
            <div class="mode-switch">
              <button
                type="button"
                :class="{ 'is-active': jsonMode === 'view' }"
                @click="switchJsonMode('view')"
              >
                查看
              </button>
              <button
                type="button"
                :class="{ 'is-active': jsonMode === 'edit' }"
                @click="switchJsonMode('edit')"
              >
                编辑
              </button>
            </div>
            <template v-if="jsonMode === 'edit'">
              <el-button
                type="primary"
                size="small"
                class="detail-save-btn"
                :loading="jsonSaving"
                :disabled="!jsonDirty"
                @click="saveJson"
              >
                保存 JSON
              </el-button>
              <el-button size="small" @click="switchJsonMode('view')">取消</el-button>
            </template>
          </header>
          <pre v-show="jsonMode === 'view'" class="full-text">{{ content || '（配置为空）' }}</pre>
          <div v-show="jsonMode === 'edit'" class="json-edit">
            <el-input
              v-model="jsonDraft"
              type="textarea"
              :rows="16"
              resize="vertical"
              placeholder="直接编辑配置文件内容"
              class="json-edit__input"
            />
            <div class="json-edit__foot">
              <span class="field-tip">
                必须是合法 JSON，且包含 mcpServers（只允许一个服务）；修改服务名会同步重命名配置文件
              </span>
              <span v-if="jsonError" class="json-edit__err">{{ jsonError }}</span>
            </div>
          </div>
        </section>
      </template>
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import PageHeader from '@/components/PageHeader.vue'
import { useProjectStore } from '@/modules/project/store'
import { getMcp, listMcps, updateMcp, updateMcpJson } from '../services/mcpService'

const route = useRoute()
const router = useRouter()
const projectStore = useProjectStore()
const projectId = computed(() => projectStore.state.current?.id ?? null)

const loading = ref(false)
const saving = ref(false)
const notFound = ref(false)
const total = ref(0)
const content = ref('')
const updatedAt = ref('')
const argsText = ref('')
const nameRef = ref(null)

// 配置文件 JSON 的查看 / 编辑状态
const jsonMode = ref('view')
const jsonDraft = ref('')
const jsonSaving = ref(false)
const jsonError = ref('')

const form = reactive({
  name: '',
  type: 'command',
  command: '',
  url: '',
  description: '',
  envPairs: []
})

let original = ''

/** 收集有效的环境变量键值对 */
function collectEnv() {
  const env = {}
  for (const pair of form.envPairs) {
    const key = (pair.key || '').trim()
    if (key) env[key] = pair.value || ''
  }
  return env
}

/** 参数文本按行拆分为数组 */
function parseArgs() {
  return argsText.value
    .split('\n')
    .map((item) => item.trim())
    .filter(Boolean)
}

/** 当前表单快照，用于判断是否有未保存修改 */
function signature() {
  return JSON.stringify({
    name: form.name.trim(),
    type: form.type,
    command: form.command.trim(),
    args: form.type === 'command' ? parseArgs() : [],
    url: form.url.trim(),
    env: collectEnv(),
    description: form.description
  })
}

const dirty = computed(() => !notFound.value && signature() !== original)
const jsonDirty = computed(
  () => jsonMode.value === 'edit' && jsonDraft.value.trim() !== content.value.trim()
)

/** 把接口数据回填到表单与 JSON 预览 */
function applyDetail(detail) {
  form.name = detail.name
  form.type = detail.type === 'http' ? 'http' : 'command'
  form.command = detail.command || ''
  form.url = detail.url || ''
  argsText.value = (detail.args || []).join('\n')
  form.envPairs = Object.entries(detail.env || {}).map(([key, value]) => ({ key, value }))
  form.description = detail.description || ''
  content.value = detail.content || ''
  updatedAt.value = detail.updatedAt || ''
  original = signature()
  jsonDraft.value = content.value
  jsonMode.value = 'view'
  jsonError.value = ''
}

/** 切换 JSON 查看 / 编辑，进入编辑时以最新落盘内容为草稿 */
function switchJsonMode(mode) {
  if (mode === 'edit') {
    jsonDraft.value = content.value
    jsonError.value = ''
  }
  jsonMode.value = mode
}

/** 校验 JSON 草稿：合法且只包含一个 MCP 服务 */
function validateJsonDraft() {
  let data
  try {
    data = JSON.parse(jsonDraft.value)
  } catch (error) {
    return `JSON 格式错误：${error.message}`
  }
  const servers = data?.mcpServers
  if (!servers || typeof servers !== 'object' || !Object.keys(servers).length) {
    return '需包含非空的 mcpServers 对象'
  }
  if (Object.keys(servers).length > 1) {
    return '一个配置文件请只包含一个 MCP'
  }
  if (typeof Object.values(servers)[0] !== 'object' || !Object.values(servers)[0]) {
    return 'mcpServers 下的配置必须是对象'
  }
  return ''
}

/** 保存配置文件原始 JSON，写盘后重新加载详情 */
async function saveJson() {
  const error = validateJsonDraft()
  jsonError.value = error
  if (error) return
  jsonSaving.value = true
  try {
    const updated = await updateMcpJson(projectId.value, route.params.name, jsonDraft.value)
    applyDetail(updated)
    ElMessage.success('配置文件已保存')
    await refreshTotal()
    if (updated.name !== route.params.name) {
      router.replace({ name: 'McpDetail', params: { name: updated.name } })
    }
  } catch (err) {
    ElMessage.error(err.message)
  } finally {
    jsonSaving.value = false
  }
}

async function load() {
  if (!projectId.value) {
    notFound.value = true
    return
  }
  loading.value = true
  notFound.value = false
  try {
    const [detail, list] = await Promise.all([
      getMcp(projectId.value, route.params.name),
      listMcps(projectId.value)
    ])
    applyDetail(detail)
    total.value = list.total
    if (route.query.edit === '1') {
      await nextTick()
      nameRef.value?.focus()
    }
  } catch (error) {
    notFound.value = true
    ElMessage.error(error.message)
  } finally {
    loading.value = false
  }
}

async function refreshTotal() {
  try {
    total.value = (await listMcps(projectId.value)).total
  } catch {
    // 总数刷新失败不影响保存结果
  }
}

async function save() {
  const name = form.name.trim()
  if (!name) {
    ElMessage.warning('请填写 MCP 名称')
    return
  }
  if (form.type === 'http' ? !form.url.trim() : !form.command.trim()) {
    ElMessage.warning(form.type === 'http' ? '请填写服务地址' : '请填写启动命令')
    return
  }
  saving.value = true
  try {
    const updated = await updateMcp(projectId.value, route.params.name, {
      name,
      type: form.type,
      command: form.command.trim(),
      args: form.type === 'command' ? parseArgs() : [],
      url: form.url.trim(),
      env: collectEnv(),
      description: form.description
    })
    applyDetail(updated)
    ElMessage.success('MCP 已保存')
    await refreshTotal()
    // 名称变更后同步地址栏，避免后续保存仍命中旧文件名
    if (updated.name !== route.params.name) {
      router.replace({ name: 'McpDetail', params: { name: updated.name } })
    }
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    saving.value = false
  }
}

function addPair() {
  form.envPairs.push({ key: '', value: '' })
}

function removePair(index) {
  form.envPairs.splice(index, 1)
}

function goBack() {
  router.push('/mcp')
}

watch(() => [projectId.value, route.params.name], load)
onMounted(load)
</script>

<style scoped>
.mcp-detail {
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.detail-stat {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 16px;
  margin-bottom: 14px;
  border: 1px solid var(--line);
  border-radius: var(--radius-lg);
  background: var(--surface);
  font-size: 13px;
  color: var(--text-2);
}

.detail-stat__label {
  color: var(--text-3);
}

.detail-stat__value {
  font-family: var(--font-mono);
  font-size: 20px;
  font-weight: 700;
  color: var(--text);
}

.detail-stat__hint {
  margin-left: auto;
  color: var(--text-3);
}

.detail-stat__hint code {
  font-family: var(--font-mono);
  color: var(--text-2);
}

.detail-stack {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-height: 0;
}

.detail-section {
  border: 1px solid var(--line);
  border-radius: var(--radius-lg);
  background: var(--surface);
  overflow: hidden;
}

.detail-section__head {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 12px 16px;
  cursor: pointer;
  user-select: none;
  transition: background 0.2s ease;
}

.detail-section__head:hover {
  background: var(--surface-2);
}

.detail-section__head--static {
  cursor: default;
}

.detail-section__head--static:hover {
  background: transparent;
}

.detail-section__icon {
  color: var(--accent);
}

.detail-section__title {
  font-size: 14px;
  font-weight: 600;
  color: var(--text);
}

.detail-section__chip {
  padding: 2px 9px;
  border: 1px solid var(--line);
  border-radius: 999px;
  font-size: 12px;
  color: var(--text-2);
}

.detail-section__spacer {
  flex: 1;
}

.mode-switch {
  display: inline-flex;
  gap: 2px;
  padding: 2px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--bg-deep);
}

.mode-switch button {
  padding: 4px 14px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  font-size: 12.5px;
  color: var(--text-2);
  cursor: pointer;
  transition: all 0.2s ease;
}

.mode-switch button.is-active {
  background: var(--accent);
  color: #04131c;
  font-weight: 600;
}

.detail-section__body {
  padding: 16px;
  border-top: 1px solid var(--line);
}

/* 保存按钮提高对比度：亮色主色底 + 深色文字 */
.detail-save-btn {
  --el-button-bg-color: var(--accent);
  --el-button-border-color: var(--accent);
  --el-button-text-color: #04131c;
  --el-button-hover-bg-color: var(--accent);
  --el-button-hover-border-color: var(--accent);
  --el-button-hover-text-color: #04131c;
  font-weight: 600;
  color: #04131c !important;
}

.detail-save-btn.is-disabled,
.detail-save-btn.is-disabled:hover {
  border-color: var(--line) !important;
  background: var(--surface-2) !important;
  color: var(--text-3) !important;
}

.mcp-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0 18px;
}

.mcp-grid--command {
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.4fr);
}

.mcp-form__select {
  width: 100%;
}

.field-tip {
  margin-top: 5px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--text-3);
}

.kv-editor {
  display: flex;
  flex-direction: column;
  gap: 8px;
  width: 100%;
}

.kv-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) 32px;
  gap: 8px;
  align-items: center;
}

.kv-add {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  width: 100%;
  padding: 8px;
  border: 1px dashed var(--line);
  border-radius: 8px;
  background: transparent;
  font-size: 12.5px;
  color: var(--text-2);
  cursor: pointer;
  transition: all 0.2s ease;
}

.kv-add:hover {
  border-color: var(--accent);
  color: var(--accent);
}

.mcp-meta {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 4px;
  font-size: 13px;
  color: var(--text-2);
}

.full-text {
  max-height: 46vh;
  overflow: auto;
  margin: 0;
  padding: 16px;
  border-top: 1px solid var(--line);
  background: var(--bg-deep);
  font-family: var(--font-mono);
  font-size: 12.5px;
  line-height: 1.75;
  color: var(--text-2);
  white-space: pre-wrap;
  word-break: break-word;
  overscroll-behavior: contain;
}

.json-edit {
  padding: 14px 16px 16px;
  border-top: 1px solid var(--line);
}

.json-edit__input :deep(textarea) {
  font-family: var(--font-mono);
  font-size: 12.5px;
  line-height: 1.7;
}

.json-edit__foot {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
}

.json-edit__err {
  flex-shrink: 0;
  font-size: 12px;
  color: var(--danger, #f56c6c);
}

@media (max-width: 1080px) {
  .mcp-grid,
  .mcp-grid--command {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
