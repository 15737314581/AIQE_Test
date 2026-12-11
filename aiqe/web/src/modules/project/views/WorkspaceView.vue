<script setup>
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import PageHeader from '@/components/PageHeader.vue'
import { useProjectStore } from '../store'
import {
  createFile,
  deleteEntry,
  downloadEntry,
  getFileTree,
  initWorkspace,
  mkdir,
  moveEntry,
  renameEntry,
  uploadFiles
} from '../services/fileService'
import FileContextMenu from '../components/FileContextMenu.vue'
import FileOpDialog from '../components/FileOpDialog.vue'
import MoveDialog from '../components/MoveDialog.vue'
import FileViewer from '../components/preview/FileViewer.vue'

defineOptions({ name: 'Workspace' })

const router = useRouter()
const projectStore = useProjectStore()

const treeRef = ref(null)
const uploadInput = ref(null)
const loading = ref(false)
const initializing = ref(false)
const uploading = ref(false)
const keyword = ref('')
const treeData = ref([])
const presetDirs = ref([])
const selected = ref(null)

// 从操作系统拖拽文件到文件夹上传
const dragActive = ref(false)
const dragOverPath = ref('')

// 右键菜单
const menu = ref({ visible: false, x: 0, y: 0, type: 'file' })
const menuTarget = ref(null)

// 新建 / 重命名弹窗
const opDialog = ref({ visible: false, mode: 'mkdir' })
const opTarget = ref(null)
const opParentPath = ref('')
const opSubmitting = ref(false)

// 移动弹窗
const moveDialog = ref({ visible: false })
const moveTarget = ref(null)
const moveSubmitting = ref(false)

const uploadTargetPath = ref('')

const current = computed(() => projectStore.state.current)

/** 目录下所有子孙节点数（含嵌套目录内的文件） */
function totalNodesIn(node) {
  let total = 0
  const walk = (nodes) => {
    nodes.forEach((item) => {
      total += 1
      walk(item.children ?? [])
    })
  }
  walk(node?.children ?? [])
  return total
}

/** 是否为平台预置的一级目录 */
function isPresetPath(relPath) {
  return presetDirs.value.includes(relPath)
}

/** 递归查找节点 */
function findNode(nodes, relPath) {
  for (const node of nodes) {
    if (node.relPath === relPath) return node
    const match = findNode(node.children ?? [], relPath)
    if (match) return match
  }
  return null
}

/** 切换项目 / 刷新时清空已打开文件，避免残留上一个项目的内容 */
function resetSelection() {
  selected.value = null
  keyword.value = ''
  closeMenu()
}

async function loadTree() {
  if (!current.value) {
    treeData.value = []
    presetDirs.value = []
    return
  }

  loading.value = true
  try {
    const data = await getFileTree(current.value.id)
    treeData.value = data.tree.children
    presetDirs.value = data.presetDirs
  } catch (err) {
    treeData.value = []
    ElMessage.error(err.message || '文件树加载失败')
  } finally {
    loading.value = false
  }
}

/** 展开指定节点所在的所有父级 */
function expandPath(relPath) {
  const parts = relPath.split('/').filter(Boolean)
  let currentPath = ''
  parts.forEach((part) => {
    currentPath = currentPath ? `${currentPath}/${part}` : part
    const node = treeRef.value?.store?.nodesMap?.[currentPath]
    if (node && !node.isLeaf) node.expanded = true
  })
}

/** 树刷新瞬间可能取不到节点，高亮失败不影响功能 */
function setCurrent(relPath) {
  try {
    treeRef.value?.setCurrentKey(relPath)
  } catch {
    // 忽略高亮异常
  }
}

/**
 * 写操作完成后刷新文件树
 * selectPath 存在时恢复选中并同步右侧视图，否则清空
 */
