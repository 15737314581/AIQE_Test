<script setup>
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { getFileContent, ensureInlineAuth, rawFileUrl, saveFile } from '../../services/fileService'
import MarkdownEditor from './MarkdownEditor.vue'
import MarkdownSplitView from './MarkdownSplitView.vue'
import CodeEditor from './CodeEditor.vue'
import TextPreview from './TextPreview.vue'
import ImagePreview from './ImagePreview.vue'
import HtmlPreview from './HtmlPreview.vue'
import ConvertView from './convert/ConvertView.vue'
import { parseConvert } from './convert/parser'

/**
 * 文件查看 / 编辑器调度器
 *
 * 视图优先级：强制源码 → 强制 Markdown → convert 专属视图 → 按扩展名默认视图
 */
const props = defineProps({
  file: { type: Object, required: true },
  projectId: { type: [Number, String], required: true },
  presetDirs: { type: Array, default: () => [] }
})

const emit = defineEmits(['saved', 'action'])

const IMAGE_EXTENSIONS = ['png', 'jpg', 'jpeg', 'gif', 'bmp', 'webp', 'svg', 'ico']
const MARKDOWN_EXTENSIONS = ['md', 'markdown']
const HTML_EXTENSIONS = ['html', 'htm']
const CODE_EXTENSIONS = [
  'py', 'js', 'mjs', 'cjs', 'ts', 'json', 'yaml', 'yml', 'xml', 'css', 'scss', 'less',
  'sh', 'bash', 'sql', 'java', 'go', 'rs', 'c', 'h', 'cpp', 'toml', 'ini', 'conf', 'vue'
]

const loading = ref(false)
const error = ref('')
const contentError = ref('')
const content = ref('')
const draft = ref('')
const saving = ref(false)
const forceMode = ref('auto')
const convertFallback = ref(false)
/** 保存后自增，用于刷新图片 / iframe 的 raw 缓存 */
const rawVersion = ref(0)
/** 文件元信息：读取内容后以接口返回为准 */
const meta = ref({ size: 0, modifiedAt: 0, encoding: '', isBinary: false })

const extension = computed(() => (props.file?.extension || '').toLowerCase())
const isImage = computed(() => IMAGE_EXTENSIONS.includes(extension.value))
const isHtml = computed(() => HTML_EXTENSIONS.includes(extension.value))
const isMarkdown = computed(() => MARKDOWN_EXTENSIONS.includes(extension.value))
const isText = computed(() => !isImage.value)
const isCode = computed(() => CODE_EXTENSIONS.includes(extension.value))
const isPreset = computed(() => props.presetDirs.includes(props.file?.relPath))

const convertType = computed(() => (isMarkdown.value ? parseConvert(content.value) : null))
const rawUrl = computed(() => {
  const base = rawFileUrl(props.projectId, props.file.relPath)
  return rawVersion.value ? `${base}?v=${rawVersion.value}` : base
})
const dirty = computed(() => draft.value !== content.value)

/** 当前视图：强制入口优先于按扩展名的默认渲染，便于排查渲染异常 */
const mode = computed(() => {
  if (isImage.value) return 'image'
  if (forceMode.value === 'force-source') return 'source'
  if (forceMode.value === 'force-md') return 'markdown-force'
  if (isHtml.value) return 'html'
  if (convertType.value && !convertFallback.value) return 'convert'
  if (isMarkdown.value) return 'markdown'
  if (isCode.value) return 'code'
  return 'text'
})

/** 各视图均支持保存（思维导图编辑后同样写回文件） */
const showSave = computed(() =>
  ['markdown', 'markdown-force', 'code', 'convert'].includes(mode.value)
)
const metaType = computed(() => (meta.value.isBinary ? '二进制' : '文本'))

function formatSize(size) {
  if (!size) return '0 B'
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${(size / 1024 / 1024).toFixed(2)} MB`
}

function pad(value) {
  return value < 10 ? `0${value}` : `${value}`
}

function formatTime(timestamp) {
  if (!timestamp) return '-'
  const date = new Date(timestamp)
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`
}

function resetMeta() {
  meta.value = {
    size: props.file?.size ?? 0,
    modifiedAt: props.file?.modifiedAt ?? 0,
    encoding: '',
    isBinary: false
  }
}

async function load() {
  error.value = ''
  contentError.value = ''
  content.value = ''
  draft.value = ''
  forceMode.value = 'auto'
  convertFallback.value = false
  rawVersion.value = 0
  resetMeta()

  if (!props.file || props.file.type !== 'file') return

  // 图片 / HTML 走 raw 内嵌请求，先确保 Cookie 鉴权已就绪
  if (isImage.value || isHtml.value) {
    loading.value = true
    try {
      await ensureInlineAuth()
    } catch (err) {
      error.value = err.message || '内嵌预览鉴权失败，请重新登录'
      loading.value = false
      return
    }
    loading.value = false
    // HTML 额外读取源码，供「源码查看 / 强制 Markdown」排查使用；失败不阻断 iframe
    if (isHtml.value) {
      try {
        const data = await getFileContent(props.projectId, props.file.relPath)
        meta.value = {
          size: data.size,
          modifiedAt: data.modifiedAt,
          encoding: data.encoding,
          isBinary: data.isBinary
        }
        if (!data.isBinary) {
          content.value = data.content ?? ''
          draft.value = data.content ?? ''
        }
      } catch (err) {
        contentError.value = err.message || '源码读取失败，可先使用 HTML 预览或下载查看'
      }
    }
    return
  }

  loading.value = true
  try {
    const data = await getFileContent(props.projectId, props.file.relPath)
    meta.value = {
      size: data.size,
      modifiedAt: data.modifiedAt,
      encoding: data.encoding,
      isBinary: data.isBinary
    }
    if (data.isBinary) {
      error.value = '二进制文件，不支持在线预览，可下载后查看。'
      return
    }
    content.value = data.content ?? ''
    draft.value = data.content ?? ''
  } catch (err) {
    error.value = err.message || '文件内容读取失败'
  } finally {
    loading.value = false
  }
}

