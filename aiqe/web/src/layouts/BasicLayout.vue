<script setup>
import { onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import TopBar from './components/TopBar.vue'
import SideNav from './components/SideNav.vue'
import TabsBar from './components/TabsBar.vue'
import ChatDock from '@/modules/chat/components/ChatDock.vue'
import { useAppStore } from '@/stores/app'
import { useTabsStore } from '@/stores/tabs'
import { useChatDockStore } from '@/stores/chatDock'
import { useProjectStore } from '@/modules/project/store'

const app = useAppStore()
const { cachedNames } = useTabsStore()
const projectStore = useProjectStore()
const chatDock = useChatDockStore()

// 主布局负责初始化全局「当前项目」，业务页面只消费状态
onMounted(() => {
  projectStore.init().catch((err) => {
    ElMessage.error(err.message || '项目列表加载失败')
  })
})
</script>

<template>
  <div
    class="shell"
    :class="{
      'is-collapsed': app.state.collapsed,
      'is-mobile-open': app.state.mobileOpen,
      'is-chat-open': chatDock.state.open
    }"
  >
    <TopBar />
    <SideNav />

    <div class="main">
      <TabsBar />
      <div class="content">
        <router-view v-slot="{ Component, route }">
          <keep-alive :include="cachedNames">
            <component :is="Component" :key="route.fullPath" />
          </keep-alive>
        </router-view>
      </div>
    </div>

    <ChatDock />

    <div class="scrim" @click="app.closeMobile()"></div>
  </div>
</template>
