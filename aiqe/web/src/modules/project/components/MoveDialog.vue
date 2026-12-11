<script setup>
import { computed, ref, watch } from 'vue'

/**
 * 移动文件 / 文件夹：选择目标目录（移动后路径 = 目标目录/原名）
 */
const props = defineProps({
  visible: { type: Boolean, default: false },
  tree: { type: Array, default: () => [] },
  source: { type: Object, default: null },
  submitting: { type: Boolean, default: false }
})

const emit = defineEmits(['update:visible', 'submit'])

const selected = ref('')

/** 只保留目录节点，并补一个「工作空间根目录」作为可选项 */
function filterDirs(nodes) {
  return nodes
    .filter((node) => node.type === 'directory')
    .map((node) => ({
      name: node.name,
      relPath: node.relPath,
      children: filterDirs(node.children)
    }))
}

const dirTree = computed(() => [
  { name: '工作空间根目录', relPath: '', children: filterDirs(props.tree) }
])

/** 源节点所在目录 */
const parentRel = computed(() => {
  const parts = (props.source?.relPath ?? '').split('/').filter(Boolean)
  parts.pop()
  return parts.join('/')
})

/** 源自身、源子孙与源当前目录都不可选 */
function isDisabled(node) {
  if (!props.source) return true
  if (node.relPath === props.source.relPath) return true
  if (
    props.source.type === 'directory' &&
    node.relPath.startsWith(`${props.source.relPath}/`)
  ) {
    return true
  }
  return node.relPath === parentRel.value
}

const invalidHint = computed(() => {
  if (!selected.value) return ''
  const node = flatten(dirTree.value).find((item) => item.relPath === selected.value)
  if (!node) return ''
  if (isDisabled(node)) return '不能移动到源自身、其子目录或当前所在目录'
  return ''
})

function flatten(nodes) {
  return nodes.reduce(
    (all, node) => [...all, node, ...flatten(node.children ?? [])],
    []
  )
}

watch(
  () => props.visible,
  (visible) => {
    if (visible) selected.value = ''
  }
)

function close() {
  emit('update:visible', false)
}

function submit() {
  if (props.submitting || !selected.value || invalidHint.value) return
  emit('submit', selected.value)
}
</script>

<template>
  <el-dialog
    :model-value="visible"
    title="移动到..."
    width="520px"
    append-to-body
    :close-on-click-modal="false"
    @update:model-value="close"
  >
    <p class="dialog-hint">
      源：{{ source?.relPath || '—' }}；移动后路径 = 目标目录 / {{ source?.name || '原名' }}
    </p>
    <div class="fm-move-tree">
      <el-tree
        :data="dirTree"
        node-key="relPath"
        :props="{ label: 'name', children: 'children', disabled: isDisabled }"
        :current-node-key="selected"
        default-expand-all
        highlight-current
        :expand-on-click-node="false"
        @node-click="(data) => (selected = data.relPath)"
      />
    </div>
    <p v-if="invalidHint" class="fm-hint fm-hint--error">{{ invalidHint }}</p>

    <template #footer>
      <el-button @click="close">取消</el-button>
      <el-button
        type="primary"
        :loading="submitting"
        :disabled="!selected || Boolean(invalidHint)"
        @click="submit"
      >
        移动到此处
      </el-button>
    </template>
  </el-dialog>
</template>
