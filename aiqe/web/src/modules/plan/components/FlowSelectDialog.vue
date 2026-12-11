<script setup>
/**
 * 选择编排文件弹窗：左侧按编排标签分组，右侧支持搜索、分页与复选。
 * 已选顺序即执行顺序，确认后回传编排 UUID 列表。
 */
import { computed, nextTick, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'

import { queryFlows } from '@/modules/flow/services/flowService'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  projectId: { type: Number, default: null },
  selected: { type: Array, default: () => [] }
})

const emit = defineEmits(['update:modelValue', 'confirm'])

const PAGE_SIZE = 8
const ALL_GROUP = '__all__'
const UNGROUPED = '未分类'

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value)
})

const flows = ref([])
const loading = ref(false)
const keyword = ref('')
const page = ref(1)
const activeGroup = ref(ALL_GROUP)
const treeRef = ref(null)
/** 已选编排 UUID，数组顺序即回显顺序 */
const checkedIds = ref([])

/** 编排按第一个标签分组，无标签归入「未分类」 */
const groups = computed(() => {
  const map = new Map()
  flows.value.forEach((flow) => {
    const group = flow.tags?.[0] || UNGROUPED
    map.set(group, (map.get(group) || 0) + 1)
  })
  return [...map.entries()]
    .map(([label, count]) => ({ label, count }))
    .sort((a, b) => a.label.localeCompare(b.label, 'zh-CN'))
})

const treeData = computed(() => [
  {
    key: ALL_GROUP,
    label: '全部',
    count: flows.value.length,
    children: groups.value.map((group) => ({
      key: group.label,
      label: group.label,
      count: group.count
    }))
  }
])

const filteredFlows = computed(() => {
  const value = keyword.value.trim().toLowerCase()
  return flows.value.filter((flow) => {
    const group = flow.tags?.[0] || UNGROUPED
    if (activeGroup.value !== ALL_GROUP && group !== activeGroup.value) return false
    if (!value) return true
    return [flow.name, flow.id, flow.description, ...(flow.tags || [])].some((field) =>
      String(field || '').toLowerCase().includes(value)
    )
  })
})

const pagedFlows = computed(() => {
  const start = (page.value - 1) * PAGE_SIZE
  return filteredFlows.value.slice(start, start + PAGE_SIZE)
})

const selectedSet = computed(() => new Set(checkedIds.value))

function shortId(id) {
  const value = String(id || '')
  return value.length > 8 ? `${value.slice(0, 8)}...` : value
}

function handleGroupClick(data) {
  const next = data.key === ALL_GROUP ? ALL_GROUP : data.key
  if (next === activeGroup.value) return
  activeGroup.value = next
  page.value = 1
}

function toggle(flowId, checked) {
  if (checked) {
    if (!checkedIds.value.includes(flowId)) checkedIds.value.push(flowId)
  } else {
    checkedIds.value = checkedIds.value.filter((id) => id !== flowId)
  }
}

async function loadFlows() {
  if (!props.projectId) return
  loading.value = true
  try {
    flows.value = await queryFlows(props.projectId)
  } catch (err) {
    flows.value = []
    ElMessage.error(err.message || '编排列表加载失败')
  } finally {
    loading.value = false
  }
}

async function init() {
  keyword.value = ''
  page.value = 1
  activeGroup.value = ALL_GROUP
  checkedIds.value = [...(props.selected || [])]
  await loadFlows()
  await nextTick()
  treeRef.value?.setCurrentKey(ALL_GROUP)
}

function confirm() {
  emit('confirm', [...checkedIds.value])
  visible.value = false
}

watch(keyword, () => {
  page.value = 1
})

watch(
  () => props.modelValue,
  (value) => {
    if (value) init()
  }
)
</script>

