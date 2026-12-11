<script setup>
import { computed, nextTick, ref } from 'vue'
import { ElMessage } from 'element-plus'
import SectionEditor from './SectionEditor.vue'
import HttpTestDialog from './HttpTestDialog.vue'

/**
 * 接口文档视图
 * - 预览模式：基本信息以两列字段卡展示，参数 / 响应按表格、代码块渲染
 * - 编辑模式：章节逐张卡片编辑，改动通过 v-model 链路写回文件
 * - 在线测试：Postman 风格双栏弹窗，由后端代发请求，规避浏览器跨域限制
 */
const props = defineProps({
  doc: { type: Object, required: true },
  projectId: { type: [Number, String], required: true },
  dirty: { type: Boolean, default: false }
})

const emit = defineEmits(['save'])

const editing = ref(false)
const sections = computed(() => props.doc.sections || [])

/** 取某个文本型子章节的内容，用于拼接口标题与测试默认值 */
function fieldValue(keyword) {
  const hit = sections.value.find((item) => item.heading?.includes(keyword) && item.kind === 'text')
  return hit ? String(hit.raw || '').trim() : ''
}

const method = computed(() => (fieldValue('请求方法') || 'GET').toUpperCase())
const methodClass = computed(() => `is-${method.value.toLowerCase()}`)
const apiPath = computed(() => fieldValue('请求路径') || props.doc.title || '接口路径待补充')

/** 按 ## 归组，组内 ###/#### 作为子章节，保证「五、响应」等层级仍可嵌套展示 */
const groups = computed(() => {
  const list = []
  sections.value.forEach((section) => {
    if ((section.level || 2) <= 2) {
      list.push({
        heading: section.heading,
        self: section.kind === 'none' ? null : section,
        children: []
      })
    } else if (list.length) {
      list[list.length - 1].children.push(section)
    } else {
      list.push({ heading: '', self: null, children: [section] })
    }
  })
  return list
})

/** 连续文本子章节合并为一组字段卡，空章节作小标题，其余章节单独成块 */
function childRuns(group) {
  const runs = []
  group.children.forEach((section) => {
    if (section.kind === 'none') {
      runs.push({ type: 'subheading', section })
    } else if (section.kind === 'text') {
      const last = runs[runs.length - 1]
      if (last?.type === 'fields') last.items.push(section)
      else runs.push({ type: 'fields', items: [section] })
    } else {
      runs.push({ type: 'block', section })
    }
  })
  return runs
}

function findTable(keyword) {
  return sections.value.find((item) => item.heading?.includes(keyword) && item.kind === 'table')
}

function findCode(keyword) {
  const group = groups.value.find((item) => item.heading?.includes(keyword))
  if (!group) return null
  return [group.self, ...group.children].filter(Boolean).find((item) => item.kind === 'code') || null
}

/* ---------------- 在线测试 ---------------- */

const testVisible = ref(false)
const testDefaults = ref({})

function emptyRow() {
  return { key: '', value: '', desc: '' }
}

/** 表格章节 → 可编辑行，跳过「无」这类占位行 */
function toRows(section) {
  const rows = (section?.rows || [])
    .map((row) => ({
      key: String(row[0] ?? '').trim(),
      value: String(row[1] ?? '').trim(),
      desc: String(row[2] ?? '').trim()
    }))
    .filter((row) => row.key && row.key !== '无')
  return rows.length ? rows : [emptyRow()]
}

/** 从完整 URL 取站点根，作为 Base URL 默认值 */
function originOf(url) {
  try {
    return new URL(url).origin
  } catch {
    return ''
  }
}

