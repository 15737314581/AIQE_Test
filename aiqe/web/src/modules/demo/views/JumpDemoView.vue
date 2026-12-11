<script setup>
import { useRouter } from 'vue-router'
import PageHeader from '@/components/PageHeader.vue'

defineOptions({ name: 'DemoJump' })

const router = useRouter()

const pages = [
  {
    title: '跳转页面 A',
    route: '/demo/jump/alpha',
    icon: 'Document',
    desc: '独立路由页面，打开后会在顶部新增一个页签，可与其他页面并行保留。'
  },
  {
    title: '跳转页面 B',
    route: '/demo/jump/beta',
    icon: 'DocumentCopy',
    desc: '与页面 A 结构一致但内容独立，用于验证多页面、多页签之间的切换体验。'
  }
]
</script>

<template>
  <div class="page">
    <PageHeader
      eyebrow="ROUTER DEMO"
      title="多页面跳转示例"
      subtitle="点击卡片进入独立页面，顶部页签会自动增加并保留"
    >
      <el-button @click="router.push('/demo/tabs')">查看页签缓存</el-button>
    </PageHeader>

    <div class="demo-grid">
      <article v-for="page in pages" :key="page.route" class="panel">
        <div class="panel__head">
          <h3>{{ page.title }}</h3>
          <span class="badge">{{ page.route }}</span>
        </div>
        <div class="panel__body stack">
          <p class="muted">{{ page.desc }}</p>
          <div class="demo-actions">
            <el-button type="primary" @click="router.push(page.route)">
              <el-icon><component :is="page.icon" /></el-icon>
              打开页面
            </el-button>
          </div>
        </div>
      </article>
    </div>

    <div class="note" style="margin-top: 22px">
      <el-icon><InfoFilled /></el-icon>
      <span>
        每次跳转会同步到顶部页签栏；不同路由对应不同页签，同一路由不会重复打开。
        关闭当前页签后会自动切换到相邻页签。
      </span>
    </div>
  </div>
</template>
