<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'
import Vditor from 'vditor'
import 'vditor/dist/index.css'

/**
 * Markdown 所见即所得编辑器（vditor ir 模式）
 * 输入时向父组件同步最新文本；父组件切换视图时通过 key 重建实例
 */
const props = defineProps({
  modelValue: { type: String, default: '' }
})

const emit = defineEmits(['update:modelValue'])

const host = ref(null)
let vditor = null
let ready = false

const isDark = document.documentElement.dataset.mode !== 'light'

onMounted(() => {
  vditor = new Vditor(host.value, {
    mode: 'ir',
    height: 520,
    cache: { enable: false },
    theme: isDark ? 'dark' : 'classic',
    value: props.modelValue,
    placeholder: '在这里编写 Markdown 内容...',
    counter: { enable: true, type: 'markdown' },
    input: () => emit('update:modelValue', vditor.getValue()),
    after: () => {
      ready = true
    }
  })
})

onBeforeUnmount(() => {
  // vditor 初始化未完成时销毁会触发内部异常，此时直接放弃实例
  if (!ready) {
    vditor = null
    return
  }
  try {
    vditor?.destroy()
  } catch {
    // 忽略销毁异常，不影响页面
  }
  vditor = null
})
</script>

<template>
  <div ref="host" class="fm-vditor"></div>
</template>
