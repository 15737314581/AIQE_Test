<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import Vditor from 'vditor'
import 'vditor/dist/index.css'

/**
 * 强制 Markdown 视图：左源码、右实时预览，支持分屏 / 源码 / 预览三种模式
 * 用于排查专属视图渲染异常，也便于直接修改原始 Markdown
 */
const props = defineProps({
  modelValue: { type: String, default: '' }
})

const emit = defineEmits(['update:modelValue'])

const viewMode = ref('split')
const html = ref('')
let renderTimer = null

const isDark = document.documentElement.dataset.mode !== 'light'
const byteSize = computed(() => new TextEncoder().encode(props.modelValue ?? '').length)

/** 预览时隐藏 convert 等 frontmatter，源码区仍保留完整内容 */
function stripFrontMatter(markdown) {
  return (markdown || '').replace(/^---\r?\n[\s\S]*?\r?\n---\r?\n?/, '')
}

async function render() {
  try {
    html.value = await Vditor.md2html(stripFrontMatter(props.modelValue), {
      mode: isDark ? 'dark' : 'light',
      theme: { current: isDark ? 'dark' : 'classic' },
      hljs: { style: isDark ? 'native' : 'github' },
      anchor: 0
    })
  } catch {
    html.value = ''
  }
}

watch(
  () => props.modelValue,
  () => {
    clearTimeout(renderTimer)
    renderTimer = setTimeout(render, 200)
  },
  { immediate: true }
)

onBeforeUnmount(() => clearTimeout(renderTimer))

function handleInput(event) {
  emit('update:modelValue', event.target.value)
}
</script>

<template>
  <div class="fm-mdview">
    <div class="fm-mdview__bar">
      <span class="fm-mdview__meta">Markdown · {{ byteSize }} 字节</span>
      <el-button-group>
        <el-button size="small" :type="viewMode === 'split' ? 'primary' : ''" @click="viewMode = 'split'">
          分屏
        </el-button>
        <el-button size="small" :type="viewMode === 'source' ? 'primary' : ''" @click="viewMode = 'source'">
          源码
        </el-button>
        <el-button size="small" :type="viewMode === 'preview' ? 'primary' : ''" @click="viewMode = 'preview'">
          预览
        </el-button>
      </el-button-group>
    </div>

    <div class="fm-mdview__panes" :class="`fm-mdview__panes--${viewMode}`">
      <textarea
        v-if="viewMode !== 'preview'"
        class="fm-mdview__source"
        :value="modelValue"
        spellcheck="false"
        @input="handleInput"
      ></textarea>
      <div
        v-if="viewMode !== 'source'"
        class="fm-mdview__preview vditor-reset"
        v-html="html"
      ></div>
    </div>
  </div>
</template>
