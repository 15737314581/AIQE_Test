<template>
  <div class="page">
    <PageHeader title="知识库" :subtitle="subtitle" inline-subtitle>
      <el-input
        v-model="keyword"
        class="kb-search"
        clearable
        placeholder="搜索文件名（含子文件夹）"
        data-testid="kb-search-input"
      >
        <template #prefix>
          <el-icon><Search /></el-icon>
        </template>
      </el-input>
      <el-button :disabled="!projectId" :loading="loading" @click="refreshAll">
        <el-icon><Refresh /></el-icon>
        刷新
      </el-button>
      <el-button :disabled="!projectId" @click="openCreateFolder">
        <el-icon><FolderAdd /></el-icon>
        新建文件夹
      </el-button>
      <el-button
        type="primary"
        :disabled="!projectId"
        :loading="uploading"
        @click="triggerUpload"
      >
        <el-icon><Upload /></el-icon>
        上传文档
      </el-button>
      <input
        ref="fileInputRef"
        class="kb-upload-input"
        type="file"
        multiple
        data-testid="kb-file-input"
        @change="handleFilesPicked"
      />
    </PageHeader>

    <div v-if="!projectId" class="panel">
      <div class="kb-empty">
        <span class="kb-empty__icon">
          <el-icon :size="20"><Collection /></el-icon>
        </span>
        <strong>NO PROJECT</strong>
        <span>请先在项目中心选择当前项目，再维护知识库。</span>
      </div>
    </div>

    <template v-else>
      <div class="kb-meta">
        <span class="kb-meta__dot" />
        <span>当前项目 <strong>{{ projectName }}</strong></span>
        <span class="kb-meta__sep mono">AI-知识库</span>
      </div>

      <div class="kb-layout">
        <aside class="panel kb-tree-panel">
          <div class="kb-tree__head">
            <h3>文件夹</h3>
            <el-button text size="small" title="新建文件夹" @click="openCreateFolder">
              <el-icon><Plus /></el-icon>
            </el-button>
          </div>

          <el-tree
            ref="treeRef"
            :data="folderTreeData"
            :props="{ label: 'name', children: 'children' }"
            node-key="path"
            highlight-current
            default-expand-all
            :expand-on-click-node="false"
            :current-node-key="currentPath"
            data-testid="kb-folder-tree"
            @node-click="handleNodeClick"
          >
            <template #default="{ data }">
              <span class="kb-tree__node">
                <el-icon class="kb-tree__icon"><Folder /></el-icon>
                <span class="kb-tree__label" :title="data.name">{{ data.name }}</span>
              </span>
            </template>
          </el-tree>
        </aside>

        <section class="panel kb-main">
          <div class="kb-toolbar">
            <div v-if="searchMode" class="kb-search-summary" data-testid="kb-search-summary">
              搜索「{{ keyword.trim() }}」的结果
            </div>
            <el-breadcrumb v-else separator="/" class="kb-crumbs">
              <el-breadcrumb-item v-for="(crumb, index) in breadcrumbs" :key="crumb.path">
                <button
                  type="button"
                  class="kb-crumb"
                  :class="{ 'is-current': index === breadcrumbs.length - 1 }"
                  @click="enterFolder(crumb.path)"
                >
                  {{ crumb.name }}
                </button>
              </el-breadcrumb-item>
            </el-breadcrumb>
            <span class="kb-toolbar__count mono">{{ rows.length }} 项</span>
          </div>

          <el-table v-loading="tableLoading" :data="rows" size="small" style="width: 100%">
            <el-table-column label="名称" min-width="260">
              <template #default="{ row }">
                <button
                  type="button"
                  class="kb-name"
                  :class="{ 'is-folder': row.type === 'folder' }"
                  :data-testid="row.type === 'folder' ? 'kb-folder-row' : 'kb-file-row'"
                  :title="row.name"
                  @click="handleNameClick(row)"
                >
                  <el-icon class="kb-name__icon">
                    <Folder v-if="row.type === 'folder'" />
                    <Document v-else />
                  </el-icon>
                  <span class="kb-name__text">{{ row.name }}</span>
                </button>
              </template>
            </el-table-column>

            <el-table-column v-if="searchMode" label="所在位置" min-width="180">
              <template #default="{ row }">
                <span class="mono muted">{{ parentLabel(row.path) }}</span>
              </template>
            </el-table-column>

            <el-table-column label="类型" width="110">
              <template #default="{ row }">
                <span class="badge kb-tag">
                  {{ row.type === 'folder' ? '文件夹' : (row.extension || '文件').toUpperCase() }}
                </span>
              </template>
            </el-table-column>

            <el-table-column label="大小" width="110">
              <template #default="{ row }">
                <span class="mono">{{ row.type === 'folder' ? '—' : formatSize(row.size) }}</span>
              </template>
            </el-table-column>

            <el-table-column label="更新时间" width="170">
              <template #default="{ row }">
                <span class="mono">{{ formatTime(row.modifiedAt) }}</span>
              </template>
            </el-table-column>

            <el-table-column label="操作" width="140" fixed="right">
              <template #default="{ row }">
                <template v-if="row.type === 'folder'">
                  <el-button link type="primary" size="small" @click="enterFolder(row.path)">
                    进入
                  </el-button>
                </template>
                <template v-else>
                  <el-button link type="primary" size="small" @click="openPreview(row)">
                    查看
                  </el-button>
                  <el-button link type="danger" size="small" @click="handleDelete(row)">
                    删除
                  </el-button>
                </template>
              </template>
            </el-table-column>

            <template #empty>
              <div class="kb-empty kb-empty--table">
                <span class="kb-empty__icon">
                  <el-icon :size="20"><Document /></el-icon>
                </span>
                <strong>EMPTY</strong>
                <span>当前文件夹暂无内容，点击右上角「上传文档」开始维护。</span>
              </div>
            </template>
          </el-table>
        </section>
      </div>
    </template>

    <el-dialog
      v-model="previewVisible"
      :title="previewTarget?.name || '文件预览'"
      width="820px"
      append-to-body
      class="kb-preview-dialog"
    >
      <div v-loading="previewLoading" class="kb-preview">
        <template v-if="preview">
          <div class="kb-preview__meta">
            <span class="mono">{{ preview.path }}</span>
            <span class="mono">{{ formatSize(preview.size) }}</span>
            <span class="mono">{{ formatTime(preview.modifiedAt) }}</span>
          </div>
          <pre v-if="preview.text" class="kb-preview__text" data-testid="kb-preview-text">{{ preview.text }}</pre>
          <div v-else class="kb-preview__fallback">
            <p>该文件为二进制或超出在线预览大小限制，请下载后打开。</p>
          </div>
        </template>
        <p v-else-if="previewError" class="kb-preview__error">{{ previewError }}</p>
      </div>

      <template #footer>
        <el-button @click="previewVisible = false">关闭</el-button>
        <el-button
          v-if="previewTarget"
          type="primary"
          plain
          :loading="downloading"
          @click="downloadPreview"
        >
          下载打开
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import PageHeader from '@/components/PageHeader.vue'
import { useProjectStore } from '@/modules/project/store'
import {
  createKnowledgeFolder,
  deleteKnowledgeEntry,
  downloadKnowledgeFile,
  getKnowledgeContent,
  getKnowledgeTree,
  listKnowledgeDirectory,
  searchKnowledgeFiles,
  uploadKnowledgeFiles
} from '../services/knowledgeService'