/** 根据请求体内容推断类型：JSON / 表单 / 原始文本 */
function detectBodyType(body) {
  const value = (body || '').trim()
  if (/^[{[]/.test(value)) return 'json'
  if (value.includes('=') && !value.includes('<')) return 'form'
  return 'raw'
}

function openTest() {
  const fullUrl = fieldValue('完整URL示例')
  const body = findCode('请求体')?.code || ''
  testDefaults.value = {
    method: method.value,
    url: fullUrl,
    baseUrl: originOf(fullUrl),
    headers: toRows(findTable('请求头')),
    params: toRows(findTable('URL参数')),
    body,
    bodyType: detectBodyType(body),
    authType: 'none',
    token: ''
  }
  testVisible.value = true
}

/* ---------------- 同步到文档 ---------------- */

/** 标题匹配：忽略空格与大小写，兼容「完整URL示例」与「完整 URL 示例」两种写法 */
function headingMatch(section, keyword) {
  const target = String(section?.heading || '').replace(/\s+/g, '').toLowerCase()
  return target.includes(keyword.replace(/\s+/g, '').toLowerCase())
}

function normKey(value) {
  return String(value || '').replace(/\s+/g, '').toLowerCase()
}

/** 基本信息字段：兼容「字段表」与「### 字段」两种文档写法 */
function setBasicField(keyword, value) {
  const text = String(value ?? '').trim()
  if (!text) return false
  let updated = false
  const table = sections.value.find((item) => headingMatch(item, '基本信息') && item.kind === 'table')
  const row = (table?.rows || []).find((item) => normKey(item[0]).includes(normKey(keyword)))
  if (row) {
    row[1] = text
    updated = true
  }
  const field = sections.value.find((item) => headingMatch(item, keyword) && item.kind === 'text')
  if (field) {
    field.raw = text
    updated = true
  }
  return updated
}

/** 从完整 URL 取出接口路径；无域名时按原样保留 */
function pathOf(url) {
  const cleaned = String(url || '').trim().split(/[?#]/)[0]
  const match = /^https?:\/\/[^/]+(\/.*)?$/i.exec(cleaned)
  const path = match ? match[1] || '/' : cleaned
  if (!path) return ''
  return path.startsWith('/') ? path : `/${path}`
}

/** 取 URL 中的查询参数 */
function queryRows(url) {
  const text = String(url || '').split('#')[0]
  const index = text.indexOf('?')
  if (index === -1) return []
  const rows = []
  new URLSearchParams(text.slice(index + 1)).forEach((value, key) => {
    if (key.trim()) rows.push({ key: key.trim(), value, desc: '' })
  })
  return rows
}

/** 合并 URL 查询参数与面板 Params，同名以面板值为准 */
function collectUrlParams(payload) {
  const rows = queryRows(payload.url)
  const index = new Map(rows.map((row) => [normKey(row.key), row]))
  ;(payload.params || []).forEach((row) => {
    const existing = index.get(normKey(row.key))
    if (existing) {
      existing.value = row.value
    } else {
      const item = { key: row.key, value: row.value, desc: row.desc || '' }
      index.set(normKey(row.key), item)
      rows.push(item)
    }
  })
  return rows
}

/** 表格同步：整表按当前请求覆盖，同名行沿用文档里的说明 */
function syncTable(keyword, rows) {
  const table = sections.value.find((item) => headingMatch(item, keyword) && item.kind === 'table')
  if (!table || !rows.length) return false
  const descriptions = new Map()
  ;(table.rows || []).forEach((row) => {
    const name = normKey(row[0])
    const desc = String(row[2] ?? '').trim()
    if (name && desc) descriptions.set(name, desc)
  })
  table.rows = rows.map((row) => [
    row.key,
    row.value,
    String(row.desc || '').trim() || descriptions.get(normKey(row.key)) || ''
  ])
  return true
}

/** 请求示例代码块同步 */
function syncRequestExample(payload) {
  const body = String(payload.body || '').trim()
  if (!body) return false
  const target =
    findCode('请求体') ||
    sections.value.find((item) => headingMatch(item, '请求示例') && item.kind === 'code')
  if (!target) return false
  target.code = body
  target.language = payload.bodyType === 'json' ? 'json' : ''
  return true
}

/** 调试面板回写：覆盖文档对应章节并自动保存到磁盘 */
async function applySync(payload) {
  const synced = []
  const missing = []
  if (setBasicField('请求方法', payload.method)) synced.push('请求方法')
  const path = pathOf(payload.url)
  if (setBasicField('请求路径', path)) synced.push('请求路径')
  // 仅绝对地址才更新「完整URL示例」，避免相对路径把文档里的示例地址覆盖成半截
  if (/^https?:\/\//i.test(payload.url) && setBasicField('完整URL', payload.url)) {
    synced.push('完整URL示例')
  }
  const params = collectUrlParams(payload)
  if (params.length) {
    if (syncTable('URL参数', params)) synced.push(`URL参数 ${params.length} 行`)
    else missing.push('URL参数')
  }
  if (payload.headers.length) {
    if (syncTable('请求头', payload.headers)) synced.push(`请求头 ${payload.headers.length} 行`)
    else missing.push('请求头参数')
  }
  if (String(payload.body || '').trim()) {
    if (syncRequestExample(payload)) synced.push('请求示例')
    else missing.push('请求示例')
  }

  if (!synced.length) {
    ElMessage.warning('接口文档缺少可同步的章节，请先确认文档包含基本信息 / URL参数 / 请求头 / 请求示例')
    return
  }
  await nextTick()
  emit('save')
  ElMessage.success(`已同步到接口文档：${synced.join('、')}`)
  if (missing.length) {
    ElMessage.warning(`未找到章节：${missing.join('、')}，已跳过对应内容`)
  }
}
</script>

<template>
  <div class="fm-convert fm-api">
    <header class="fm-api__head">
      <span class="fm-api__method" :class="methodClass">{{ method }}</span>
      <h3 class="fm-api__path" :title="apiPath">{{ apiPath }}</h3>
      <span class="badge">APIDOC</span>

      <div class="fm-api__tools">
        <el-button
          size="small"
          class="fm-api__toggle"
          :class="{ 'is-active': editing }"
          @click="editing = !editing"
        >
          {{ editing ? '预览模式' : '编辑模式' }}
        </el-button>
        <el-button size="small" type="primary" @click="openTest">在线测试</el-button>
        <el-button size="small" :disabled="!dirty" @click="emit('save')">保存到磁盘</el-button>
      </div>
    </header>

    <div class="fm-api__body">
      <template v-if="editing">
        <div class="fm-api-edit-grid">
          <section
            v-for="(section, index) in sections"
            :key="index"
            class="fm-api-edit-card"
            :class="{ 'is-wide': section.kind === 'table' || section.kind === 'code' }"
          >
            <h4 class="fm-api-edit-card__title">{{ section.heading }}</h4>
            <SectionEditor :section="section" />
          </section>
        </div>
      </template>

      <template v-else>
        <section v-for="(group, groupIndex) in groups" :key="groupIndex" class="fm-api-group">
          <h4 v-if="group.heading" class="fm-api-group__title">{{ group.heading }}</h4>

          <template v-if="group.self">
            <div class="fm-api-block">
              <div v-if="group.self.kind === 'table'" class="fm-api-table-wrap">
                <table class="fm-table">
                  <thead>
                    <tr>
                      <th v-for="(header, index) in group.self.headers" :key="index">{{ header }}</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="(row, rowIndex) in group.self.rows" :key="rowIndex">
                      <td v-for="(_, cellIndex) in group.self.headers" :key="cellIndex">
                        {{ row[cellIndex] ?? '' }}
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <pre v-else-if="group.self.kind === 'code'" class="fm-api-code"><code>{{ group.self.code }}</code></pre>
              <ul v-else-if="group.self.kind === 'list'" class="fm-api-list">
                <li v-for="(item, index) in group.self.items" :key="index">{{ item }}</li>
              </ul>
              <p v-else-if="group.self.kind === 'text'" class="fm-api-text">{{ group.self.raw }}</p>
            </div>
          </template>

          <template v-for="(run, runIndex) in childRuns(group)" :key="runIndex">
            <h5 v-if="run.type === 'subheading'" class="fm-api-subtitle">{{ run.section.heading }}</h5>

            <div v-else-if="run.type === 'fields'" class="fm-api-fields">
              <div v-for="(field, index) in run.items" :key="index" class="fm-api-field">
                <span class="fm-api-field__label">{{ field.heading }}</span>
                <div class="fm-api-field__value">{{ field.raw || '—' }}</div>
              </div>
            </div>

            <div v-else class="fm-api-block">
              <h5 class="fm-api-block__title">{{ run.section.heading }}</h5>
              <div v-if="run.section.kind === 'table'" class="fm-api-table-wrap">
                <table class="fm-table">
                  <thead>
                    <tr>
                      <th v-for="(header, index) in run.section.headers" :key="index">{{ header }}</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="(row, rowIndex) in run.section.rows" :key="rowIndex">
                      <td v-for="(_, cellIndex) in run.section.headers" :key="cellIndex">
                        {{ row[cellIndex] ?? '' }}
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <pre v-else-if="run.section.kind === 'code'" class="fm-api-code"><code>{{ run.section.code }}</code></pre>
              <ul v-else-if="run.section.kind === 'list'" class="fm-api-list">
                <li v-for="(item, index) in run.section.items" :key="index">{{ item }}</li>
              </ul>
              <p v-else-if="run.section.kind === 'text'" class="fm-api-text">{{ run.section.raw }}</p>
              <p v-else class="fm-hint">该章节暂无内容</p>
            </div>
          </template>
        </section>

        <p v-if="!groups.length" class="fm-hint">暂无可展示的接口内容，切换到编辑模式补充章节。</p>
      </template>
    </div>

    <HttpTestDialog
      v-model:visible="testVisible"
      :project-id="projectId"
      :defaults="testDefaults"
      syncable
      @sync="applySync"
    />
  </div>
</template>