async function refreshAfterChange(selectPath = '') {
  await loadTree()
  if (!selectPath) {
    selected.value = null
    return
  }

  expandPath(selectPath)
  await nextTick()
  const node = findNode(treeData.value, selectPath)
  if (node) {
    selected.value = node
    setCurrent(selectPath)
  } else {
    selected.value = null
  }
}

function handleNodeClick(node) {
  selected.value = node
  closeMenu()
  if (node.type === 'directory') {
    // 目录点击时顺便展开/收起，便于逐层浏览
    const treeNode = treeRef.value?.store?.nodesMap?.[node.relPath]
    if (treeNode) treeNode.expanded = !treeNode.expanded
  }
}

function handleNodeContextMenu(event, data) {
  event.preventDefault()
  selected.value = data
  setCurrent(data.relPath)
  menuTarget.value = data
  menu.value = {
    visible: true,
    x: event.clientX,
    y: event.clientY,
    type: data.type === 'directory' ? 'directory' : 'file'
  }
}

/** 空白区域右键：作用于工作空间根目录 */
function handleBlankContextMenu(event) {
  if (event.target.closest?.('.el-tree-node__content')) return
  event.preventDefault()
  menuTarget.value = null
  menu.value = { visible: true, x: event.clientX, y: event.clientY, type: 'blank' }
}

function closeMenu() {
  menu.value = { ...menu.value, visible: false }
}

/** 节点操作的目标目录：目录取自身，文件取所在目录 */
function targetDirOf(node) {
  if (!node) return ''
  if (node.type === 'directory') return node.relPath
  return node.relPath.split('/').slice(0, -1).join('/')
}

function openOpDialog(mode, target = null, parentPath = '') {
  opDialog.value = { visible: true, mode }
  opTarget.value = target
  opParentPath.value = parentPath
}

function openUpload(target) {
  uploadTargetPath.value = targetDirOf(target)
  uploadInput.value?.click()
}

/** 下载单个文件或目录（目录由后端打包 zip） */
function downloadTarget(target) {
  downloadEntry(current.value.id, target.relPath)
    .then(({ blob, filename }) => {
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = filename || target.name
      document.body.appendChild(link)
      link.click()
      link.remove()
      URL.revokeObjectURL(url)
    })
    .catch((err) => ElMessage.error(err.message || '下载失败'))
}

/** 删除文件或文件夹：二次确认，预置目录由后端拦截 */
async function deleteTarget(target) {
  try {
    await ElMessageBox.confirm(
      `确定删除「${target.name}」？${target.type === 'directory' ? '文件夹内的内容会一并删除，' : ''}该操作不可恢复。`,
      '删除确认',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' }
    )
  } catch {
    return
  }

  try {
    await deleteEntry(current.value.id, target.relPath)
    ElMessage.success('删除成功')
    await refreshAfterChange('')
  } catch (err) {
    ElMessage.error(err.message || '删除失败')
  }
}

/** 文件 / 目录的通用操作，右键菜单与预览区工具栏共用 */
function runEntryCommand(command, target) {
  if (!target) return
  if (command === 'download') {
    downloadTarget(target)
    return
  }
  if (command === 'rename') {
    openOpDialog('rename', target)
    return
  }
  if (command === 'move') {
    moveTarget.value = target
    moveDialog.value = { visible: true }
    return
  }
  if (command === 'delete') {
    deleteTarget(target)
  }
}

/** 预览区工具栏动作 */
function handleViewerAction(action, target) {
  runEntryCommand(action, target)
}

async function handleMenuCommand(command) {
  const target = menuTarget.value
  closeMenu()

  if (command === 'refresh') {
    await refreshAfterChange(selected.value?.relPath ?? '')
    return
  }

  if (command === 'upload') {
    openUpload(target)
    return
  }

  if (command === 'create-file' || command === 'create-folder') {
    openOpDialog(command === 'create-file' ? 'create' : 'mkdir', null, targetDirOf(target))
    return
  }

  if (!target) return

  if (command === 'open') {
    selected.value = target
    setCurrent(target.relPath)
    return
  }

  runEntryCommand(command, target)
}

