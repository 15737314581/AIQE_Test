<script setup>
import { useRoute, useRouter } from 'vue-router'
import PageHeader from '@/components/PageHeader.vue'
import { useTabsStore } from '@/stores/tabs'

defineOptions({ name: 'DemoJumpBeta' })

const route = useRoute()
const router = useRouter()
const { closeTab } = useTabsStore()

function closeCurrent() {
  const target = closeTab(route.fullPath)
  if (target) router.push(target)
}
</script>

<template>
  <div class="page">
    <PageHeader eyebrow="PAGE B" title="跳转页面 B" subtitle="页面 A 通过 query 传参跳转至此，参数会随页签保留">
      <el-button @click="router.push('/demo/jump')">返回示例入口</el-button>
      <el-button type="primary" @click="router.push('/demo/jump/alpha')">打开页面 A</el-button>
    </PageHeader>

    <div class="split">
      <section class="block">
        <div class="block__head">
          <h2>参数信息</h2>
        </div>
        <ul class="kv-list">
          <li><span>完整路径</span><b>{{ route.fullPath }}</b></li>
          <li><span>来源参数 from</span><b>{{ route.query.from || '未携带' }}</b></li>
          <li><span>路由名称</span><b>{{ route.name }}</b></li>
        </ul>
      </section>

      <section class="block">
        <div class="block__head">
          <h2>说明</h2>
        </div>
        <div class="note">
          <el-icon><InfoFilled /></el-icon>
          <span>
            带不同 query 的同一路由会按 <b>fullPath</b> 生成独立页签，
            适合详情页、对比页等需要并行查看的场景。
          </span>
        </div>
        <div class="demo-actions" style="margin-top: 14px">
          <el-button @click="closeCurrent">关闭当前页签</el-button>
        </div>
      </section>
    </div>
  </div>
</template>
