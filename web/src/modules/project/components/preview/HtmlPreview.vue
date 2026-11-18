<script setup>
/** HTML 预览：同源 iframe，相对路径资源可随登录 Cookie 正常加载 */
defineProps({
  src: { type: String, required: true }
})
</script>

<template>
  <div class="fm-html">
    <iframe :src="src" sandbox="allow-scripts allow-same-origin"></iframe>
  </div>
</template>