async function handleOpSubmit({ name, content }) {
  const projectId = current.value?.id
  if (!projectId) return

  opSubmitting.value = true
  try {
    let node
    if (opDialog.value.mode === 'mkdir') {
      node = await mkdir(projectId, { parentPath: opParentPath.value, name })
      ElMessage.success('文件夹已创建')
    } else if (opDialog.value.mode === 'create') {
      node = await createFile(projectId, { parentPath: opParentPath.value, name, content })
      ElMessage.success('文件已创建')
    } else {
      node = await renameEntry(projectId, {
        path: opTarget.value.relPath,
        newName: name
      })
      ElMessage.success('重命名成功')
    }

    opDialog.value = { ...opDialog.value, visible: false }
    await refreshAfterChange(node.relPath)
  } catch (err) {
    ElMessage.error(err.message || '操作失败')
  } finally {
    opSubmitting.value = false
  }
}

async function handleMoveSubmit(targetDir) {
  const projectId = current.value?.id
  if (!projectId || !moveTarget.value) return

  moveSubmitting.value = true
  try {
    const node = await moveEntry(projectId, {
      path: moveTarget.value.relPath,
      targetDir
    })
    ElMessage.success('移动成功')
    moveDialog.value = { visible: false }
    await refreshAfterChange(node.relPath)
  } catch (err) {
    ElMessage.error(err.message || '移动失败')
  } finally {
    moveSubmitting.value = false
  }
}

async function handleUploadChange(event) {
  const files = event.target.files
  if (!files?.length || !current.value) return

  uploading.value = true
  try {
    const nodes = await uploadFiles(current.value.id, uploadTargetPath.value, files)
    ElMessage.success(`已上传 ${nodes.length} 个文件`)
    await refreshAfterChange(nodes[0]?.relPath ?? '')
  } catch (err) {
    ElMessage.error(err.message || '上传失败')
  } finally {
    uploading.value = false
    event.target.value = ''
  }
}

/** 保存成功后同步文件大小等元信息，但不打断编辑器状态 */
async function handleSaved(file) {
  await loadTree()
  const node = findNode(treeData.value, file.relPath)
  if (node) selected.value = node
}

function hasFiles(transfer) {
  if (!transfer?.types) return false
  return Array.from(transfer.types).includes('Files')
}

/** 拖拽悬停：按鼠标下的树节点定位目标目录，空白处即根目录 */
function handleTreeDragEnter(event) {
  if (!hasFiles(event.dataTransfer)) return
  dragActive.value = true
  const nodeEl = event.target?.closest?.('.el-tree-node')
  dragOverPath.value = nodeEl?.getAttribute('data-key') || ''
}

function handleTreeDragOver(event) {
  if (!hasFiles(event.dataTransfer)) return
  event.dataTransfer.dropEffect = 'copy'
  const nodeEl = event.target?.closest?.('.el-tree-node')
  dragOverPath.value = nodeEl?.getAttribute('data-key') || ''
}

function handleTreeDragLeave(event) {
  if (event.relatedTarget && event.currentTarget.contains(event.relatedTarget)) return
  dragActive.value = false
  dragOverPath.value = ''
}

async function handleTreeDrop(event) {
  if (!hasFiles(event.dataTransfer)) return
  const targetPath = dragOverPath.value
  dragActive.value = false
  dragOverPath.value = ''

  const files = Array.from(event.dataTransfer.files || [])
  if (!files.length || !current.value) return

  uploading.value = true
  try {
    const nodes = await uploadFiles(current.value.id, targetPath, files)
    ElMessage.success(`已上传 ${nodes.length} 个文件`)
    await refreshAfterChange(nodes[0]?.relPath ?? '')
  } catch (err) {
    ElMessage.error(err.message || '上传失败')
  } finally {
    uploading.value = false
  }
}

