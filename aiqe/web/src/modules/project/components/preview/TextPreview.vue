<script setup>
/** 其他文本文件：只读源码展示 */
defineProps({
  modelValue: { type: String, default: '' }
})
</script>

<template>
  <pre class="fm-code">{{ modelValue }}</pre>
</template>
