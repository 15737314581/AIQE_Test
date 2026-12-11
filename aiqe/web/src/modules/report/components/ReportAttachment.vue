<script setup>
/** 报告附件：Markdown 按可读格式渲染，JSON 用代码块，图片内联显示。 */
defineProps({
  attachment: { type: Object, required: true }
})
</script>

<template>
  <details class="attach">
    <summary>
      {{ attachment.name }}
      <i>{{ attachment.type || 'file' }}</i>
    </summary>
    <div v-if="attachment.kind === 'markdown'" class="md" v-html="attachment.html"></div>
    <pre v-else-if="attachment.kind === 'code'" class="attach__code mono">{{ attachment.code }}</pre>
    <img
      v-else-if="attachment.kind === 'image'"
      class="attach__image"
      :src="attachment.dataUri"
      :alt="attachment.name"
    />
    <p v-else class="attach__empty">附件文件缺失或无法读取</p>
  </details>
</template>

<style scoped>
.attach {
  margin: 6px 0 0 26px;
}

.attach summary {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 2px 0;
  color: var(--accent);
  font-size: 11.5px;
  cursor: pointer;
  user-select: none;
}

.attach summary i {
  color: var(--text-3);
  font-family: var(--mono);
  font-size: 10px;
  font-style: normal;
}

.attach__code {
  margin: 6px 0 0;
  padding: 10px 12px;
  max-height: 300px;
  overflow: auto;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: rgba(0, 0, 0, 0.25);
  color: var(--text-2);
  font-size: 11.5px;
  line-height: 1.55;
  white-space: pre-wrap;
  word-break: break-word;
}

.attach__image {
  display: block;
  margin-top: 6px;
  max-width: 100%;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
}

.attach__empty {
  margin: 6px 0 0;
  color: var(--text-3);
  font-size: 11.5px;
}

.md {
  margin-top: 6px;
  padding: 10px 14px;
  max-height: 320px;
  overflow: auto;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: rgba(0, 0, 0, 0.18);
  color: var(--text-2);
  font-size: 12px;
  line-height: 1.7;
}

.md :deep(h3),
.md :deep(h4),
.md :deep(h5),
.md :deep(h6) {
  margin: 10px 0 6px;
  color: var(--text);
  font-size: 12.5px;
  font-weight: 600;
}

.md :deep(h3:first-child),
.md :deep(h4:first-child) {
  margin-top: 0;
}

.md :deep(p) {
  margin: 0 0 6px;
}

.md :deep(ul),
.md :deep(ol) {
  margin: 0 0 8px;
  padding-left: 18px;
}

.md :deep(li) {
  margin: 2px 0;
}

.md :deep(code) {
  padding: 1px 5px;
  border-radius: 3px;
  background: rgba(122, 196, 255, 0.1);
  color: var(--accent);
  font-family: var(--mono);
  font-size: 11px;
}

.md :deep(.md-code) {
  margin: 6px 0 8px;
  padding: 8px 10px;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: rgba(0, 0, 0, 0.28);
  overflow: auto;
}

.md :deep(.md-code__lang) {
  display: block;
  margin-bottom: 4px;
  color: var(--text-3);
  font-size: 10px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.md :deep(.md-code pre) {
  margin: 0;
  color: var(--text-2);
  font-size: 11.5px;
  white-space: pre-wrap;
  word-break: break-word;
}

.md :deep(a) {
  color: var(--accent);
}
</style>
