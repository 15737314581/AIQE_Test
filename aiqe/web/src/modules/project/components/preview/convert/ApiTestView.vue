<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh, Search } from '@element-plus/icons-vue'
import SectionEditor from './SectionEditor.vue'
import HttpTestDialog from './HttpTestDialog.vue'
import { buildCaseSyncPayload, groupCases } from './parser'
import { syncManualCase } from '../../../services/projectService'

/** 接口用例视图：左侧用例列表（支持搜索），右侧用例详情 */
const props = defineProps({
  doc: { type: Object, required: true },
  projectId: { type: [Number, String], required: true },
  sourcePath: { type: String, default: '' }
})

const cases = computed(() => groupCases(props.doc.sections))
const active = ref(0)
const keyword = ref('')

/**
 * 搜索框原生监听：Element Plus 在输入法组合（isComposing）期间会跳过 v-model 更新，
 * 导致列表仍停留在上一次的搜索结果，这里直接读取原生输入值同步。
 */
const searchRef = ref(null)
let searchInputEl = null

function syncKeyword(event) {
  keyword.value = event.target.value
}

onMounted(() => {
  searchInputEl = searchRef.value?.input ?? null
  searchInputEl?.addEventListener('input', syncKeyword)
})

onBeforeUnmount(() => {
  searchInputEl?.removeEventListener('input', syncKeyword)
  searchInputEl = null
})

watch(
  () => props.doc.title,
  () => {
    active.value = 0
    keyword.value = ''
  }
)

/** 按用例名称模糊匹配（不检索步骤 / 预期等正文内容） */
const filtered = computed(() => {
  const query = keyword.value.trim().toLowerCase()
  const list = cases.value.map((item, index) => ({ item, index }))
  if (!query) return list
  return list.filter(({ item }) => item.title.toLowerCase().includes(query))
})

watch(filtered, (list) => {
  if (list.length && !list.some((entry) => entry.index === active.value)) {
    active.value = list[0].index
  }
})

const current = computed(() => cases.value[active.value] ?? null)

/* ---------------- 同步到自动化用例 ---------------- */

const syncing = ref(false)

async function syncCase(caseItem) {
  if (!caseItem || syncing.value) return
  syncing.value = true
  try {
    const result = await syncManualCase(
      props.projectId,
      buildCaseSyncPayload({
        caseItem,
        type: 'apitest',
        sourcePath: props.sourcePath
      })
    )
    ElMessage.success(
      result.updated
        ? `已更新同步：${result.targetDir}/`
        : `已同步到 ${result.targetDir}/`
    )
  } catch (err) {
    ElMessage.error(err.message || '同步失败')
  } finally {
    syncing.value = false
  }
}

/* ---------------- 执行用例 ---------------- */

const runVisible = ref(false)
const runDefaults = ref({})

function emptyRow() {
  return { key: '', value: '', desc: '' }
}

/** 当前用例下指定名称的表格章节 */
function caseTable(keyword) {
  return (current.value?.sections || []).find(
    (section) => section.heading?.includes(keyword) && section.kind === 'table'
  )
}

/** 「请求信息」等两列表格中取字段值 */
function caseField(tableKeyword, name) {
  const row = (caseTable(tableKeyword)?.rows || []).find(
    (item) => String(item[0] ?? '').trim() === name
  )
  return row ? String(row[1] ?? '').trim() : ''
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

/** 按用例的请求信息 / 请求头 / 参数表拼出执行参数 */
function openRun() {
  if (!current.value) return
  const method = (caseField('请求信息', '请求方法') || 'GET').toUpperCase()
  // 去掉 {{ URL }} 占位符，保留接口路径，由弹窗里的 Base URL 补全
  const url = caseField('请求信息', '请求URL').replace(/\{\{\s*URL\s*\}\}/gi, '').trim() || '/'
  const headers = toRows(caseTable('请求头'))
  const pairs = toRows(caseTable('请求体参数')).filter((row) => row.key && row.key !== '无')

  const contentType = headers.find((row) => row.key.toLowerCase() === 'content-type')?.value || ''
  const bodyType = /json/i.test(contentType)
    ? 'json'
    : /x-www-form-urlencoded/i.test(contentType)
      ? 'form'
      : pairs.length
        ? 'json'
        : 'raw'
  const body = !pairs.length
    ? ''
    : bodyType === 'form'
      ? pairs.map((row) => `${row.key}=${row.value}`).join('&')
      : JSON.stringify(Object.fromEntries(pairs.map((row) => [row.key, row.value])), null, 2)

  runDefaults.value = {
    method,
    url,
    baseUrl: '',
    headers,
    params: toRows(caseTable('URL参数')),
    body,
    bodyType,
    authType: 'none',
    token: ''
  }
  runVisible.value = true
}
</script>

<template>
  <div class="fm-convert">
    <header class="fm-convert__head">
      <h3>{{ doc.title || '接口测试用例' }}</h3>
      <span class="badge">APITEST</span>
    </header>

    <div class="fm-case-layout">
      <aside class="fm-case-panel">
        <div class="fm-case-panel__head">
          <span class="fm-case-panel__name">接口用例</span>
          <span class="fm-case-panel__dot">·</span>
          <span class="fm-case-panel__count">共 {{ cases.length }} 个用例</span>
          <span class="badge">convert: apitest</span>
        </div>
        <el-input
          ref="searchRef"
          v-model="keyword"
          size="small"
          class="fm-case-search"
          placeholder="搜索用例..."
          clearable
          :prefix-icon="Search"
        />

        <div class="fm-case-list">
          <button
            v-for="entry in filtered"
            :key="entry.index"
            type="button"
            class="fm-case-list__item"
            :class="{ 'is-active': entry.index === active }"
            @click="active = entry.index"
          >
            <span class="fm-case-list__no">{{ String(entry.index + 1).padStart(2, '0') }}</span>
            <span class="fm-case-list__title" :title="entry.item.title">{{ entry.item.title }}</span>
            <el-icon
              class="fm-case-list__sync"
              title="同步到自动化用例"
              @click.stop="syncCase(entry.item)"
            >
              <Refresh />
            </el-icon>
          </button>
          <p v-if="!cases.length" class="fm-hint">未识别到用例（需使用 ## 作为用例标题）</p>
          <p v-else-if="!filtered.length" class="fm-hint">未找到匹配的用例</p>
        </div>
      </aside>

      <div v-if="current" class="fm-case-detail">
        <div class="fm-case-detail__bar">
          <h4 class="fm-case-detail__title">{{ current.title }}</h4>
          <div class="fm-case-detail__actions">
            <el-button
              size="small"
              type="primary"
              plain
              :loading="syncing"
              @click="syncCase(current)"
            >
              同步到自动化用例
            </el-button>
            <el-button size="small" type="success" @click="openRun">执行用例</el-button>
          </div>
        </div>
        <section v-for="(section, index) in current.sections" :key="index" class="fm-form-block">
          <h5>{{ section.heading }}</h5>
          <SectionEditor :section="section" />
        </section>
      </div>
    </div>

    <HttpTestDialog v-model:visible="runVisible" :project-id="projectId" :defaults="runDefaults" />
  </div>
</template>
