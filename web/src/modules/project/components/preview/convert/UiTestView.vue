<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Search } from '@element-plus/icons-vue'
import SectionEditor from './SectionEditor.vue'
import { groupCases } from './parser'

/** UI 用例视图：左侧用例列表（支持搜索），右侧用例信息 / 测试步骤 / 预期结果 */
const props = defineProps({
  doc: { type: Object, required: true }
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
</script>

<template>
  <div class="fm-convert">
    <header class="fm-convert__head">
      <h3>{{ doc.title || 'UI 测试用例' }}</h3>
      <span class="badge">UITEST</span>
    </header>

    <div class="fm-case-layout">
      <aside class="fm-case-panel">
        <div class="fm-case-panel__head">
          <span class="fm-case-panel__name">UI 用例</span>
          <span class="fm-case-panel__dot">·</span>
          <span class="fm-case-panel__count">共 {{ cases.length }} 个用例</span>
          <span class="badge">convert: uitest</span>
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
            <span class="fm-case-list__title">{{ entry.item.title }}</span>
          </button>
          <p v-if="!cases.length" class="fm-hint">未识别到用例（需使用 ## 作为用例标题）</p>
          <p v-else-if="!filtered.length" class="fm-hint">未找到匹配的用例</p>
        </div>
      </aside>

      <div v-if="current" class="fm-case-detail">
        <h4 class="fm-case-detail__title">{{ current.title }}</h4>
        <section v-for="(section, index) in current.sections" :key="index" class="fm-form-block">
          <h5>{{ section.heading }}</h5>
          <SectionEditor :section="section" />
        </section>
      </div>
    </div>
  </div>
</template>
