<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useTabsStore } from '@/stores/tabs'

const router = useRouter()
const { state, setActive, closeTab } = useTabsStore()

const menuOpen = ref(false)

function onTab(tab) {
  setActive(tab.path)
  router.push(tab.path)
}

function onClose(tab, event) {
  event.stopPropagation()
  const target = closeTab(tab.path)
  if (target) router.push(target)
}

function refresh() {
  window.location.reload()
}

/** 关闭除常驻页签与当前页之外的所有页签 */
function closeOthers() {
  state.tabs = state.tabs.filter((tab) => tab.affix || tab.path === state.active)
  menuOpen.value = false
}

/** 关闭全部可关闭页签 */
function closeAll() {
  state.tabs = state.tabs.filter((tab) => tab.affix)
  const target = state.tabs[0]?.path ?? '/workspace/dashboard'
  state.active = target
  router.push(target)
  menuOpen.value = false
}
</script>

<template>
  <div class="tabsbar">
    <div class="tabs">
      <div
        v-for="tab in state.tabs"
        :key="tab.path"
        class="tab"
        :class="{ 'is-active': state.active === tab.path }"
        @click="onTab(tab)"
      >
        <span class="tab__icon">
          <el-icon :size="14"><component :is="tab.icon || 'Document'" /></el-icon>
        </span>
        <span>{{ tab.title }}</span>
        <span v-if="!tab.affix" class="tab__close" @click="onClose(tab, $event)">
          <el-icon :size="11"><Close /></el-icon>
        </span>
      </div>
    </div>

    <div class="tabsbar__tools">
      <el-tooltip content="刷新当前页" placement="bottom">
        <button class="tool-btn" type="button" @click="refresh">
          <el-icon :size="15"><Refresh /></el-icon>
        </button>
      </el-tooltip>

      <div class="tabsbar__more">
        <el-tooltip content="更多" placement="bottom">
          <button class="tool-btn" type="button" @click.stop="menuOpen = !menuOpen">
            <el-icon :size="15"><MoreFilled /></el-icon>
          </button>
        </el-tooltip>

        <div v-if="menuOpen" class="dropdown tabs-dropdown">
          <button class="dropdown__item" type="button" @click="closeOthers">
            <el-icon><Close /></el-icon>关闭其他页签
          </button>
          <button class="dropdown__item" type="button" @click="closeAll">
            <el-icon><CircleClose /></el-icon>关闭全部页签
          </button>
        </div>
      </div>
    </div>
  </div>
</template>
