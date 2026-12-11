<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

/** 图片预览：走 raw 接口，鉴权依赖登录 Cookie */
const props = defineProps({
  src: { type: String, required: true },
  name: { type: String, default: '' },
  size: { type: Number, default: 0 }
})

const ZOOM_STEP = 0.2
const ZOOM_MIN = 0.2
const ZOOM_MAX = 5

const bodyRef = ref(null)
const failed = ref(false)
const zoom = ref(1)
const rotate = ref(0)
/** 原图尺寸与可视区尺寸，用于按 100% 适配显示 */
const natural = ref({ w: 0, h: 0 })
const box = ref({ w: 0, h: 0 })

const percent = computed(() => Math.round(zoom.value * 100))

/** 100% 时按可视区等比适配后的基准尺寸 */
const base = computed(() => {
  const { w, h } = natural.value
  const { w: bw, h: bh } = box.value
  if (!w || !h || !bw || !bh) return { w: 0, h: 0 }
  const fit = Math.min(bw / w, bh / h, 1)
  return { w: Math.round(w * fit), h: Math.round(h * fit) }
})

/** 实际显示尺寸：基准尺寸 × 缩放 */
const shown = computed(() => ({
  w: Math.round(base.value.w * zoom.value),
  h: Math.round(base.value.h * zoom.value)
}))

const isSwapped = computed(() => rotate.value % 180 !== 0)

const canvasStyle = computed(() => {
  const { w, h } = shown.value
  return isSwapped.value
    ? { width: `${h}px`, height: `${w}px` }
    : { width: `${w}px`, height: `${h}px` }
})

const imageStyle = computed(() => ({
  width: `${shown.value.w}px`,
  height: `${shown.value.h}px`,
  transform: `translate(-50%, -50%) rotate(${rotate.value}deg)`
}))

function formatSize(size) {
  if (!size) return '0 B'
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${(size / 1024 / 1024).toFixed(2)} MB`
}

/** 记录可视区（去掉内边距）尺寸，窗口变化时重算基准尺寸 */
function measure() {
  const el = bodyRef.value
  if (!el) return
  const style = getComputedStyle(el)
  box.value = {
    w: el.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight),
    h: el.clientHeight - parseFloat(style.paddingTop) - parseFloat(style.paddingBottom)
  }
}

let observer = null

onMounted(() => {
  if (typeof ResizeObserver !== 'undefined' && bodyRef.value) {
    observer = new ResizeObserver(measure)
    observer.observe(bodyRef.value)
  }
  measure()
})

onBeforeUnmount(() => {
  observer?.disconnect()
  observer = null
})

function onImageLoad(event) {
  natural.value = {
    w: event.target.naturalWidth,
    h: event.target.naturalHeight
  }
  measure()
}

/** 缩放/旋转后保持视口中心对应的图像位置，避免跳回左上角 */
async function keepAnchor(ratio) {
  const el = bodyRef.value
  if (!el) return
  const left = el.scrollLeft
  const top = el.scrollTop
  await nextTick()
  el.scrollLeft = left * ratio
  el.scrollTop = top * ratio
}

function zoomBy(delta) {
  const next = Math.round((zoom.value + delta) * 100) / 100
  const clamped = Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, next))
  if (clamped === zoom.value) return
  const ratio = clamped / zoom.value
  zoom.value = clamped
  keepAnchor(ratio)
}

function resetZoom() {
  if (zoom.value === 1) return
  const ratio = 1 / zoom.value
  zoom.value = 1
  keepAnchor(ratio)
}

function rotateBy() {
  rotate.value = (rotate.value + 90) % 360
}

/* ---------- 拖动平移：放大后按住图片即可上下左右移动 ---------- */
let dragState = null

function canPan() {
  const el = bodyRef.value
  return !!el && (el.scrollWidth > el.clientWidth || el.scrollHeight > el.clientHeight)
}

function onPointerDown(event) {
  const el = bodyRef.value
  if (!el || event.button !== 0 || !canPan()) return
  dragState = {
    x: event.clientX,
    y: event.clientY,
    left: el.scrollLeft,
    top: el.scrollTop
  }
  el.setPointerCapture?.(event.pointerId)
  el.classList.add('is-dragging')
}

function onPointerMove(event) {
  if (!dragState || !bodyRef.value) return
  const el = bodyRef.value
  el.scrollLeft = dragState.left - (event.clientX - dragState.x)
  el.scrollTop = dragState.top - (event.clientY - dragState.y)
}

function onPointerUp(event) {
  if (!dragState) return
  dragState = null
  const el = bodyRef.value
  el?.classList.remove('is-dragging')
  el?.releasePointerCapture?.(event.pointerId)
}

watch(
  () => props.src,
  () => {
    failed.value = false
    zoom.value = 1
    rotate.value = 0
    natural.value = { w: 0, h: 0 }
  }
)
</script>

<template>
  <div class="fm-image">
    <div class="fm-image__bar">
      <span class="fm-image__info">
        <el-icon><Picture /></el-icon>
        <span class="fm-image__name" :title="name">{{ name }}</span>
        <span v-if="size" class="fm-image__size">· {{ formatSize(size) }}</span>
      </span>

      <div class="fm-image__actions">
        <el-button-group>
          <el-button size="small" :disabled="zoom <= ZOOM_MIN" @click="zoomBy(-ZOOM_STEP)">
            -
          </el-button>
          <el-button size="small" class="fm-image__percent" @click="resetZoom">
            {{ percent }}%
          </el-button>
          <el-button size="small" :disabled="zoom >= ZOOM_MAX" @click="zoomBy(ZOOM_STEP)">
            +
          </el-button>
        </el-button-group>
        <el-button size="small" @click="rotateBy">旋转</el-button>
      </div>
    </div>

    <div
      ref="bodyRef"
      class="fm-image__body"
      @pointerdown="onPointerDown"
      @pointermove="onPointerMove"
      @pointerup="onPointerUp"
      @pointercancel="onPointerUp"
    >
      <p v-if="failed" class="fm-hint fm-hint--error">
        图片加载失败：请确认文件存在，且当前登录态有效（可重新登录后重试）。
      </p>
      <div v-else class="fm-image__canvas" :style="canvasStyle">
        <img
          :src="src"
          :alt="name"
          :style="imageStyle"
          draggable="false"
          @load="onImageLoad"
          @error="failed = true"
        />
      </div>
    </div>
  </div>
</template>