/** 展开 / 折叠全部节点 */
function toggleAll(expanded) {
  const nodes = Object.values(treeRef.value?.store?.nodesMap ?? {})
  nodes.forEach((node) => {
    if (!node.isLeaf) node.expanded = expanded
  })
}

/** 搜索：按名称过滤并自动展开命中路径 */
function filterNode(value, data) {
  if (!value) return true
  return data.name.toLowerCase().includes(value.toLowerCase())
}

/** 补齐预置目录后重新拉取文件树 */
async function handleInitWorkspace() {
  if (!current.value) return

  try {
    await ElMessageBox.confirm(
      '将在当前工作空间中补齐缺失的预置目录，是否继续？',
      '初始化预置目录',
      { type: 'warning', confirmButtonText: '初始化', cancelButtonText: '取消' }
    )
  } catch {
    return
  }

  initializing.value = true
  try {
    await initWorkspace(current.value.id)
    ElMessage.success('预置目录已初始化')
    await loadTree()
  } catch (err) {
    ElMessage.error(err.message || '预置目录初始化失败')
  } finally {
    initializing.value = false
  }
}

watch(keyword, (value) => {
  treeRef.value?.filter(value)
})

// 切换当前项目：关闭已打开文件并重新拉取文件树
watch(
  () => current.value?.id,
  () => {
    resetSelection()
    loadTree()
  },
  { immediate: true }
)

onMounted(async () => {
  if (current.value) return
  try {
    await projectStore.init()
  } catch (err) {
    ElMessage.error(err.message || '项目信息加载失败')
  }
})
</script>