watch(() => [props.file?.relPath, props.projectId], load, { immediate: true })

/** convert 解析失败：回退 Markdown 视图 */
function handleFallback() {
  convertFallback.value = true
  ElMessage.warning('专属视图解析失败，已切换到 Markdown 视图')
}

/** 切换强制视图：回到自动时清掉专属视图回退标记 */
function setForceMode(next) {
  forceMode.value = next
  if (next === 'auto') convertFallback.value = false
}

function emitAction(action) {
  emit('action', action, props.file)
}

async function handleSave() {
  if (!showSave.value || !dirty.value || saving.value) return

  saving.value = true
  try {
    const node = await saveFile(props.projectId, { path: props.file.relPath, content: draft.value })
    content.value = draft.value
    rawVersion.value += 1
    meta.value = {
      ...meta.value,
      size: node?.size ?? meta.value.size,
      modifiedAt: node?.modifiedAt ?? Date.now(),
      encoding: 'utf-8'
    }
    ElMessage.success('文件已保存')
    emit('saved', props.file)
  } catch (err) {
    ElMessage.error(err.message || '文件保存失败')
  } finally {
    saving.value = false
  }
}

/** 切换强制视图时用 key 重建子组件，避免实例状态串档 */
function viewKey(name) {
  return `${props.file.relPath}:${name}:${forceMode.value}`
}
</script>

<template>
  <div class="fm-viewer">
    <div class="fm-viewer__bar">
      <el-icon :size="16"><Document /></el-icon>
      <strong class="fm-file__title">{{ file.name }}</strong>
      <span class="badge">{{ (extension || '无扩展名').toUpperCase() }}</span>
      <span v-if="convertType" class="badge badge--ok">convert: {{ convertType }}</span>
      <span v-if="dirty" class="badge badge--warn">未保存</span>

      <div class="fm-viewer__actions">
        <el-button
          v-if="showSave"
          size="small"
          type="primary"
          :disabled="!dirty"
          :loading="saving"
          @click="handleSave"
        >
          保存当前文件
        </el-button>
        <el-button size="small" @click="emitAction('download')">下载</el-button>
        <el-button size="small" @click="emitAction('rename')">重命名</el-button>
        <el-button size="small" @click="emitAction('move')">移动到...</el-button>
        <el-button
          v-if="!isPreset"
          size="small"
          type="danger"
          plain
          @click="emitAction('delete')"
        >
          删除
        </el-button>
        <el-divider v-if="isText" direction="vertical" />
        <el-button-group v-if="isText">
          <el-button
            size="small"
            :type="forceMode === 'force-md' ? 'primary' : ''"
            :disabled="forceMode === 'force-md'"
            @click="setForceMode('force-md')"
          >
            强制 MD 打开
          </el-button>
          <el-button
            size="small"
            :type="forceMode === 'force-source' ? 'primary' : ''"
            :disabled="forceMode === 'force-source'"
            @click="setForceMode('force-source')"
          >
            强制源码
          </el-button>
          <el-button
            v-if="forceMode !== 'auto'"
            size="small"
            @click="setForceMode('auto')"
          >
            自动
          </el-button>
        </el-button-group>
      </div>
    </div>

    <el-descriptions class="fm-meta" :column="4" border size="small">
      <el-descriptions-item label="路径" :span="4">
        <code class="mono">{{ file.relPath }}</code>
      </el-descriptions-item>
      <el-descriptions-item label="大小">{{ formatSize(meta.size) }}</el-descriptions-item>
      <el-descriptions-item label="修改时间">{{ formatTime(meta.modifiedAt) }}</el-descriptions-item>
      <el-descriptions-item label="编码">{{ meta.encoding || '-' }}</el-descriptions-item>
      <el-descriptions-item label="类型">{{ metaType }}</el-descriptions-item>
    </el-descriptions>

    <div v-loading="loading" class="fm-viewer__body">
      <p v-if="loading" class="fm-hint">正在读取文件…</p>
      <p v-else-if="error" class="fm-hint fm-hint--error">{{ error }}</p>
      <p
        v-else-if="contentError && (mode === 'source' || mode === 'markdown')"
        class="fm-hint fm-hint--error"
      >
        {{ contentError }}
      </p>

      <ImagePreview
        v-else-if="mode === 'image'"
        :src="rawUrl"
        :name="file.name"
        :size="meta.size"
      />
      <HtmlPreview v-else-if="mode === 'html'" :src="rawUrl" />
      <TextPreview v-else-if="mode === 'source'" :key="viewKey('source')" :model-value="draft" />
      <MarkdownSplitView
        v-else-if="mode === 'markdown-force'"
        :key="viewKey('markdown-force')"
        v-model="draft"
      />
      <MarkdownEditor
        v-else-if="mode === 'markdown'"
        :key="viewKey('markdown')"
        v-model="draft"
      />
      <CodeEditor
        v-else-if="mode === 'code'"
        :key="viewKey('code')"
        v-model="draft"
        :extension="extension"
        :dirty="dirty"
      />
      <ConvertView
        v-else-if="mode === 'convert'"
        :key="viewKey('convert')"
        v-model="draft"
        :type="convertType"
        :project-id="projectId"
        :source-path="file.relPath"
        :dirty="dirty"
        @save="handleSave"
        @fallback="handleFallback"
      />
      <TextPreview v-else :key="viewKey('text')" :model-value="draft" />
    </div>
  </div>
</template>
