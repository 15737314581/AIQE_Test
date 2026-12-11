<script setup>
import { computed, ref } from 'vue'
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
    />
  </div>
</template>