<template>
  <el-dialog v-model="visible" title="选择编排文件" width="960px" append-to-body>
    <div class="flow-pick">
      <aside class="flow-pick__aside">
        <div class="flow-pick__aside-title">
          <el-icon><Folder /></el-icon>
          编排分组
        </div>
        <el-tree
          ref="treeRef"
          :data="treeData"
          node-key="key"
          :current-node-key="activeGroup"
          default-expand-all
          highlight-current
          :expand-on-click-node="false"
          @node-click="handleGroupClick"
        >
          <template #default="{ data }">
            <span class="group-node">
              <el-icon class="group-node__icon">
                <Files v-if="data.key === ALL_GROUP" />
                <Folder v-else />
              </el-icon>
              <span class="group-node__name" :title="data.label">{{ data.label }}</span>
              <span class="group-node__count">{{ data.count }}</span>
            </span>
          </template>
        </el-tree>
        <p v-if="!loading && !flows.length" class="flow-pick__aside-empty">
          未找到编排文件，请检查工作空间 AI-自动化测试编排
        </p>
      </aside>

      <section class="flow-pick__main">
        <div class="flow-pick__toolbar">
          <el-input
            v-model="keyword"
            class="flow-pick__search"
            placeholder="搜索编排名称 / ID / 标签"
            clearable
          >
            <template #prefix>
              <el-icon><Search /></el-icon>
            </template>
          </el-input>
          <span class="flow-pick__selected">已选 {{ checkedIds.length }} 个</span>
        </div>

        <el-table v-loading="loading" :data="pagedFlows" row-key="id" height="352">
          <el-table-column width="52" align="center">
            <template #header>
              <span class="flow-pick__check-head">选择</span>
            </template>
            <template #default="{ row }">
              <el-checkbox
                :model-value="selectedSet.has(row.id)"
                @change="(checked) => toggle(row.id, checked)"
              />
            </template>
          </el-table-column>
          <el-table-column prop="name" label="编排名称" min-width="180" show-overflow-tooltip />
          <el-table-column label="节点数" width="86">
            <template #default="{ row }">
              <span class="mono">{{ row.nodeCount }}</span>
            </template>
          </el-table-column>
          <el-table-column label="标签" min-width="140">
            <template #default="{ row }">
              <span v-if="row.tags?.length" class="tag-list">
                <span v-for="tag in row.tags" :key="tag" class="tag-chip">{{ tag }}</span>
              </span>
              <span v-else class="muted">—</span>
            </template>
          </el-table-column>
          <el-table-column label="ID" width="130">
            <template #default="{ row }">
              <span class="mono flow-pick__id" :title="row.id">{{ shortId(row.id) }}</span>
            </template>
          </el-table-column>
        </el-table>

        <div class="flow-pick__pager">
          <el-pagination
            v-model:current-page="page"
            :page-size="PAGE_SIZE"
            :total="filteredFlows.length"
            layout="prev, pager, next, total, jumper"
            size="small"
          />
        </div>
      </section>
    </div>

    <template #footer>
      <el-button @click="visible = false">取消</el-button>
      <el-button type="primary" @click="confirm">确定 ({{ checkedIds.length }})</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.flow-pick {
  display: grid;
  grid-template-columns: 220px minmax(0, 1fr);
  gap: 14px;
  align-items: stretch;
}

.flow-pick__aside {
  overflow: auto;
  min-height: 440px;
  max-height: 440px;
  padding: 10px 8px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface-2);
}

.flow-pick__aside-title {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 2px 8px 10px;
  color: var(--text-3);
  font-size: 12px;
}

.flow-pick__aside-empty {
  margin: 4px 8px 0;
  color: var(--text-3);
  font-size: 12px;
  line-height: 1.6;
}

.group-node {
  display: flex;
  flex: 1;
  align-items: center;
  gap: 7px;
  padding-right: 6px;
  font-size: 13px;
}

.group-node__icon {
  color: var(--text-3);
}

.group-node__name {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.group-node__count {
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

.flow-pick__main {
  min-width: 0;
}

.flow-pick__toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 10px;
}

.flow-pick__search {
  width: 320px;
  max-width: 100%;
}

.flow-pick__selected {
  flex: none;
  color: var(--text-2);
  font-size: 12px;
}

.flow-pick__check-head {
  color: var(--text-3);
  font-size: 12px;
}

.flow-pick__id {
  color: var(--text-3);
  font-size: 11px;
}

.flow-pick__pager {
  display: flex;
  justify-content: flex-end;
  margin-top: 10px;
}

.tag-list {
  display: inline-flex;
  flex-wrap: wrap;
  gap: 4px;
}

.tag-chip {
  padding: 1px 6px;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--surface-3);
  color: var(--text-2);
  font-size: 11px;
  line-height: 1.7;
}
</style>