const projectStore = useProjectStore()

const projectId = computed(() => projectStore.state.current?.id ?? null)
const projectName = computed(() => projectStore.state.current?.name ?? '')
const subtitle = computed(() =>
  projectName.value
    ? '文档存放在当前项目工作空间的 AI-知识库 目录，左侧按文件夹分类浏览。'
    : '知识库按项目隔离，请先在项目中心选择项目。'
)

const treeRef = ref(null)
const folderTreeData = ref([])
const currentPath = ref('')
const breadcrumbs = ref([{ name: 'AI-知识库', path: '' }])
const folders = ref([])
const files = ref([])
const loading = ref(false)
const uploading = ref(false)
const fileInputRef = ref(null)

/* ---------- 搜索 ---------- */

const keyword = ref('')
const searchMode = ref(false)
const searchResults = ref([])
const searching = ref(false)

/** 右侧列表：搜索模式展示搜索结果，否则文件夹在前、文件在后 */
const rows = computed(() =>
  searchMode.value ? searchResults.value : [...folders.value, ...files.value]
)

const tableLoading = computed(() => loading.value || searching.value)

async function loadTree() {
  if (!projectId.value) {
    folderTreeData.value = []
    return
  }
  try {
    folderTreeData.value = [await getKnowledgeTree(projectId.value)]
    await nextTick()
    treeRef.value?.setCurrentKey(currentPath.value)
  } catch (error) {
    folderTreeData.value = []
    ElMessage.error(error.message || '文件夹树加载失败')
  }
}

