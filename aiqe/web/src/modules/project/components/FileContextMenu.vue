<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

/**
 * 工作空间右键菜单
 *
 * props.type：directory（文件夹菜单）/ file（文件菜单）/ blank（空白区域菜单）
 */
const props = defineProps({
  visible: { type: Boolean, default: false },
  x: { type: Number, default: 0 },
  y: { type: Number, default: 0 },
  type: { type: String, default: 'file' }
})

const emit = defineEmits(['command', 'close'])

const menuRef = ref(null)
const position = ref({ left: 0, top: 0 })

const DIRECTORY_ITEMS = [
  { command: 'upload', label: '上传文件', icon: 'Upload' },
  { command: 'create-file', label: '新建文件', icon: 'DocumentAdd' },
  { command: 'create-folder', label: '新建文件夹', icon: 'FolderAdd' },
  { command: 'download', label: '下载到本地（打包 zip）', icon: 'Download' },
  { command: 'rename', label: '重命名', icon: 'EditPen', divided: true },
  { command: 'move', label: '移动到...', icon: 'Rank' },
  { command: 'refresh', label: '刷新', icon: 'Refresh' },
  { command: 'delete', label: '删除', icon: 'Delete', danger: true, divided: true }
]

const FILE_ITEMS = [
  { command: 'open', label: '打开', icon: 'View' },
  { command: 'download', label: '下载', icon: 'Download' },
  { command: 'rename', label: '重命名', icon: 'EditPen', divided: true },
  { command: 'move', label: '移动到...', icon: 'Rank' },
  { command: 'delete', label: '删除', icon: 'Delete', danger: true, divided: true }
]

const BLANK_ITEMS = [
  { command: 'create-file', label: '新建文件', icon: 'DocumentAdd' },
  { command: 'create-folder', label: '新建文件夹', icon: 'FolderAdd' },
  { command: 'upload', label: '上传文件', icon: 'Upload' },
  { command: 'refresh', label: '刷新', icon: 'Refresh', divided: true }
]

const items = ref(FILE_ITEMS)

watch(
  () => [props.visible, props.x, props.y, props.type],
  async ([visible]) => {
    if (!visible) return
    items.value =
      props.type === 'directory'
        ? DIRECTORY_ITEMS
        : props.type === 'blank'
          ? BLANK_ITEMS
          : FILE_ITEMS
    // 先按鼠标位置显示，再根据菜单尺寸做视口翻转
    position.value = { left: props.x, top: props.y }
    await nextTick()
    const rect = menuRef.value?.getBoundingClientRect()
    if (!rect) return
    const left = Math.min(props.x, window.innerWidth - rect.width - 8)
    const top = Math.min(props.y, window.innerHeight - rect.height - 8)
    position.value = { left: Math.max(8, left), top: Math.max(8, top) }
  },
  { immediate: true }
)

function close() {
  emit('close')
}

function handleCommand(command) {
  emit('command', command)
  close()
}

function handleWindowClick(event) {
  if (props.visible && !menuRef.value?.contains(event.target)) close()
}

function handleEsc(event) {
  if (event.key === 'Escape') close()
}

onMounted(() => {
  window.addEventListener('click', handleWindowClick)
  window.addEventListener('contextmenu', handleWindowClick)
  window.addEventListener('scroll', close, true)
  window.addEventListener('resize', close)
  window.addEventListener('keydown', handleEsc)
})

onBeforeUnmount(() => {
  window.removeEventListener('click', handleWindowClick)
  window.removeEventListener('contextmenu', handleWindowClick)
  window.removeEventListener('scroll', close, true)
  window.removeEventListener('resize', close)
  window.removeEventListener('keydown', handleEsc)
})
</script>

<template>
  <teleport to="body">
    <ul
      v-if="visible"
      ref="menuRef"
      class="fm-context-menu"
      :style="{ left: `${position.left}px`, top: `${position.top}px` }"
      @contextmenu.prevent
    >
      <template v-for="item in items" :key="item.command">
        <li v-if="item.divided" class="fm-context-menu__divider"></li>
        <li>
          <button
            type="button"
            class="fm-context-menu__item"
            :class="{ 'is-danger': item.danger }"
            @click="handleCommand(item.command)"
          >
            <el-icon><component :is="item.icon" /></el-icon>
            <span>{{ item.label }}</span>
          </button>
        </li>
      </template>
    </ul>
  </teleport>
</template>
