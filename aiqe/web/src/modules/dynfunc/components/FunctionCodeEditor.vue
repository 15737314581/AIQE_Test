<script setup>
import { computed, ref } from 'vue'
import hljs from 'highlight.js/lib/common'

const props = defineProps({
  modelValue: { type: String, default: '' },
  language: { type: String, default: 'python' },
  /** edit 编辑完整文件 / preview 只读预览完整文件 */
  mode: { type: String, default: 'edit' }
})

const emit = defineEmits(['update:modelValue'])

const editorRef = ref(null)
const previewRef = ref(null)
const editLayerRef = ref(null)

/** 编辑与预览共用同一份完整文件内容 */
const lineCount = computed(() => (props.modelValue ? props.modelValue.split('\n').length : 1))

/** 未识别语言时退回纯文本，避免高亮异常导致编辑器空白 */
function highlightCode(code) {
  try {
    return hljs.highlight(code, { language: props.language || 'python' }).value
  } catch {
    return code.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
  }
}

const highlighted = computed(() => highlightCode(props.modelValue || ''))

/** 编辑态高亮层：补一个换行，保证最后一行空行也能撑开高度 */
const highlightedBody = computed(() => highlightCode(`${props.modelValue || ''}\n`))

function handleInput(event) {
  emit('update:modelValue', event.target.value)
}

/** 编辑态：高亮层与透明输入框共用滚动位置 */
function syncEditScroll() {
  if (!editLayerRef.value || !editorRef.value) return
  editLayerRef.value.scrollTop = editorRef.value.scrollTop
  editLayerRef.value.scrollLeft = editorRef.value.scrollLeft
}

/** Tab 键插入两个空格，避免焦点跳转 */
function handleTab(event) {
  event.preventDefault()
  const target = event.target
  const start = target.selectionStart
  const end = target.selectionEnd
  const value = props.modelValue || ''
  emit('update:modelValue', `${value.slice(0, start)}  ${value.slice(end)}`)
  requestAnimationFrame(() => {
    target.selectionStart = target.selectionEnd = start + 2
  })
}
</script>

<template>
  <div class="fn-code-editor">
    <div class="fn-code-editor__bar">
      <span class="mono">
        {{ (language || 'python').toUpperCase() }} · 完整文件{{ mode === 'preview' ? '（预览）' : '' }}
      </span>
      <span class="fn-code-editor__meta mono">{{ lineCount }} 行</span>
    </div>
    <div class="fn-code-editor__panes fn-code-editor__panes--single">
      <div v-if="mode !== 'preview'" class="fn-code-editor__edit">
        <pre ref="editLayerRef" class="fn-code-editor__layer fn-code-render" aria-hidden="true"><code v-html="highlightedBody"></code></pre>
        <textarea
          ref="editorRef"
          class="fn-code-editor__input fn-code-editor__input--overlay"
          :value="modelValue"
          wrap="off"
          spellcheck="false"
          placeholder="# 在此编写函数逻辑，入参已按配置注入为同名变量"
          @input="handleInput"
          @scroll="syncEditScroll"
          @keydown.tab.prevent="handleTab"
        ></textarea>
      </div>
      <pre v-else ref="previewRef" class="fn-code-editor__preview fn-code-render"><code v-html="highlighted"></code></pre>
    </div>
  </div>
</template>
