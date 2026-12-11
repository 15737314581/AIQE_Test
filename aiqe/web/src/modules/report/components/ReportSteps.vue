<script setup>
/** 报告步骤树：按层级缩进展示编号、名称、耗时与附件。 */
import { computed } from 'vue'
import ReportAttachment from './ReportAttachment.vue'

const props = defineProps({
  steps: { type: Array, default: () => [] }
})

const flatSteps = computed(() => {
  const items = []
  const walk = (list, depth) => {
    ;(list || []).forEach((step) => {
      items.push({ ...step, depth })
      walk(step.steps, depth + 1)
    })
  }
  walk(props.steps, 0)
  return items
})
</script>

<template>
  <div class="steps">
    <div
      v-for="(step, index) in flatSteps"
      :key="index"
      class="step"
      :style="{ marginLeft: `${step.depth * 18}px` }"
    >
      <div class="step__head">
        <span class="step__idx mono">{{ index + 1 }}</span>
        <span class="step__name">{{ step.name }}</span>
        <span v-if="step.statusLabel" class="step__state" :class="`is-${step.statusClass}`">
          <i class="step__dot"></i>
          {{ step.statusLabel }}
        </span>
        <span class="step__dur mono">{{ step.durationText }}</span>
      </div>
      <ReportAttachment
        v-for="(attachment, ai) in step.attachments"
        :key="ai"
        :attachment="attachment"
      />
    </div>
  </div>
</template>

<style scoped>
.steps {
  margin-top: 2px;
}

.step {
  margin: 4px 0;
}

.step__head {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  border-radius: var(--radius-sm);
  background: rgba(122, 196, 255, 0.04);
}

.step__idx {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 18px;
  border-radius: 3px;
  background: rgba(122, 196, 255, 0.12);
  color: var(--text-3);
  font-size: 10.5px;
}

.step__name {
  min-width: 0;
  color: var(--text);
  font-size: 12.5px;
  word-break: break-all;
}

.step__state {
  display: inline-flex;
  flex-shrink: 0;
  align-items: center;
  gap: 4px;
  font-size: 10.5px;
  line-height: 1;
}

.step__dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: currentColor;
}

.step__state.is-pass {
  color: var(--lime);
}

.step__state.is-fail {
  color: var(--danger);
}

.step__state.is-skip {
  color: var(--text-3);
}

.step__dur {
  flex-shrink: 0;
  margin-left: auto;
  color: var(--text-3);
  font-size: 11px;
}
</style>
