<script setup>
import { useRouter } from 'vue-router'
import PageHeader from '@/components/PageHeader.vue'

defineOptions({ name: 'NotFound' })

const router = useRouter()
</script>

<template>
  <div class="page">
    <PageHeader
      eyebrow="ERROR 404"
      title="页面不存在"
      subtitle="访问地址可能已失效，或该页面尚未注册到平台"
    />

    <div class="panel">
      <div class="panel__body stack">
        <p class="mono" style="font-size: 46px; color: var(--accent); line-height: 1">404</p>
        <p class="muted">请检查地址是否正确，或从左侧菜单重新选择功能。</p>
        <div class="demo-actions">
          <el-button type="primary" @click="router.push('/workspace/dashboard')">返回仪表盘</el-button>
          <el-button @click="router.back()">返回上一页</el-button>
        </div>
      </div>
    </div>
  </div>
</template>
