<template>
  <div class="page chat-page">
    <PageHeader
      title="AI 对话"
      subtitle="与右侧对话坞共用同一套会话；回复逐字输出，同一会话内保留上下文，并可读取当前项目工作区文件。"
      inline-subtitle
    >
      <el-button size="small" data-testid="chat-new-session" :disabled="panel?.sending" @click="panel?.newSession()">
        新会话
      </el-button>
      <el-button size="small" data-testid="chat-history" @click="panel?.openHistory()">
        历史记录
      </el-button>
      <span class="badge badge--ok">
        <i class="badge__dot"></i>
        Agent 在线
      </span>
    </PageHeader>

    <ChatPanel ref="panel" />
  </div>
</template>

<script setup>
import { ref } from 'vue'
import PageHeader from '@/components/PageHeader.vue'
import ChatPanel from '../components/ChatPanel.vue'

const panel = ref(null)
</script>

<style scoped>
.chat-page {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 420px;
}
</style>
