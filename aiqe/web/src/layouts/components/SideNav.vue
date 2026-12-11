<script setup>
import { menuTree } from '@/core/modules'
import { useAppStore } from '@/stores/app'
import NavNode from './NavNode.vue'

const app = useAppStore()
</script>

<template>
  <aside class="sidebar">
    <nav class="nav">
      <NavNode v-for="item in menuTree" :key="item.key" :item="item" :level="1" />
    </nav>

    <div class="sidebar__foot">
      <span class="sidebar__dot"></span>
      <span>v1.0.0 · 2026·10</span>
    </div>
  </aside>
</template>
