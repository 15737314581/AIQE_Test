<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import PageHeader from '@/components/PageHeader.vue'
import { useTabsStore } from '@/stores/tabs'

defineOptions({ name: 'DemoJumpAlpha' })

const route = useRoute()
const router = useRouter()
const { state: tabsState, closeTab } = useTabsStore()

const openTabs = computed(() => tabsState.tabs.map((tab) => tab.title).join(' / '))

function closeCurrent() {
  const target = closeTab(route.fullPath)
  if (target) router.push(target)
}
</script>

<template>
  <div class="page">
    <PageHeader eyebrow="PAGE A" title="跳转页面 A" subtitle="这是一个独立路由页面，拥有自己的页签">
      <el-button @click="router.push('/demo/jump')">返回示例入口</el-button>
      <el-button type="primary" @click="router.push({ path: '/demo/jump/beta', query: { from: 'alpha' } })">
        带参数前往页面 B
      </el-button>
    </PageHeader>

    <div class="split">
      <section class="block">
        <div class="block__head">
          <h2>路由信息</h2>
        </div>
        <ul class="kv-list">
          <li><span>当前路径</span><b>{{ route.fullPath }}</b></li>
          <li><span>路由名称</span><b>{{ route.name }}</b></li>
          <li><span>页签数量</span><b>{{ tabsState.tabs.length }}</b></li>
          <li><span>当前页签</span><b>{{ route.meta.title }}</b></li>
        </ul>
      </section>

      <section class="block">
        <div class="block__head">
          <h2>页签快照</h2>
        </div>
        <div class="panel">
          <div class="panel__body stack">
            <p class="muted">当前已打开的页签：</p>
            <p class="mono">{{ openTabs }}</p>
            <div class="demo-actions">
              <el-button @click="closeCurrent">关闭当前页签</el-button>
              <el-button type="primary" @click="router.push('/demo/tabs')">前往页签缓存演示</el-button>
            </div>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>