async function loadDirectory() {
  if (!projectId.value) {
    folders.value = []
    files.value = []
    return
  }
  loading.value = true
  try {
    const data = await listKnowledgeDirectory(projectId.value, currentPath.value)
    breadcrumbs.value = data.breadcrumbs.length
      ? data.breadcrumbs
      : [{ name: 'AI-知识库', path: '' }]
    folders.value = data.folders.map((item) => ({ ...item, type: 'folder' }))
    files.value = data.files.map((item) => ({ ...item, type: 'file' }))
  } catch (error) {
    // 当前目录可能已在磁盘上被删除，回退到根目录重试一次
    if (currentPath.value) {
      ElMessage.warning('当前文件夹不存在，已返回知识库根目录')
      currentPath.value = ''
      treeRef.value?.setCurrentKey('')
      loading.value = false
      await loadDirectory()
      return
    }
    ElMessage.error(error.message || '知识库加载失败')
  } finally {
    loading.value = false
  }
}

async function refreshAll() {
  await Promise.all([loadTree(), loadDirectory(), searchMode.value ? runSearch() : null])
}

/** 点击树节点进入对应文件夹 */
function handleNodeClick(data) {
  enterFolder(data.path)
}

/** 进入文件夹：退出搜索态，更新面包屑与右侧列表 */
function enterFolder(path) {
  const target = path ?? ''
  if (target === currentPath.value && !searchMode.value) return
  if (searchMode.value) {
    keyword.value = ''
    searchMode.value = false
    searchResults.value = []
  }
  currentPath.value = target
  treeRef.value?.setCurrentKey(target)
  loadDirectory()
}

/** 点击文件名：文件夹进入，文件打开预览 */
function handleNameClick(row) {
  if (row.type === 'folder') enterFolder(row.path)
  else openPreview(row)
}

/** 新建文件夹：创建在当前文件夹下 */
async function openCreateFolder() {
  if (!projectId.value) return
  let name = ''
  try {
    const { value } = await ElMessageBox.prompt('请输入文件夹名称', '新建文件夹', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      inputValue: '',
      inputValidator: (input) => {
        const text = (input || '').trim()
        if (!text) return '文件夹名称不能为空'
        if (text.length > 100) return '文件夹名称长度不能超过 100 位'
        if (/[/\\]/.test(text)) return '文件夹名称不能包含路径分隔符'
        return true
      }
    })
    name = (value || '').trim()
  } catch {
    return
  }
  if (!name) return

  try {
    await createKnowledgeFolder({
      projectId: projectId.value,
      parentPath: currentPath.value,
      name
    })
    ElMessage.success(`文件夹「${name}」已创建`)
    await refreshAll()
  } catch (error) {
    ElMessage.error(error.message || '文件夹创建失败')
  }
}

/* ---------- 上传文档 ---------- */

function triggerUpload() {
  if (!projectId.value || uploading.value) return
  fileInputRef.value?.click()
}

async function handleFilesPicked(event) {
  const picked = Array.from(event.target.files || [])
  event.target.value = ''
  if (!picked.length) return

  uploading.value = true
  try {
    const saved = await uploadKnowledgeFiles({
      projectId: projectId.value,
      parentPath: currentPath.value,
      files: picked
    })
    ElMessage.success(`已上传 ${saved.length} 个文件`)
    await refreshAll()
  } catch (error) {
    ElMessage.error(error.message || '文件上传失败')
  } finally {
    uploading.value = false
  }
}

