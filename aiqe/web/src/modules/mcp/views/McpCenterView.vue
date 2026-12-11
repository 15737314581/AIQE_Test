<template>
  <div class="page">
    <PageHeader
      title="MCP 中心"
      subtitle="管理当前项目工作空间 .aiqe/mcp 下的 MCP 配置，每个 MCP 对应一个 JSON 配置文件。"
      inline-subtitle
    >
      <span class="badge badge--ok">
        <i class="badge__dot"></i>
        当前项目：{{ projectName }}
      </span>
    </PageHeader>

    <div class="mcp-stat">
      <div class="mcp-stat__icon">
        <el-icon :size="22"><Connection /></el-icon>
      </div>
      <div>
        <div class="mcp-stat__label">MCP 总数</div>
        <div class="mcp-stat__value">{{ total }}</div>
      </div>
      <div class="mcp-stat__hint">
        存放位置
        <code>.aiqe/mcp/</code>
      </div>
    </div>

    <div class="panel mcp-panel">
      <div class="toolbar">
        <span class="toolbar__title">MCP 列表</span>
        <span class="toolbar__spacer"></span>
        <el-button :loading="loading" :disabled="!projectId" @click="load">
          <el-icon><Refresh /></el-icon>
          刷新
        </el-button>
        <el-button type="primary" :disabled="!projectId" @click="openCreate">
          <el-icon><Plus /></el-icon>
          新增 MCP
        </el-button>
      </div>

      <div v-if="!projectId" class="mcp-empty">
        <el-empty description="请先在顶栏选择项目，再管理该项目的 MCP" />
      </div>
      <div v-else v-loading="loading" class="mcp-body">
        <el-empty
          v-if="!items.length && !loading"
          description="当前项目还没有 MCP，点击「新增 MCP」创建"
        />
        <el-table v-else :data="items" class="data-table" row-key="name">
          <el-table-column prop="name" label="MCP 名称" min-width="180" show-overflow-tooltip>
            <template #default="{ row }">
              <span class="mcp-name">
                <el-icon :size="14"><Connection /></el-icon>
                {{ row.name }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="类型" width="110">
            <template #default="{ row }">
              <el-tag size="small" :type="typeTag(row.type)" effect="plain">
                {{ typeLabel(row.type) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="description" label="说明" min-width="220" show-overflow-tooltip>
            <template #default="{ row }">
              <span :class="{ muted: !row.description }">{{ row.description || '—' }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="updatedAt" label="更新时间" width="170">
            <template #default="{ row }">
              <span class="mono muted">{{ row.updatedAt || '—' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="220" fixed="right">
            <template #default="{ row }">
              <el-button size="small" plain @click="goDetail(row, false)">查看</el-button>
              <el-button size="small" plain type="primary" @click="goDetail(row, true)">
                编辑
              </el-button>
              <el-button size="small" plain type="danger" @click="handleDelete(row)">
                删除
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </div>

    <el-dialog v-model="createVisible" width="720px" append-to-body>
      <template #header>
        <div class="create-head">
          <div class="create-head__title">新增 MCP</div>
          <div class="create-head__sub">在 .aiqe/mcp 下新建一个 MCP 配置文件</div>
        </div>
      </template>

      <div class="entry-mode">
        <span class="entry-mode__label">录入方式</span>
        <div class="mode-switch">
          <button
            type="button"
            :class="{ 'is-active': createMode === 'form' }"
            @click="createMode = 'form'"
          >
            表单
          </button>
          <button
            type="button"
            :class="{ 'is-active': createMode === 'json' }"
            @click="createMode = 'json'"
          >
            JSON
          </button>
        </div>
        <span class="entry-mode__desc">
          {{
            createMode === 'form'
              ? '按字段填写，后端自动组装成标准 mcp.json 格式'
              : '直接填写完整 JSON（mcpServers 结构），保存时按「名称」重新规范服务名'
          }}
        </span>
      </div>

      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-position="top"
        class="mcp-form"
      >
        <el-form-item label="MCP 名称" prop="name">
          <el-input
            v-model="form.name"
            maxlength="100"
            show-word-limit
            placeholder="例如：example-server"
          />
          <div class="field-tip">作为配置文件名创建于 .aiqe/mcp/ 下（自动补 .json）</div>
        </el-form-item>

        <template v-if="createMode === 'form'">
          <el-form-item label="类型" prop="type" :required="false">
            <el-select v-model="form.type" class="mcp-form__select">
              <el-option label="命令（command）" value="command" />
              <el-option label="HTTP（http）" value="http" />
            </el-select>
          </el-form-item>
          <el-form-item
            :label="form.type === 'http' ? '服务地址' : '启动命令'"
            prop="target"
            :required="false"
          >
            <el-input
              v-model="form.target"
              :placeholder="
                form.type === 'http'
                  ? '例如：https://example.com/mcp'
                  : '例如：npx -y mcp-server-example'
              "
            />
            <div class="field-tip">
              {{
                form.type === 'http'
                  ? '写入配置的 url 字段（例：https://example.com/mcp）'
                  : '按空白拆分：第一个是 command，其余作为 args（例：npx -y mcp-server-example）'
              }}
            </div>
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
        </template>

        <template v-else>
          <el-form-item label="配置 JSON">
            <el-input
              v-model="jsonText"
              type="textarea"
              :rows="16"
              resize="vertical"
              class="json-editor__input"
            />
            <div class="field-tip">必须是合法 JSON，且包含 mcpServers（只允许一个服务）</div>
          </el-form-item>
        </template>
      </el-form>

      <template #footer>
        <el-button @click="createVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitCreate">创建</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onActivated, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import PageHeader from '@/components/PageHeader.vue'
import { useProjectStore } from '@/modules/project/store'
import {
  createMcp,
  createMcpFromJson,
  deleteMcp,
  listMcps
} from '../services/mcpService'

const JSON_EXAMPLE = `{
  "mcpServers": {
    "example-server": {
      "command": "npx",
      "args": [
        "-y",
        "mcp-server-example"
      ]
    }
  }
}`

const router = useRouter()
const projectStore = useProjectStore()
const projectId = computed(() => projectStore.state.current?.id ?? null)
const projectName = computed(() => projectStore.state.current?.name || '未选择项目')

const loading = ref(false)
const saving = ref(false)
const items = ref([])
const total = ref(0)

const createVisible = ref(false)
const createMode = ref('form')
const formRef = ref(null)
const form = reactive({
  name: '',
  type: 'command',
  target: '',
  description: '',
  envPairs: []
})
const jsonText = ref(JSON_EXAMPLE)

const rules = {
  name: [
    { required: true, message: '请输入 MCP 名称', trigger: 'blur' },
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
  ],
  type: [{ required: true, message: '请选择类型', trigger: 'change' }],
  target: [{ required: true, message: '请填写启动命令或地址', trigger: 'blur' }]
}

function typeLabel(type) {
  return { command: '命令', http: 'HTTP' }[type] || '未知'
}

function typeTag(type) {
  return { command: 'primary', http: 'success' }[type] || 'info'
}

async function load() {
  if (!projectId.value) {
    items.value = []
    total.value = 0
    return
  }
  loading.value = true
  try {
    const data = await listMcps(projectId.value)
    items.value = data.items
    total.value = data.total
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    loading.value = false
  }
}

function addPair() {
  form.envPairs.push({ key: '', value: '' })
}

function removePair(index) {
  form.envPairs.splice(index, 1)
}

function openCreate() {
  createMode.value = 'form'
  form.name = ''
  form.type = 'command'
  form.target = ''
  form.description = ''
  form.envPairs = []
  jsonText.value = JSON_EXAMPLE
  createVisible.value = true
  formRef.value?.clearValidate()
}

function collectEnv() {
  const env = {}
  for (const pair of form.envPairs) {
    const key = (pair.key || '').trim()
    if (key) env[key] = pair.value || ''
  }
  return env
}

async function submitCreate() {
  if (createMode.value === 'json') {
    try {
      await formRef.value.validate()
    } catch {
      return
    }
    let entry
    const name = form.name.trim()
    try {
      const data = JSON.parse(jsonText.value)
      const servers = data?.mcpServers
      if (!servers || typeof servers !== 'object' || !Object.keys(servers).length) {
        throw new Error('需包含非空的 mcpServers 对象')
      }
      if (Object.keys(servers).length > 1) {
        throw new Error('一个配置文件请只包含一个 MCP')
      }
      entry = Object.values(servers)[0]
      if (!entry || typeof entry !== 'object') {
        throw new Error('mcpServers 下的配置必须是对象')
      }
    } catch (error) {
      ElMessage.error(error instanceof SyntaxError ? `JSON 格式错误：${error.message}` : error.message)
      return
    }
    // 按「名称」重新规范服务名后提交
    const content = JSON.stringify({ mcpServers: { [name]: entry } }, null, 2)
    saving.value = true
    try {
      await createMcpFromJson(projectId.value, content)
      ElMessage.success('MCP 已创建')
      createVisible.value = false
      await load()
    } catch (error) {
      ElMessage.error(error.message)
    } finally {
      saving.value = false
    }
    return
  }

  try {
    await formRef.value.validate()
  } catch {
    return
  }
  saving.value = true
  try {
    await createMcp({
      projectId: projectId.value,
      name: form.name.trim(),
      type: form.type,
      target: form.target.trim(),
      env: collectEnv(),
      description: form.description
    })
    ElMessage.success('MCP 已创建')
    createVisible.value = false
    await load()
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    saving.value = false
  }
}

/** 查看/编辑统一进入详情页，编辑时带上 edit=1 聚焦名称输入框 */
function goDetail(row, edit) {
  router.push({
    name: 'McpDetail',
    params: { name: row.name },
    query: edit ? { edit: '1' } : {}
  })
}

async function handleDelete(row) {
  try {
    await ElMessageBox.confirm(
      `删除后将移除配置文件 .aiqe/mcp/${row.name}.json，且无法恢复，是否继续？`,
      '删除 MCP',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' }
    )
  } catch {
    return
  }
  try {
    await deleteMcp(projectId.value, row.name)
    ElMessage.success('MCP 已删除')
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
.mcp-stat {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 18px 22px;
  margin-bottom: 16px;
  border: 1px solid var(--line);
  border-radius: var(--radius-lg);
  background: var(--surface);
}

.mcp-stat__icon {
  display: grid;
  place-items: center;
  width: 44px;
  height: 44px;
  border-radius: 12px;
  color: var(--accent);
  background: var(--accent-soft, rgba(0, 200, 255, 0.12));
}

.mcp-stat__label {
  font-size: 12.5px;
  color: var(--text-3);
}

.mcp-stat__value {
  font-family: var(--font-mono);
  font-size: 28px;
  font-weight: 700;
  line-height: 1.2;
  color: var(--text);
}

.mcp-stat__hint {
  margin-left: auto;
  font-size: 12.5px;
  color: var(--text-3);
}

.mcp-stat__hint code {
  margin-left: 4px;
  font-family: var(--font-mono);
  color: var(--text-2);
}

.mcp-panel {
  padding: 18px 20px 22px;
}

.mcp-body {
  min-height: 160px;
}

.mcp-name {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-family: var(--font-mono);
  font-size: 13px;
  color: var(--text);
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

.entry-mode {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 18px;
}

.entry-mode__label {
  font-size: 13px;
  color: var(--text-2);
}

.entry-mode__desc {
  font-size: 12px;
  line-height: 1.5;
  color: var(--text-3);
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
  padding: 5px 18px;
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

.json-editor__input :deep(textarea) {
  font-family: var(--font-mono);
  font-size: 12.5px;
  line-height: 1.7;
}

.mcp-empty {
  padding: 12px 0;
}
</style>
