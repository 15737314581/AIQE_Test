<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAppStore } from '@/stores/app'

const props = defineProps({
  item: { type: Object, required: true },
  level: { type: Number, default: 1 }
})

const route = useRoute()
const router = useRouter()
const app = useAppStore()

const isGroup = computed(() => Array.isArray(props.item.children) && props.item.children.length > 0)
const active = computed(() => props.item.route === route.path)

/** 判断子树里是否有当前路由 */
function hasActive(node) {
  if (node.route === route.path) return true
  return (node.children ?? []).some(hasActive)
}

const hasActiveChild = computed(() => (props.item.children ?? []).some(hasActive))
const expanded = ref(hasActiveChild.value || props.level === 1)

watch(hasActiveChild, (hit) => {
  if (hit) expanded.value = true
})

/** 收起态下点击分组：直接跳到第一个可访问页面 */
function firstLeaf(node) {
  if (node.route) return node.route
  for (const child of node.children ?? []) {
    const path = firstLeaf(child)
    if (path) return path
  }
  return null
}

function onGroupClick() {
  if (app.state.collapsed) {
    const path = firstLeaf(props.item)
    if (path) router.push(path)
    return
  }
  expanded.value = !expanded.value
}

function goLeaf() {
  router.push(props.item.route)
  app.closeMobile()
}
</script>

<template>
  <template v-if="isGroup">
    <button
      class="nav-item"
      :class="{ 'is-open': expanded || hasActiveChild }"
      :style="{ '--lvl': level }"
      type="button"
      @click="onGroupClick"
    >
      <span class="nav-item__icon">
        <el-icon :size="17"><component :is="item.icon || 'Menu'" /></el-icon>
      </span>
      <span class="nav-label">{{ item.title }}</span>
      <span class="nav-item__chev">
        <el-icon :size="13"><ArrowRight /></el-icon>
      </span>
    </button>

    <div class="nav-sub" :class="{ 'is-open': expanded }">
      <div>
        <NavNode
          v-for="child in item.children"
          :key="child.key"
          :item="child"
          :level="level + 1"
        />
      </div>
    </div>
  </template>

  <button
    v-else
    class="nav-item"
    :class="{ 'is-active': active }"
    :style="{ '--lvl': level }"
    type="button"
    @click="goLeaf"
  >
    <span class="nav-item__icon">
      <el-icon :size="17"><component :is="item.icon || 'Document'" /></el-icon>
    </span>
    <span class="nav-label">{{ item.title }}</span>
  </button>
</template>
