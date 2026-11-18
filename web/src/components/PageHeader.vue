<template>
  <header class="page-head" :class="{ 'page-head--subtitle-inline': inlineSubtitle }">
    <div>
      <div v-if="eyebrow" class="eyebrow">{{ eyebrow }}</div>
      <h1>{{ title }}</h1>
      <p v-if="subtitle" class="page-sub">{{ subtitle }}</p>
    </div>
    <div v-if="$slots.default" class="page-actions">
      <slot />
    </div>
  </header>
</template>

<script setup>
defineProps({
  title: { type: String, required: true },
  subtitle: { type: String, default: '' },
  eyebrow: { type: String, default: '' },
  /** 副标题与标题同行展示（居右） */
  inlineSubtitle: { type: Boolean, default: false }
})
</script>
