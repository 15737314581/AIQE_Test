<script setup>
import { onMounted, reactive, ref, watch } from 'vue'
import ApiDocView from './ApiDocView.vue'
import ApiTestView from './ApiTestView.vue'
import UiTestView from './UiTestView.vue'
import MindMapView from './MindMapView.vue'
import { parseDocument, stringifyDocument } from './parser'

/**
 * convert 专属视图调度器
 * - 解析失败或没有可渲染章节时回退到 Markdown 视图
 * - 编辑后实时把结构还原为 Markdown，通过 update:modelValue 交给 FileViewer 保存
 */
const props = defineProps({
  modelValue: { type: String, default: '' },
  type: { type: String, required: true },
  projectId: { type: [Number, String], required: true },
  sourcePath: { type: String, default: '' },
  dirty: { type: Boolean, default: false }
})

const emit = defineEmits(['update:modelValue', 'fallback', 'save'])

let parsed = null
try {
  parsed = parseDocument(props.modelValue)
} catch {
  parsed = null
}

const doc = reactive(parsed ?? { meta: {}, title: '', preamble: '', sections: [] })
const failed = ref(!parsed)

onMounted(() => {
  if (failed.value) emit('fallback')
})

watch(
  doc,
  () => {
    if (failed.value) return
    try {
      emit('update:modelValue', stringifyDocument(doc))
    } catch {
      // 结构异常时保留上一次可用内容，避免把文件写坏
    }
  },
  { deep: true }
)
</script>

<template>
  <div class="fm-convert-wrap">
    <p v-if="failed" class="fm-hint fm-hint--error">
      解析失败，已切换到 Markdown 视图。
    </p>
    <ApiDocView
      v-else-if="type === 'apidoc'"
      :doc="doc"
      :project-id="projectId"
      :dirty="dirty"
      @save="emit('save')"
    />
    <ApiTestView
      v-else-if="type === 'apitest'"
      :doc="doc"
      :project-id="projectId"
      :source-path="sourcePath"
    />
    <UiTestView
      v-else-if="type === 'uitest'"
      :doc="doc"
      :project-id="projectId"
      :source-path="sourcePath"
    />
    <MindMapView v-else :doc="doc" :dirty="dirty" @save="emit('save')" />
  </div>
</template>
