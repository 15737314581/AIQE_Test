<script setup>
import TopBar from './components/TopBar.vue'
import SideNav from './components/SideNav.vue'
import TabsBar from './components/TabsBar.vue'
import { useAppStore } from '@/stores/app'
import { useTabsStore } from '@/stores/tabs'

const app = useAppStore()
const { cachedNames } = useTabsStore()
</script>

<template>
  <div
    class="shell"
    :class="{
      'is-collapsed': app.state.collapsed,
      'is-mobile-open': app.state.mobileOpen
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

    <div class="scrim" @click="app.closeMobile()"></div>
  </div>
</template>