/* ---------- 搜索 ---------- */

let searchTimer = null

async function runSearch() {
  const text = keyword.value.trim()
  if (!projectId.value || !text) return
  searching.value = true
  try {
    const results = await searchKnowledgeFiles(projectId.value, text)
    searchResults.value = results.map((item) => ({ ...item, type: 'file' }))
    searchMode.value = true
  } catch (error) {
    ElMessage.error(error.message || '搜索失败')
  } finally {
    searching.value = false
  }
}

watch(keyword, (value) => {
  clearTimeout(searchTimer)
  if (!value.trim()) {
    searchMode.value = false
    searchResults.value = []
    return
  }
  searchTimer = setTimeout(runSearch, 300)
})

/** 搜索结果所在文件夹（相对知识库根目录） */
function parentLabel(path) {
  const index = (path || '').lastIndexOf('/')
  return index === -1 ? 'AI-知识库' : path.slice(0, index)
}

/* ---------- 查看 / 下载 ---------- */

const previewVisible = ref(false)
const previewLoading = ref(false)
const previewTarget = ref(null)
const preview = ref(null)
const previewError = ref('')
const downloading = ref(false)

/** 打开预览：文本直接展示，二进制则提示下载打开 */
async function openPreview(row) {
  previewTarget.value = row
  previewVisible.value = true
  previewLoading.value = true
  preview.value = null
  previewError.value = ''
  try {
    const data = await getKnowledgeContent(projectId.value, row.path)
    preview.value = {
      name: data.name,
      path: data.path || row.path,
      size: data.size,
      modifiedAt: data.modifiedAt,
      text: data.isBinary ? '' : data.content || ''
    }
  } catch (error) {
    previewError.value = error.message || '文件内容读取失败'
  } finally {
    previewLoading.value = false
  }
}

async function downloadFile(row) {
  downloading.value = true
  try {
    const { blob, filename } = await downloadKnowledgeFile(projectId.value, row.path)
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = filename || row.name
    document.body.appendChild(link)
    link.click()
    link.remove()
    URL.revokeObjectURL(url)
  } catch (error) {
    ElMessage.error(error.message || '文件下载失败')
  } finally {
    downloading.value = false
  }
}

function downloadPreview() {
  if (previewTarget.value) downloadFile(previewTarget.value)
}

/* ---------- 删除 ---------- */

async function handleDelete(row) {
  try {
    await ElMessageBox.confirm(
      `确定要删除文件「${row.name}」吗？删除后不可恢复。`,
      '删除文件',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' }
    )
  } catch {
    return
  }

  try {
    await deleteKnowledgeEntry(projectId.value, row.path)
    ElMessage.success('文件已删除')
    await refreshAll()
  } catch (error) {
    ElMessage.error(error.message || '文件删除失败')
  }
}

/* ---------- 展示辅助 ---------- */

function formatSize(bytes) {
  const value = Number(bytes) || 0
  if (value < 1024) return `${value} B`
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`
  return `${(value / 1024 / 1024).toFixed(1)} MB`
}

function formatTime(milliseconds) {
  const value = Number(milliseconds) || 0
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  const pad = (number) => String(number).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(
    date.getHours()
  )}:${pad(date.getMinutes())}`
}

watch(projectId, () => {
  currentPath.value = ''
  breadcrumbs.value = [{ name: 'AI-知识库', path: '' }]
  folders.value = []
  files.value = []
  keyword.value = ''
  searchMode.value = false
  searchResults.value = []
  refreshAll()
})

onMounted(refreshAll)
</script>

<style scoped>
.kb-search {
  width: 240px;
}

.kb-upload-input {
  display: none;
}

.kb-meta {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
  font-size: 13px;
  color: var(--text-3);
}

.kb-meta strong {
  color: var(--text-2);
}

.kb-meta__dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--ok, #39d98a);
  box-shadow: 0 0 8px var(--ok, #39d98a);
}

