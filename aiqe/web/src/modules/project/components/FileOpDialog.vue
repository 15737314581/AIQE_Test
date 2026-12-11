<script setup>
import { computed, ref, watch } from 'vue'

/**
 * 新建文件夹 / 新建文件 / 重命名 共用一个弹窗
 *
 * mode：mkdir（文件夹名）/ create（文件名 + 初始内容）/ rename（新名称）
 */
const props = defineProps({
  visible: { type: Boolean, default: false },
  mode: { type: String, default: 'mkdir' },
  target: { type: Object, default: null },
  parentPath: { type: String, default: '' },
  submitting: { type: Boolean, default: false }
})

const emit = defineEmits(['update:visible', 'submit'])

const name = ref('')
const content = ref('')
const error = ref('')

const title = computed(() => {
  if (props.mode === 'create') return '新建文件'
  if (props.mode === 'rename') return '重命名'
  return '新建文件夹'
})

const nameLabel = computed(() => {
  if (props.mode === 'create') return '文件名称'
  if (props.mode === 'rename') return '新名称'
  return '文件夹名称'
})

const placeholder = computed(() => {
  if (props.mode === 'create') return '例如：测试点分析（无扩展名自动补 .md）'
  if (props.mode === 'rename') return '请输入新名称'
  return '例如：个人中心'
})

const pathHint = computed(() => {
  const parent = props.mode === 'rename' ? props.target?.relPath : props.parentPath
  return parent ? `位置：${parent}` : '位置：工作空间根目录'
})

function reset() {
  error.value = ''
  content.value = ''
  name.value = props.mode === 'rename' ? (props.target?.name ?? '') : ''
}

watch(
  () => [props.visible, props.mode, props.target?.relPath],
  ([visible]) => {
    if (visible) reset()
  },
  { immediate: true }
)

function close() {
  emit('update:visible', false)
}

function validate() {
  const value = name.value.trim()
  if (!value) {
    error.value = '名称不能为空'
    return false
  }
  if (value.length > 100) {
    error.value = '名称长度不能超过 100 个字符'
    return false
  }
  if (/[/\\]/.test(value)) {
    error.value = '名称不能包含 / 或 \\'
    return false
  }
  if (value === '.' || value === '..' || value.startsWith('.')) {
    error.value = '名称不能以 . 开头'
    return false
  }
  error.value = ''
  return true
}

function submit() {
  if (props.submitting || !validate()) return
  emit('submit', {
    name: name.value.trim(),
    content: props.mode === 'create' ? content.value : undefined
  })
}
</script>

<template>
  <el-dialog
    :model-value="visible"
    :title="title"
    width="520px"
    append-to-body
    :close-on-click-modal="false"
    @update:model-value="close"
  >
    <el-form label-position="top" @submit.prevent>
      <el-form-item :label="nameLabel" :error="error">
        <el-input
          v-model="name"
          :placeholder="placeholder"
          maxlength="100"
          show-word-limit
          @keyup.enter="submit"
        />
      </el-form-item>
      <el-form-item v-if="mode === 'create'" label="初始内容（留空自动生成标题）">
        <el-input
          v-model="content"
          type="textarea"
          :rows="5"
          placeholder="# 标题"
        />
      </el-form-item>
      <p class="dialog-hint">{{ pathHint }}</p>
    </el-form>

    <template #footer>
      <el-button @click="close">取消</el-button>
      <el-button type="primary" :loading="submitting" @click="submit">
        确定
      </el-button>
    </template>
  </el-dialog>
</template>
