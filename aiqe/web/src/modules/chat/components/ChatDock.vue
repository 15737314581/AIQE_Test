<template>
  <aside v-if="dock.state.open" class="chat-dock" data-testid="chat-dock">
    <header class="chat-dock__head">
      <div class="chat-dock__title">
        <span class="chat-dock__dot"></span>
        <div class="chat-dock__text">
          <strong>AI 对话</strong>
          <p :title="workspaceLabel">{{ workspaceLabel }}</p>
        </div>
      </div>
      <div class="chat-dock__actions">
        <button
          class="chat-dock__btn chat-dock__btn--icon"
          type="button"
          title="历史记录"
          data-testid="chat-history"
          @click="panel?.openHistory()"
        >
          <el-icon :size="14"><Clock /></el-icon>
        </button>
        <button
          class="chat-dock__btn"
          type="button"
          data-testid="chat-dock-new"
          :disabled="panel?.sending"
          @click="panel?.newSession()"
        >
          新会话
        </button>
        <button
          class="chat-dock__btn chat-dock__btn--icon"
          type="button"
          title="折叠对话坞"
          data-testid="chat-dock-toggle"
          @click="dock.close()"
        >
          »
        </button>
      </div>
    </header>

    <ChatPanel ref="panel" />
  </aside>

  <button
    v-else
    class="chat-dock-fab"
    type="button"
    title="打开 AI 对话"
    data-testid="chat-dock-fab"
    @click="dock.toggle()"
  >
    AI
  </button>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useChatDockStore } from '@/stores/chatDock'
import { useProjectStore } from '@/modules/project/store'
import ChatPanel from './ChatPanel.vue'

const dock = useChatDockStore()
const projectStore = useProjectStore()
const panel = ref(null)

const workspaceLabel = computed(() => {
  const current = projectStore.state.current
  if (!current) return '未选择项目，仅纯对话'
  return `工作区：${current.name}`
})
</script>

<style scoped>
.chat-dock {
  grid-column: 3;
  grid-row: 2;
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-width: 0;
  min-height: 0;
  padding: 12px;
  border-left: 1px solid var(--line);
  background: linear-gradient(180deg, rgba(6, 12, 20, 0.96), rgba(4, 9, 16, 0.92));
  backdrop-filter: blur(16px) saturate(140%);
}

.chat-dock__head {
  flex: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 2px 2px 8px;
  border-bottom: 1px solid var(--line);
}

.chat-dock__title {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.chat-dock__dot {
  flex: none;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--ok, #39d98a);
  box-shadow: 0 0 8px var(--ok, #39d98a);
}

.chat-dock__text {
  min-width: 0;
}

.chat-dock__text strong {
  font-size: 14px;
  letter-spacing: 0.04em;
  color: var(--text);
}

.chat-dock__text p {
  margin-top: 2px;
  font-family: var(--mono);
  font-size: 11.5px;
  color: var(--text-3);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.chat-dock__actions {
  flex: none;
  display: flex;
  align-items: center;
  gap: 6px;
}

.chat-dock__btn {
  height: 28px;
  padding: 0 10px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  background: var(--surface-2);
  color: var(--text-2);
  font-family: var(--mono);
  font-size: 12px;
  cursor: pointer;
  transition: border-color 0.2s var(--ease), color 0.2s var(--ease);
}

.chat-dock__btn:hover:not(:disabled) {
  border-color: var(--accent-line);
  color: var(--accent);
}

.chat-dock__btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.chat-dock__btn--icon {
  width: 28px;
  padding: 0;
  font-size: 14px;
  line-height: 1;
}

.chat-dock-fab {
  position: fixed;
  right: 20px;
  bottom: 26px;
  z-index: 44;
  width: 48px;
  height: 48px;
  border-radius: 50%;
  border: 1px solid var(--accent-line);
  background: radial-gradient(circle at 30% 30%, rgba(122, 196, 255, 0.28), rgba(8, 16, 26, 0.95));
  color: var(--accent);
  font-family: var(--mono);
  font-size: 13px;
  letter-spacing: 0.06em;
  cursor: pointer;
  box-shadow: 0 10px 26px rgba(0, 0, 0, 0.45), 0 0 0 1px rgba(122, 196, 255, 0.12);
  transition: transform 0.2s var(--ease), box-shadow 0.2s var(--ease);
}

.chat-dock-fab:hover {
  transform: translateY(-2px);
  box-shadow: 0 14px 30px rgba(0, 0, 0, 0.5), 0 0 0 1px var(--accent-line);
}
</style>
