<script setup>
import { computed, ref } from 'vue'
import hljs from 'highlight.js/lib/common'

/**
 * 代码文件预览：默认语法高亮只读；进入编辑态后左侧编辑、右侧实时高亮
 */
const props = defineProps({
  modelValue: { type: String, default: '' },
  extension: { type: String, default: '' },
  dirty: { type: Boolean, default: false }
})

const emit = defineEmits(['update:modelValue'])

const editing = ref(false)

const LANGUAGE_MAP = {
  py: 'python',
  js: 'javascript',
  mjs: 'javascript',
  cjs: 'javascript',
  ts: 'typescript',
  json: 'json',
  yaml: 'yaml',
  yml: 'yaml',
  xml: 'xml',
  html: 'xml',
  css: 'css',
  scss: 'scss',
  less: 'less',
  sh: 'bash',
  bash: 'bash',
  sql: 'sql',
  java: 'java',
  go: 'go',
  rs: 'rust',
  c: 'c',
  h: 'c',
  cpp: 'cpp',
  toml: 'ini',
  ini: 'ini',
  conf: 'ini',
  vue: 'xml'
}

const language = computed(() => LANGUAGE_MAP[(props.extension || '').toLowerCase()] ?? '')
const languageLabel = computed(() => language.value || 'plain text')

const highlighted = computed(() => {
  const code = props.modelValue ?? ''
  try {
    return language.value
      ? hljs.highlight(code, { language: language.value }).value
      : hljs.highlightAuto(code).value
  } catch {
    return code.replace(/[<>&]/g, (char) => ({ '<': '&lt;', '>': '&gt;', '&': '&amp;' })[char])
  }
})

function handleInput(event) {
  emit('update:modelValue', event.target.value)
}
</script>

<template>
  <div class="fm-codeview">
    <div class="fm-codeview__bar">
      <div class="fm-codeview__info">
        <span class="fm-codeview__lang">{{ languageLabel }}</span>
        <span class="badge">{{ (extension || 'text').toUpperCase() }}</span>
        <span class="badge" :class="dirty ? 'badge--warn' : 'badge--ok'">
          {{ dirty ? '未保存' : '已保存' }}
        </span>
      </div>
      <el-button size="small" @click="editing = !editing">
        {{ editing ? '查看高亮' : '编辑源码' }}
      </el-button>
    </div>

    <div v-if="editing" class="fm-codeview__panes">
      <textarea
        class="fm-editor fm-editor--pane"
        :value="modelValue"
        spellcheck="false"
        @input="handleInput"
      ></textarea>
      <pre class="fm-code fm-code--hl fm-code--pane"><code v-html="highlighted"></code></pre>
    </div>
    <pre v-else class="fm-code fm-code--hl"><code v-html="highlighted"></code></pre>
  </div>
</template>
