<script setup>
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import PageHeader from '@/components/PageHeader.vue'
import { useTabsStore } from '@/stores/tabs'

defineOptions({ name: 'DemoTabs' })

const route = useRoute()
const router = useRouter()
const { state: tabsState, closeTab } = useTabsStore()

// 这两个状态由 keep-alive 负责保留，切换页签后不会丢失
const counter = ref(0)
const remark = ref('')

function closeCurrent() {
  const target = closeTab(route.fullPath)
  if (target) router.push(target)
}
</script>

<template>
  <div class="page">
    <PageHeader
      eyebrow="TABS DEMO"
      title="页签缓存示例"
      subtitle="切换页签后，本页的计数与输入内容会被保留（keep-alive）"
    >
      <el-button @click="router.push('/demo/jump/alpha')">打开页面 A</el-button>
      <el-button type="primary" @click="router.push('/system/user')">打开用户管理</el-button>
    </PageHeader>

    <div class="split">
      <section class="block">
        <div class="block__head">
          <h2>状态保留测试</h2>
          <span class="mono muted">KEEP-ALIVE</span>
        </div>

        <div class="panel">
          <div class="panel__body stack">
            <div class="counter">
              <el-button @click="counter--">-1</el-button>
              <span class="counter__value">{{ counter }}</span>
              <el-button @click="counter++">+1</el-button>
            </div>

            <el-input v-model="remark" placeholder="输入一些内容，然后切到别的页签再回来" />

            <p class="muted">
              先点上方按钮打开其他页签，再切回本页，计数与输入内容仍然存在。
            </p>

            <div class="demo-actions">
              <el-button @click="closeCurrent">关闭当前页签</el-button>
            </div>
          </div>
        </div>
      </section>

      <section class="block">
        <div class="block__head">
          <h2>页签列表</h2>
          <span class="mono muted">{{ tabsState.tabs.length }} OPEN</span>
        </div>

        <ul class="kv-list">
          <li v-for="tab in tabsState.tabs" :key="tab.path">
            <span>{{ tab.title }}</span>
            <b>{{ tab.affix ? '固定' : tab.path }}</b>
          </li>
        </ul>

        <div class="note" style="margin-top: 14px">
          <el-icon><InfoFilled /></el-icon>
          <span>
            缓存名单只包含当前打开的页签；关闭页签后对应缓存会被释放，再次打开即为初始状态。
          </span>
        </div>
      </section>
    </div>
  </div>
</template>