.kb-meta__sep {
  padding: 1px 8px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: var(--surface-2);
  font-size: 11.5px;
  letter-spacing: 0.06em;
}

.kb-layout {
  display: grid;
  grid-template-columns: 260px minmax(0, 1fr);
  gap: 14px;
  align-items: start;
}

.kb-tree-panel {
  padding: 12px;
}

.kb-tree__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}

.kb-tree__head h3 {
  margin: 0;
  color: var(--text-2);
  font-family: var(--mono);
  font-size: 13px;
  letter-spacing: 0.08em;
}

.kb-tree__node {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  font-size: 13px;
}

.kb-tree__icon {
  flex: none;
  color: var(--text-3);
  font-size: 13px;
}

.kb-tree__label {
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.kb-tree-panel :deep(.el-tree) {
  background: transparent;
  color: var(--text-2);
}

.kb-tree-panel :deep(.el-tree-node__content) {
  height: 32px;
  border-radius: var(--radius-sm);
}

.kb-tree-panel :deep(.el-tree-node__content:hover) {
  background: var(--surface-2);
}

.kb-tree-panel :deep(.el-tree-node.is-current > .el-tree-node__content) {
  background: var(--accent-soft);
  color: var(--accent);
}

.kb-tree-panel :deep(.el-tree-node.is-current .kb-tree__icon) {
  color: var(--accent);
}

.kb-main {
  padding: 14px;
  min-width: 0;
}

.kb-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
  min-height: 24px;
}

.kb-toolbar__count {
  flex: none;
  font-size: 11.5px;
  color: var(--text-3);
}

.kb-crumbs {
  min-width: 0;
}

.kb-crumb {
  padding: 0;
  border: none;
  background: transparent;
  color: var(--text-3);
  font-size: 13px;
  cursor: pointer;
  transition: color 0.18s var(--ease);
}

.kb-crumb:hover {
  color: var(--accent);
}

.kb-crumb.is-current {
  color: var(--text-2);
  cursor: default;
}

.kb-search-summary {
  font-size: 13px;
  color: var(--text-2);
}

.kb-name {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  max-width: 100%;
  padding: 0;
  border: none;
  background: transparent;
  color: var(--text-2);
  font-size: 13px;
  text-align: left;
  cursor: pointer;
}

.kb-name:hover .kb-name__text {
  color: var(--accent);
}

.kb-name.is-folder:hover .kb-name__text {
  text-decoration: underline;
}

.kb-name__icon {
  flex: none;
  color: var(--text-3);
  font-size: 14px;
}

.kb-name.is-folder .kb-name__icon {
  color: var(--accent-2, var(--accent));
}

.kb-name__text {
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
  transition: color 0.18s var(--ease);
}

.kb-tag {
  font-size: 11px;
}

.kb-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 48px 16px;
  text-align: center;
  color: var(--text-3);
  font-size: 13px;
}

.kb-empty--table {
  padding: 28px 16px;
}

.kb-empty__icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 42px;
  height: 42px;
  border: 1px dashed var(--line-strong);
  border-radius: var(--radius);
  background: var(--surface-2);
  color: var(--text-3);
}

.kb-empty strong {
  font-family: var(--mono);
  font-size: 12px;
  letter-spacing: 0.18em;
  color: var(--text-2);
}

.kb-preview__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 10px;
  font-size: 11.5px;
  color: var(--text-3);
}

.kb-preview__text {
  margin: 0;
  max-height: 60vh;
  overflow: auto;
  overscroll-behavior: contain;
  padding: 12px 14px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--bg-deep);
  color: var(--text-2);
  font-family: var(--mono);
  font-size: 12.5px;
  line-height: 1.7;
  white-space: pre-wrap;
  word-break: break-word;
}

.kb-preview__fallback {
  padding: 32px 16px;
  text-align: center;
  color: var(--text-3);
  font-size: 13px;
}

.kb-preview__error {
  padding: 24px 16px;
  text-align: center;
  color: var(--danger);
  font-size: 13px;
}

@media (max-width: 900px) {
  .kb-layout {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