<template>
  <div class="page page--ws">
    <PageHeader
      title="工作空间"
      subtitle="浏览当前项目工作空间，支持新建、上传、下载、重命名、移动与在线编辑。"
      inline-subtitle
    >
      <template v-if="current">
        <span class="fm-head__label">当前项目</span>
        <span class="badge badge--ok">
          <i class="badge__dot"></i>
          {{ current.name }}
        </span>
      </template>
    </PageHeader>

    <template v-if="current">
      <section class="panel">
        <div class="panel__head">
          <div class="fm-head">
            <h3>文件树</h3>
            <span class="ws-panel__meta">右键节点可新建 / 上传 / 下载 / 重命名 / 移动 / 删除</span>
          </div>
          <div class="fm-toolbar">
            <el-input
              v-model="keyword"
              class="fm-search"
              size="small"
              placeholder="搜索文件名..."
              clearable
            >
              <template #prefix>
                <el-icon><Search /></el-icon>
              </template>
            </el-input>
            <el-button
              size="small"
              :loading="loading"
              @click="refreshAfterChange(selected?.relPath ?? '')"
            >
              <el-icon><Refresh /></el-icon>
              刷新
            </el-button>
            <el-button size="small" @click="toggleAll(true)">展开</el-button>
            <el-button size="small" @click="toggleAll(false)">折叠</el-button>
            <el-button size="small" :loading="uploading" @click="openUpload(selected)">
              <el-icon><Upload /></el-icon>
              上传文件
            </el-button>
            <el-button
              size="small"
              type="primary"
              :loading="initializing"
              @click="handleInitWorkspace"
            >
              <el-icon><Plus /></el-icon>
              初始化预置目录
            </el-button>
          </div>
        </div>

        <div class="fm-body">
          <div
            v-loading="loading"
            class="fm-tree"
            :class="{ 'is-drop-target': dragActive }"
            :data-target-path="dragOverPath || '工作空间根目录'"
            @contextmenu="handleBlankContextMenu"
            @dragenter.prevent="handleTreeDragEnter"
            @dragover.prevent="handleTreeDragOver"
            @dragleave.prevent="handleTreeDragLeave"
            @drop.prevent="handleTreeDrop"
          >
            <el-tree
              v-if="treeData.length"
              ref="treeRef"
              :data="treeData"
              node-key="relPath"
              :props="{ label: 'name', children: 'children' }"
              :filter-node-method="filterNode"
              :expand-on-click-node="false"
              highlight-current
              @node-click="handleNodeClick"
              @node-contextmenu="handleNodeContextMenu"
            >
              <template #default="{ data }">
                <span
                  class="fm-node"
                  :class="{ 'fm-node--preset': data.type === 'directory' && isPresetPath(data.relPath) }"
                  :title="data.name"
                >
                  <el-icon class="fm-node__icon" :class="`fm-node__icon--${data.type}`">
                    <Folder v-if="data.type === 'directory'" />
                    <Document v-else />
                  </el-icon>
                  <span class="fm-node__name">{{ data.name }}</span>
                  <span v-if="data.type === 'file' && data.extension" class="fm-node__tag">
                    {{ data.extension }}
                  </span>
                </span>
              </template>
            </el-tree>

            <div v-else-if="!loading" class="empty">
              <span class="empty__icon">
                <el-icon :size="20"><FolderOpened /></el-icon>
              </span>
              <strong>EMPTY WORKSPACE</strong>
              <span>工作空间目录为空，可右键新建或点击「初始化预置目录」。</span>
            </div>
          </div>

          <div class="fm-preview">
            <template v-if="!selected">
              <div class="empty">
                <span class="empty__icon">
                  <el-icon :size="20"><Document /></el-icon>
                </span>
                <span>从左侧选择一个文件或目录</span>
              </div>
            </template>

            <template v-else-if="selected.type === 'directory'">
              <div class="fm-file__head">
                <el-icon :size="18"><FolderOpened /></el-icon>
                <strong class="fm-file__title">{{ selected.name }}</strong>
                <span v-if="isPresetPath(selected.relPath)" class="badge badge--warn">预置</span>
              </div>
              <ul class="kv-list fm-detail">
                <li>
                  <span>类型</span>
                  <b>目录</b>
                </li>
                <li>
                  <span>路径</span>
                  <b class="fm-detail__path">{{ selected.relPath || '工作空间根目录' }}</b>
                </li>
                <li>
                  <span>直接子项数</span>
                  <b>{{ selected.children.length }}</b>
                </li>
                <li>
                  <span>子项总数</span>
                  <b>{{ totalNodesIn(selected) }}</b>
                </li>
              </ul>
            </template>

            <FileViewer
              v-else
              :file="selected"
              :project-id="current.id"
              :preset-dirs="presetDirs"
              @saved="handleSaved"
              @action="handleViewerAction"
            />
          </div>
        </div>
      </section>
    </template>

    <div v-else class="panel">
      <div class="empty">
        <span class="empty__icon">
          <el-icon :size="20"><FolderOpened /></el-icon>
        </span>
        <strong>NO PROJECT</strong>
        <span>尚未选择项目，请先前往项目中心选择或创建项目。</span>
        <el-button type="primary" @click="router.push('/project/center')">前往项目中心</el-button>
      </div>
    </div>

    <input
      ref="uploadInput"
      type="file"
      multiple
      class="fm-hidden-input"
      @change="handleUploadChange"
    />

    <FileContextMenu
      :visible="menu.visible"
      :x="menu.x"
      :y="menu.y"
      :type="menu.type"
      @command="handleMenuCommand"
      @close="closeMenu"
    />

    <FileOpDialog
      v-model:visible="opDialog.visible"
      :mode="opDialog.mode"
      :target="opTarget"
      :parent-path="opParentPath"
      :submitting="opSubmitting"
      @submit="handleOpSubmit"
    />

    <MoveDialog
      v-model:visible="moveDialog.visible"
      :tree="treeData"
      :source="moveTarget"
      :submitting="moveSubmitting"
      @submit="handleMoveSubmit"
    />
  </div>
</template>
