<script setup>
import { onActivated, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { loadECharts } from '../services/echartsLoader'

defineOptions({ name: 'DashboardChart' })

const props = defineProps({
  option: { type: Object, required: true },
  height: { type: String, default: '280px' }
})

const el = ref(null)
const error = ref('')
let chart = null
let observer = null

async function render() {
  try {
    const echarts = await loadECharts()
    if (!el.value) return
    if (!chart) chart = echarts.init(el.value)
    chart.setOption(props.option, true)
    error.value = ''
  } catch (err) {
    error.value = err.message || '图表渲染失败'
  }
}

onMounted(() => {
  render()
  observer = new ResizeObserver(() => chart?.resize())
  if (el.value) observer.observe(el.value)
})

onActivated(() => chart?.resize())

watch(() => props.option, render, { deep: true })

onBeforeUnmount(() => {
  observer?.disconnect()
  chart?.dispose()
  chart = null
})
</script>

<template>
  <div class="dash-chart" :style="{ height }">
    <div ref="el" class="dash-chart__canvas"></div>
    <div v-if="error" class="dash-chart__error">{{ error }}</div>
  </div>
</template>

<style scoped>
.dash-chart {
  position: relative;
  width: 100%;
}

.dash-chart__canvas {
  width: 100%;
  height: 100%;
}

.dash-chart__error {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-3);
  font-size: 13px;
}
</style>
