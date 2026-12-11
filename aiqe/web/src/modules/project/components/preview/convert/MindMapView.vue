<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'

/**
 * 思维导图视图：把 convert: mindmap 文档渲染为 XMind 风格的画布
 * - 标题层级构建分支，列表 / 表格行作为叶子节点
 * - 支持平移、滚轮缩放、适应屏幕、节点折叠
 * - 编辑模式：画布内联改名、键盘增删、拖拽调整层级与顺序，保存时还原为 Markdown
 */
const props = defineProps({
  doc: { type: Object, required: true },
  dirty: { type: Boolean, default: false }
})

const emit = defineEmits(['save'])

const editing = ref(false)

const NODE_FONT = '13px -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif'
const MAX_TEXT_WIDTH = 260
const MAX_LINES = 3
const GAP_X = 54
const GAP_Y = 10

/** 各分支配色（按一级分支循环取色） */
const BRANCH_COLORS = [
  '#4ce7ff',
  '#57d9a3',
  '#ffb84d',
  '#a78bfa',
  '#ff7b72',
  '#f0d264',
  '#5ab0ff',
  '#f472b6'
]

/* ---------- 文本测量与换行 ---------- */

let measureCtx = null

function textWidth(text) {
  if (!measureCtx) measureCtx = document.createElement('canvas').getContext('2d')
  measureCtx.font = NODE_FONT
  return measureCtx.measureText(text).width
}

/** 按最大宽度折行，超过行数上限时补省略号 */
function wrapText(raw) {
  const text = String(raw ?? '').trim() || '（空）'
  const lines = []
  let line = ''

  for (const ch of text) {
    if (line && textWidth(line + ch) > MAX_TEXT_WIDTH) {
      lines.push(line)
      line = ch
      if (lines.length === MAX_LINES) break
    } else {
      line += ch
    }
  }

  if (lines.length < MAX_LINES && line) lines.push(line)
  else if (line && lines.length === MAX_LINES) lines[lines.length - 1] = `${lines[MAX_LINES - 1].slice(0, -1)}…`

  const width = Math.max(...lines.map((item) => textWidth(item)), 36)
  return {
    lines,
    width: Math.ceil(width) + 26,
    height: lines.length * 19 + 16
  }
}

/* ---------- Markdown 结构 → 节点树 ---------- */

function buildTree(doc) {
  const root = {
    key: '0',
    title: doc.title || '思维导图',
    level: 1,
    source: { kind: 'title' },
    children: []
  }
  const stack = [{ level: 1, node: root }]

  const attach = (section, sectionIndex) => {
    while (stack.length > 1 && stack[stack.length - 1].level >= section.level) stack.pop()
    const parent = stack[stack.length - 1].node

    const node = {
      key: `${parent.key}/${parent.children.length}`,
      title: section.heading,
      level: section.level,
      source: { kind: 'heading', sectionIndex },
      children: []
    }
    parent.children.push(node)
    stack.push({ level: section.level, node })

    const pushLeaf = (label, source) => {
      const text = String(label ?? '').trim()
      if (!text) return
      node.children.push({
        key: `${node.key}/${node.children.length}`,
        title: text,
        level: section.level + 1,
        source,
        children: []
      })
    }

    if (section.kind === 'list') {
      // 列表项按缩进级别挂成树，父项在下、子项缩进
      const levels = section.itemLevels ?? []
      const itemStack = [{ depth: -1, node }]
      ;(section.items ?? []).forEach((item, index) => {
        const text = String(item ?? '').trim()
        if (!text) return
        const depth = Math.max(0, levels[index] ?? 0)
        while (itemStack.length > 1 && itemStack[itemStack.length - 1].depth >= depth) {
          itemStack.pop()
        }
        const parentNode = itemStack[itemStack.length - 1].node
        const leaf = {
          key: `${parentNode.key}/${parentNode.children.length}`,
          title: text,
          level: section.level + 1 + depth,
          source: { kind: 'item', sectionIndex, index },
          children: []
        }
        parentNode.children.push(leaf)
        itemStack.push({ depth, node: leaf })
      })
    } else if (section.kind === 'table') {
      ;(section.rows ?? []).forEach((row, index) =>
        pushLeaf(
          row.filter((cell) => String(cell).trim()).join(' · '),
          { kind: 'row', sectionIndex, index }
        )
      )
    }
  }

  ;(doc.sections ?? []).forEach(attach)
  return root
}

const tree = computed(() => buildTree(props.doc))

const nodeCount = computed(() => {
  let total = 0
  const walk = (node) => {
    total += 1
    node.children.forEach(walk)
  }
  walk(tree.value)
  return total
})

/* ---------- 折叠 / 视图状态 ---------- */

const collapsed = ref(new Set())
const zoom = ref(1)
const panX = ref(0)
const panY = ref(0)
const panning = ref(false)
const bodyRef = ref(null)

function toggleCollapse(key) {
  const next = new Set(collapsed.value)
  if (next.has(key)) next.delete(key)
  else next.add(key)
  collapsed.value = next
}

/* ---------- 布局计算 ---------- */

const layout = computed(() => {
  const nodes = []
  const links = []
  const trunk = tree.value

  const measure = (node, depth, colorIndex) => {
    const text = wrapText(node.title)
    node._w = text.width
    node._h = text.height
    node._lines = text.lines
    node._depth = depth
    node._color = depth === 0 ? 'var(--accent)' : BRANCH_COLORS[colorIndex % BRANCH_COLORS.length]
    node._hidden = depth > 0 && collapsed.value.has(node.key)
    node._kids = node._hidden ? [] : node.children

    if (!node._kids.length) {
      node._sh = node._h
      return
    }

    let total = 0
    node._kids.forEach((kid, index) => {
      measure(kid, depth + 1, depth === 0 ? index : colorIndex)
      total += kid._sh + (index > 0 ? GAP_Y : 0)
    })
    node._sh = Math.max(node._h, total)
  }

  measure(trunk, 0, 0)

  const place = (node, left, top) => {
    const centerX = left + node._w / 2
    const centerY = top + node._sh / 2

    nodes.push({
      key: node.key,
      title: node.title,
      source: node.source,
      lines: node._lines,
      x: centerX,
      y: centerY,
      w: node._w,
      h: node._h,
      depth: node._depth,
      color: node._color,
      hidden: node._hidden,
      hasChildren: node.children.length > 0,
      childrenCount: node.children.length,
      parentKey: node.key.includes('/') ? node.key.slice(0, node.key.lastIndexOf('/')) : null,
      childKeys: node.children.map((kid) => kid.key)
    })

    if (!node._kids.length) return

    const totalHeight =
      node._kids.reduce((sum, kid) => sum + kid._sh, 0) + GAP_Y * (node._kids.length - 1)
    let cursor = centerY - totalHeight / 2

    node._kids.forEach((kid) => {
      const kidCenterY = cursor + kid._sh / 2
      const kidLeft = left + node._w + GAP_X
      const x1 = left + node._w
      const x2 = kidLeft
      const midX = (x1 + x2) / 2

      links.push({
        key: `${node.key}->${kid.key}`,
        color: kid._color,
        d: `M ${x1} ${centerY} C ${midX} ${centerY}, ${midX} ${kidCenterY}, ${x2} ${kidCenterY}`
      })

      place(kid, kidLeft, cursor)
      cursor += kid._sh + GAP_Y
    })
  }

  place(trunk, 0, 0)

  const bounds = nodes.reduce(
    (acc, node) => ({
      minX: Math.min(acc.minX, node.x - node.w / 2),
      minY: Math.min(acc.minY, node.y - node.h / 2),
      maxX: Math.max(acc.maxX, node.x + node.w / 2),
      maxY: Math.max(acc.maxY, node.y + node.h / 2)
    }),
    { minX: 0, minY: 0, maxX: 0, maxY: 0 }
  )

  return { nodes, links, bounds }
})

/* ---------- 缩放与平移 ---------- */

const SVG_PADDING = 40

function clampZoom(value) {
  return Math.min(2, Math.max(0.05, value))
}

function fit() {
  const body = bodyRef.value
  if (!body) return
  const { minX, minY, maxX, maxY } = layout.value.bounds
  const width = Math.max(maxX - minX, 1)
  const height = Math.max(maxY - minY, 1)
  const scale = clampZoom(
    Math.min((body.clientWidth - SVG_PADDING * 2) / width, (body.clientHeight - SVG_PADDING * 2) / height, 1)
  )
  zoom.value = scale
  panX.value = (body.clientWidth - width * scale) / 2 - minX * scale
  panY.value = (body.clientHeight - height * scale) / 2 - minY * scale
}

function zoomBy(delta) {
  zoom.value = clampZoom(zoom.value + delta)
}

function resetZoom() {
  zoom.value = 1
  fit()
}

/** 初次进入：能整体放下就适配，否则用可读比例并让根节点靠左居中 */
function initialView() {
  const body = bodyRef.value
  if (!body) return
  const { minX, minY, maxX, maxY } = layout.value.bounds
  const width = Math.max(maxX - minX, 1)
  const height = Math.max(maxY - minY, 1)
  const scale = Math.min(
    (body.clientWidth - SVG_PADDING * 2) / width,
    (body.clientHeight - SVG_PADDING * 2) / height,
    1
  )
  if (scale >= 0.45) {
    fit()
    return
  }
  const root = layout.value.nodes.find((node) => node.depth === 0)
  zoom.value = 1
  panX.value = SVG_PADDING
  panY.value = body.clientHeight / 2 - (root?.y ?? 0)
}

function onWheel(event) {
  const body = bodyRef.value
  if (!body) return
  const rect = body.getBoundingClientRect()
  const mx = event.clientX - rect.left
  const my = event.clientY - rect.top
  const localX = (mx - panX.value) / zoom.value
  const localY = (my - panY.value) / zoom.value
  const next = clampZoom(zoom.value * (event.deltaY < 0 ? 1.1 : 1 / 1.1))
  panX.value = mx - localX * next
  panY.value = my - localY * next
  zoom.value = next
}

let panStart = null

function focusCanvas() {
  bodyRef.value?.focus({ preventScroll: true })
}

function onCanvasDown(event) {
  if (event.button !== 0) return
  focusCanvas()
  if (editing.value) selectedKey.value = null
  panning.value = true
  panStart = { x: event.clientX - panX.value, y: event.clientY - panY.value }
  window.addEventListener('mousemove', onCanvasMove)
  window.addEventListener('mouseup', onCanvasUp, { once: true })
}

function onCanvasMove(event) {
  if (!panStart) return
  panX.value = event.clientX - panStart.x
  panY.value = event.clientY - panStart.y
}

function onCanvasUp() {
  panning.value = false
  panStart = null
  window.removeEventListener('mousemove', onCanvasMove)
}

/** 键盘操作后把选中节点带回可视区域 */
function ensureVisible(node) {
  const body = bodyRef.value
  if (!body || !node) return
  const x = panX.value + node.x * zoom.value
  const y = panY.value + node.y * zoom.value
  const margin = 60
  if (x < margin) panX.value += margin - x
  else if (x > body.clientWidth - margin) panX.value -= x - (body.clientWidth - margin)
  if (y < margin) panY.value += margin - y
  else if (y > body.clientHeight - margin) panY.value -= y - (body.clientHeight - margin)
}

/* ---------- 结构操作工具 ---------- */

function sameSource(a, b) {
  return !!a && !!b && a.kind === b.kind && a.sectionIndex === b.sectionIndex && a.index === b.index
}

function sectionsOf() {
  if (!Array.isArray(props.doc.sections)) props.doc.sections = []
  return props.doc.sections
}

function sectionLevel(section) {
  return section?.level || 2
}

/** 子树结束位置（不含）：level 更深的后续章节都归属当前标题 */
function subtreeEnd(index) {
  const sections = sectionsOf()
  const level = sectionLevel(sections[index])
  let end = index + 1
  while (end < sections.length && sectionLevel(sections[end]) > level) end += 1
  return end
}

/** 取列表 / 表格的数据数组 */
function leafList(section, kind) {
  if (!section) return null
  if (kind === 'item') return Array.isArray(section.items) ? section.items : null
  if (kind === 'row') return Array.isArray(section.rows) ? section.rows : null
  return null
}

/** 列表项缩进级别，缺失时按 0 补齐，保持与 items 等长 */
function itemLevels(section) {
  if (!Array.isArray(section.itemLevels)) section.itemLevels = []
  const total = section.items?.length ?? 0
  while (section.itemLevels.length < total) section.itemLevels.push(0)
  if (section.itemLevels.length > total) section.itemLevels.length = total
  return section.itemLevels
}

/** 列表项子树结束位置（不含）：后续缩进更深的条目都归属当前项 */
function itemSubtreeEnd(section, index) {
  const levels = itemLevels(section)
  const depth = levels[index] ?? 0
  let end = index + 1
  while (end < (section.items?.length ?? 0) && (levels[end] ?? 0) > depth) end += 1
  return end
}

/** 按来源删除节点（标题连同子树、列表项连同子项） */
function removeSource(source) {
  if (!source || source.kind === 'title') return
  const sections = sectionsOf()
  const section = sections[source.sectionIndex]
  if (!section) return
  if (source.kind === 'heading') {
    const end = subtreeEnd(source.sectionIndex)
    sections.splice(source.sectionIndex, end - source.sectionIndex)
  } else if (source.kind === 'item') {
    const end = itemSubtreeEnd(section, source.index)
    section.items?.splice(source.index, end - source.index)
    section.itemLevels?.splice(source.index, end - source.index)
  } else if (source.kind === 'row') {
    section.rows?.splice(source.index, 1)
  }
}

/* ---------- 节点选中 / 内联改名 ---------- */

const EDIT_MAX = 120
const NEW_TITLE = '新节点'
const editTarget = ref(null)
const editValue = ref('')
const editorRef = ref(null)
const selectedKey = ref(null)
/** 标记当前编辑的是刚新建的节点，Esc 取消时一并撤销 */
const editIsNew = ref(false)
/** 结构被临时改动（如叶子升级为标题）时的回滚函数，Esc 取消时执行 */
const editUndo = ref(null)

const selectedNode = computed(
  () => layout.value.nodes.find((node) => node.key === selectedKey.value) || null
)

/** 正在编辑的节点，用于摆放内联输入框 */
const editingNode = computed(
  () => layout.value.nodes.find((node) => sameSource(node.source, editTarget.value)) || null
)

/** 内联编辑框跟随节点位置、尺寸与缩放，宽度随输入内容增长 */
const editorStyle = computed(() => {
  const node = editingNode.value
  if (!node) return { display: 'none' }
  const typed = textWidth(editValue.value || '')
  const width = Math.min(420, Math.max(node.w, 140, typed + 34))
  return {
    left: `${panX.value + (node.x - width / 2) * zoom.value}px`,
    top: `${panY.value + (node.y - node.h / 2) * zoom.value}px`,
    width: `${width * zoom.value}px`,
    height: `${Math.max(node.h, 30) * zoom.value}px`,
    fontSize: `${13 * zoom.value}px`
  }
})

function startEdit(target, value, isNew = false, undo = null) {
  editTarget.value = { ...target }
  editValue.value = value
  editIsNew.value = isNew
  editUndo.value = undo
  nextTick(() => {
    editorRef.value?.focus()
    editorRef.value?.select()
  })
}

function cancelEdit(options = {}) {
  const target = editTarget.value
  const wasNew = editIsNew.value
  const undo = editUndo.value
  editTarget.value = null
  editValue.value = ''
  editIsNew.value = false
  editUndo.value = null
  if (options.discardNew) {
    if (wasNew && target) removeSource(target)
    undo?.()
  }
}

/** 单击选中；双击改名 */
function selectNode(node) {
  if (!editing.value) return
  selectedKey.value = node.key
  focusCanvas()
}

function editNode(node) {
  if (!editing.value || sameSource(node.source, editTarget.value)) return
  selectedKey.value = node.key
  startEdit(node.source, node.title)
}

/** 结构变化后，按键值不可靠，按 source 重新定位选中 */
function selectSource(source) {
  nextTick(() => {
    const node = layout.value.nodes.find((item) => sameSource(item.source, source))
    if (!node) {
      selectedKey.value = null
      return
    }
    selectedKey.value = node.key
    ensureVisible(node)
  })
}

/** 提交改名：表格行按「·」拆分回各列 */
function commitEdit() {
  const target = editTarget.value
  const value = editValue.value.trim()
  if (!target) return
  cancelEdit()
  if (!value) return

  const sections = sectionsOf()
  const section = target.kind === 'title' ? null : sections[target.sectionIndex]
  if (target.kind === 'title') {
    props.doc.title = value
  } else if (!section) {
    return
  } else if (target.kind === 'heading') {
    section.heading = value
  } else if (target.kind === 'item') {
    if (section.items?.[target.index] !== undefined) section.items[target.index] = value
  } else if (target.kind === 'row') {
    const row = section.rows?.[target.index]
    if (!row) return
    const cells = value.split('·').map((cell) => cell.trim())
    // 保持列数不变：不足补空，多出的内容并入最后一列
    const next = row.map((_, index) => cells[index] ?? '')
    if (cells.length > row.length) next[row.length - 1] = cells.slice(row.length - 1).join(' · ')
    section.rows[target.index] = next
  }
}

/** 编辑框回车提交，中文组合输入期间不拦截 */
function onEditorKeydown(event) {
  if (event.isComposing) return
  if (event.key === 'Enter') {
    event.preventDefault()
    commitEdit()
  } else if (event.key === 'Escape') {
    event.preventDefault()
    cancelEdit({ discardNew: true })
    selectedKey.value = null
  }
}

/* ---------- 新增 / 删除节点 ---------- */

/** 表格行升级为子标题（表格不支持嵌套行），返回新节点定位与回滚函数 */
function promoteRow(source) {
  const sections = sectionsOf()
  const section = sections[source.sectionIndex]
  const rows = section?.rows
  if (!section || !Array.isArray(rows) || rows[source.index] === undefined) return null

  const heading = rows[source.index].filter((cell) => String(cell).trim()).join(' · ').trim()
  if (!heading) return null

  const backup = JSON.parse(JSON.stringify(sections))
  const level = Math.min(6, sectionLevel(section) + 1)
  const insertAt = subtreeEnd(source.sectionIndex)
  rows.splice(source.index, 1)
  sections.splice(insertAt, 0, { heading, level, raw: '', kind: 'list', items: [NEW_TITLE] })

  return {
    target: { kind: 'item', sectionIndex: insertAt, index: 0 },
    undo: () => {
      const live = sectionsOf()
      live.splice(0, live.length, ...JSON.parse(JSON.stringify(backup)))
    }
  }
}

/** 新增子节点：标题 → 子章节；列表项 → 下一条缩进子项；表格行 → 先升级为子标题 */
function addChild(node) {
  const source = node.source
  if (source.kind === 'title') {
    addRootNode()
    return
  }
  const sections = sectionsOf()
  const section = sections[source.sectionIndex]
  if (!section) return

  if (source.kind === 'heading') {
    const level = Math.min(sectionLevel(section) + 1, 6)
    const insertAt = subtreeEnd(source.sectionIndex)
    sections.splice(insertAt, 0, { heading: NEW_TITLE, level, raw: '', kind: 'none' })
    const target = { kind: 'heading', sectionIndex: insertAt }
    selectSource(target)
    startEdit(target, NEW_TITLE, true)
    return
  }

  if (source.kind === 'item') {
    if (!Array.isArray(section.items)) return
    const levels = itemLevels(section)
    const insertAt = itemSubtreeEnd(section, source.index)
    section.items.splice(insertAt, 0, NEW_TITLE)
    levels.splice(insertAt, 0, (levels[source.index] ?? 0) + 1)
    const target = { kind: 'item', sectionIndex: source.sectionIndex, index: insertAt }
    selectSource(target)
    startEdit(target, NEW_TITLE, true)
    return
  }

  const promoted = promoteRow(source)
  if (!promoted) return
  selectSource(promoted.target)
  startEdit(promoted.target, NEW_TITLE, true, promoted.undo)
}

/** 新增同级节点：标题插入同层级章节，列表项 / 表格行插入同层级的一条 */
function addSibling(node) {
  const source = node.source
  if (source.kind === 'title') return
  const sections = sectionsOf()
  const section = sections[source.sectionIndex]
  if (!section) return

  if (source.kind === 'heading') {
    const insertAt = subtreeEnd(source.sectionIndex)
    sections.splice(insertAt, 0, {
      heading: NEW_TITLE,
      level: sectionLevel(section),
      raw: '',
      kind: 'none'
    })
    const target = { kind: 'heading', sectionIndex: insertAt }
    selectSource(target)
    startEdit(target, NEW_TITLE, true)
    return
  }

  if (source.kind === 'item') {
    if (!Array.isArray(section.items)) return
    const levels = itemLevels(section)
    const insertAt = itemSubtreeEnd(section, source.index)
    section.items.splice(insertAt, 0, NEW_TITLE)
    levels.splice(insertAt, 0, levels[source.index] ?? 0)
    const target = { kind: 'item', sectionIndex: source.sectionIndex, index: insertAt }
    selectSource(target)
    startEdit(target, NEW_TITLE, true)
    return
  }

  if (source.kind === 'row') {
    if (!Array.isArray(section.rows)) return
    const base = section.rows[source.index] || section.headers || []
    const next = base.map((_, index) => (index === 0 ? NEW_TITLE : ''))
    section.rows.splice(source.index + 1, 0, next)
    const target = { kind: 'row', sectionIndex: source.sectionIndex, index: source.index + 1 }
    selectSource(target)
    startEdit(target, NEW_TITLE, true)
  }
}

/** 删除节点：标题连同其子章节一起删除，根节点不可删 */
function removeNode(node) {
  const source = node.source
  if (source.kind === 'title') return
  removeSource(source)
  if (sameSource(editTarget.value, source)) cancelEdit()
  selectedKey.value = null
}

/** 新建根节点：追加一个 ## 章节并直接进入内联编辑 */
function addRootNode() {
  const sections = sectionsOf()
  sections.push({ heading: NEW_TITLE, level: 2, raw: '', kind: 'none' })
  const target = { kind: 'heading', sectionIndex: sections.length - 1 }
  nextTick(() => {
    selectSource(target)
    startEdit(target, NEW_TITLE, true)
  })
}

/* ---------- 拖拽调整层级与顺序 ---------- */

const dragKey = ref(null)
const dropHint = ref(null)
let dragStart = null

/** 计算命中节点与放置方式：上 30% 之前、下 30% 之后、中间作为子节点 */
function hitTest(event) {
  const body = bodyRef.value
  if (!body) return null
  const rect = body.getBoundingClientRect()
  const mx = (event.clientX - rect.left - panX.value) / zoom.value
  const my = (event.clientY - rect.top - panY.value) / zoom.value
  const nodes = layout.value.nodes

  for (let i = nodes.length - 1; i >= 0; i -= 1) {
    const node = nodes[i]
    if (
      mx >= node.x - node.w / 2 &&
      mx <= node.x + node.w / 2 &&
      my >= node.y - node.h / 2 &&
      my <= node.y + node.h / 2
    ) {
      const ratio = (my - (node.y - node.h / 2)) / node.h
      const mode = ratio < 0.3 ? 'before' : ratio > 0.7 ? 'after' : 'child'
      return { key: node.key, source: node.source, mode, node }
    }
  }
  return null
}

/** 是否允许放置：标题不能拖走，也不能拖进自己的子树 */
function canDrop(source, target) {
  if (!target || sameSource(source, target.source)) return false
  if (source.kind === 'title') return false
  const sections = sectionsOf()

  if (source.kind === 'heading') {
    if (!sections[source.sectionIndex]) return false
    const end = subtreeEnd(source.sectionIndex)
    if (target.source.kind === 'title') return target.mode === 'child'
    if (target.source.kind !== 'heading') return false
    const targetIndex = target.source.sectionIndex
    return targetIndex < source.sectionIndex || targetIndex >= end
  }

  // 叶子节点：只能在同一章节内换序，或追加到支持同类内容的标题下
  if (source.kind === 'item') {
    // 带子项的列表项拖拽会拆散子项，暂不支持
    const section = sections[source.sectionIndex]
    if (section && itemSubtreeEnd(section, source.index) > source.index + 1) return false
  }
  if (target.source.kind === 'heading') {
    if (target.mode !== 'child') return false
    return !!leafList(sections[target.source.sectionIndex], source.kind)
  }
  if (target.source.kind !== source.kind) return false
  if (target.source.sectionIndex !== source.sectionIndex) return false
  return true
}

function reorderLeaf(list, from, to, mode) {
  if (from === to) return
  const moved = list.splice(from, 1)[0]
  let at = to + (mode === 'after' ? 1 : 0)
  if (from < at) at -= 1
  at = Math.max(0, Math.min(at, list.length))
  list.splice(at, 0, moved)
}

/** 列表项换序：缩进级别跟着一起搬，避免拖拽后层级错乱 */
function reorderItem(section, from, to, mode) {
  if (from === to) return
  const levels = itemLevels(section)
  const movedItem = section.items.splice(from, 1)[0]
  const movedLevel = levels.splice(from, 1)[0] ?? 0
  let at = to + (mode === 'after' ? 1 : 0)
  if (from < at) at -= 1
  at = Math.max(0, Math.min(at, section.items.length))
  section.items.splice(at, 0, movedItem)
  levels.splice(at, 0, movedLevel)
}

/** 移动叶子节点：同章节换序，或追加到目标标题的列表 / 表格末尾 */
function moveLeaf(source, target) {
  const sections = sectionsOf()
  const fromSection = sections[source.sectionIndex]
  const fromList = leafList(fromSection, source.kind)
  if (!fromList) return

  if (target.source.kind === source.kind) {
    const mode = target.mode === 'after' ? 'after' : 'before'
    if (source.kind === 'item') reorderItem(fromSection, source.index, target.source.index, mode)
    else reorderLeaf(fromList, source.index, target.source.index, mode)
    return
  }

  const toSection = sections[target.source.sectionIndex]
  const toList = leafList(toSection, source.kind)
  if (!toList) return
  if (source.kind === 'item') {
    const fromLevels = itemLevels(fromSection)
    const toLevels = itemLevels(toSection)
    const [moved] = fromList.splice(source.index, 1)
    fromLevels.splice(source.index, 1)
    toList.push(String(moved ?? ''))
    toLevels.push(0)
    return
  }
  const [moved] = fromList.splice(source.index, 1)
  const width = toSection.headers?.length || (Array.isArray(moved) ? moved.length : 1)
  const first = Array.isArray(moved) ? String(moved[0] ?? '') : String(moved ?? '')
  toList.push(Array.from({ length: width }, (_, index) => (index === 0 ? first : '')))
}

/** 移动标题块：整段子树一起搬，层级按目标重新计算 */
function moveHeading(source, target) {
  const sections = sectionsOf()
  const from = source.sectionIndex
  let insertAt
  let level

  if (target.source.kind === 'title') {
    insertAt = sections.length
    level = 2
  } else {
    const targetIndex = target.source.sectionIndex
    const targetSection = sections[targetIndex]
    if (!targetSection) return
    if (target.mode === 'child') {
      insertAt = subtreeEnd(targetIndex)
      level = Math.min(6, sectionLevel(targetSection) + 1)
    } else {
      insertAt = target.mode === 'before' ? targetIndex : subtreeEnd(targetIndex)
      level = sectionLevel(targetSection)
    }
  }

  const end = subtreeEnd(from)
  const block = sections.splice(from, end - from)
  let at = insertAt > from ? insertAt - block.length : insertAt
  at = Math.max(0, Math.min(at, sections.length))

  const delta = level - sectionLevel(block[0])
  const moved = block.map((section) => ({
    ...section,
    level: Math.max(2, Math.min(6, sectionLevel(section) + delta))
  }))
  sections.splice(at, 0, ...moved)
}

function onNodeDown(event, node) {
  if (!editing.value) return
  if (event.button !== 0) return
  event.stopPropagation()
  focusCanvas()
  selectedKey.value = node.key
  dragStart = { node, x: event.clientX, y: event.clientY, moved: false }
  window.addEventListener('mousemove', onNodeDrag)
  window.addEventListener('mouseup', onNodeDrop, { once: true })
}

function onNodeDrag(event) {
  if (!dragStart) return
  if (!dragStart.moved) {
    if (Math.hypot(event.clientX - dragStart.x, event.clientY - dragStart.y) < 5) return
    dragStart.moved = true
    dragKey.value = dragStart.node.key
  }
  const hit = hitTest(event)
  dropHint.value = hit && canDrop(dragStart.node.source, hit) ? hit : null
}

function onNodeDrop() {
  window.removeEventListener('mousemove', onNodeDrag)
  const start = dragStart
  const hint = dropHint.value
  dragStart = null
  dragKey.value = null
  dropHint.value = null

  if (!start?.moved || !hint) return
  if (start.node.source.kind === 'heading') moveHeading(start.node.source, hint)
  else moveLeaf(start.node.source, hint)
  selectedKey.value = null
}

/* ---------- 键盘操作 ---------- */

function navigate(direction) {
  const nodes = layout.value.nodes
  if (!nodes.length) return
  const map = new Map(nodes.map((node) => [node.key, node]))
  const current = selectedNode.value || nodes[0]
  let next = null

  if (direction === 'parent') {
    next = current.parentKey ? map.get(current.parentKey) : null
  } else if (direction === 'child') {
    const childKey = current.childKeys.find((key) => map.has(key))
    next = childKey ? map.get(childKey) : null
  } else {
    const siblings = current.parentKey ? map.get(current.parentKey)?.childKeys ?? [] : [current.key]
    const index = siblings.indexOf(current.key)
    const targetIndex = direction === 'prev' ? index - 1 : index + 1
    if (targetIndex >= 0 && targetIndex < siblings.length) next = map.get(siblings[targetIndex])
  }

  if (!next) return
  selectedKey.value = next.key
  ensureVisible(next)
}

function onKeydown(event) {
  if (!editing.value || editTarget.value) return
  const node = selectedNode.value

  if (event.key === 'Escape') {
    selectedKey.value = null
    return
  }
  if (!node) return

  if (event.key === 'Tab') {
    event.preventDefault()
    addChild(node)
  } else if (event.key === 'Enter') {
    event.preventDefault()
    addSibling(node)
  } else if (event.key === 'Delete' || event.key === 'Backspace') {
    event.preventDefault()
    removeNode(node)
  } else if (event.key === 'F2') {
    event.preventDefault()
    editNode(node)
  } else if (event.key === 'ArrowUp') {
    event.preventDefault()
    navigate('prev')
  } else if (event.key === 'ArrowDown') {
    event.preventDefault()
    navigate('next')
  } else if (event.key === 'ArrowLeft') {
    event.preventDefault()
    navigate('parent')
  } else if (event.key === 'ArrowRight') {
    event.preventDefault()
    navigate('child')
  }
}

function toggleEdit() {
  editing.value = !editing.value
  if (!editing.value) {
    cancelEdit()
    selectedKey.value = null
    dragKey.value = null
    dropHint.value = null
  }
  nextTick(() => {
    if (editing.value) focusCanvas()
    else fit()
  })
}

onMounted(() => {
  requestAnimationFrame(initialView)
})

onBeforeUnmount(() => {
  window.removeEventListener('mousemove', onCanvasMove)
  window.removeEventListener('mousemove', onNodeDrag)
})
</script>

<template>
  <div class="fm-convert">
    <header class="fm-convert__head">
      <h3>{{ doc.title || '思维导图' }}</h3>
      <span class="badge">convert: mindmap</span>
      <div class="fm-mm-tools">
        <span class="fm-mm-tools__stat">节点 {{ nodeCount }} 个</span>
        <el-button-group>
          <el-button size="small" title="缩小" @click="zoomBy(-0.12)">−</el-button>
          <el-button size="small" title="重置并适应屏幕" @click="resetZoom">
            {{ Math.round(zoom * 100) }}%
          </el-button>
          <el-button size="small" title="放大" @click="zoomBy(0.12)">+</el-button>
          <el-button size="small" title="适应屏幕" @click="fit">适应</el-button>
        </el-button-group>
        <el-button v-if="editing" size="small" @click="addRootNode">+ 新建根节点</el-button>
        <el-button size="small" :type="editing ? 'warning' : 'primary'" plain @click="toggleEdit">
          {{ editing ? '完成编辑' : '编辑' }}
        </el-button>
        <el-button v-if="editing" size="small" type="primary" :disabled="!dirty" @click="emit('save')">
          保存
        </el-button>
      </div>
    </header>

    <div
      ref="bodyRef"
      class="fm-mindmap"
      :class="{ 'is-panning': panning, 'is-editing': editing, 'is-dragging': !!dragKey }"
      tabindex="0"
      @mousedown="onCanvasDown"
      @wheel.prevent="onWheel"
      @dblclick="fit"
      @keydown="onKeydown"
    >
      <svg class="fm-mindmap__svg">
        <g :transform="`translate(${panX}, ${panY}) scale(${zoom})`">
          <path
            v-for="link in layout.links"
            :key="link.key"
            class="fm-mm-link"
            :d="link.d"
            :stroke="link.color"
          />

          <g
            v-for="node in layout.nodes"
            :key="node.key"
            class="fm-mm-node"
            :class="{
              'fm-mm-node--root': node.depth === 0,
              'fm-mm-node--branch': node.depth === 1,
              'fm-mm-node--leaf': node.depth > 1,
              'fm-mm-node--selected': node.key === selectedKey,
              'fm-mm-node--editing': sameSource(node.source, editTarget),
              'is-dragging': node.key === dragKey
            }"
            :transform="`translate(${node.x}, ${node.y})`"
            @mousedown="onNodeDown($event, node)"
            @click.stop="selectNode(node)"
            @dblclick.stop="editNode(node)"
          >
            <title>{{ node.title }}</title>

            <rect
              class="fm-mm-node__box"
              :x="-node.w / 2"
              :y="-node.h / 2"
              :width="node.w"
              :height="node.h"
              :rx="node.depth === 0 ? 10 : 7"
              :style="{ stroke: node.color }"
            />

            <circle
              v-if="node.depth > 0"
              class="fm-mm-node__dot"
              :cx="-node.w / 2 - 4"
              r="2.5"
              :fill="node.color"
            />

            <text
              v-for="(line, index) in node.lines"
              :key="index"
              class="fm-mm-node__text"
              :y="(index - (node.lines.length - 1) / 2) * 19"
              text-anchor="middle"
            >{{ line }}</text>

            <g
              v-if="node.hasChildren && node.depth > 0"
              class="fm-mm-toggle"
              :transform="`translate(${node.w / 2 + 11}, 0)`"
              @mousedown.stop
              @click.stop="toggleCollapse(node.key)"
            >
              <circle r="8" />
              <path :d="node.hidden ? 'M -3.5 0 L 3.5 0 M 0 -3.5 L 0 3.5' : 'M -3.5 0 L 3.5 0'" />
            </g>

            <!-- 编辑态：节点右端的新增子节点按钮，选中时常显 -->
            <g
              v-if="editing"
              class="fm-mm-add"
              :class="{ 'is-active': node.key === selectedKey }"
              :transform="`translate(${node.w / 2 + (node.hasChildren && node.depth > 0 ? 30 : 11)}, 0)`"
              @mousedown.stop
              @click.stop="addChild(node)"
            >
              <title>新增子节点（Tab）</title>
              <circle r="8" />
              <path d="M -3.5 0 L 3.5 0 M 0 -3.5 L 0 3.5" />
            </g>

            <text
              v-if="node.hidden && node.childrenCount"
              class="fm-mm-node__count"
              :x="node.w / 2 + 24"
              y="4"
            >+{{ node.childrenCount }}</text>

            <!-- 编辑态：悬停节点左侧出现新增 / 删除 -->
            <g
              v-if="editing"
              class="fm-mm-acts"
              :transform="`translate(${-node.w / 2 - 13}, 0)`"
              @mousedown.stop
            >
              <g class="fm-mm-act" @click.stop="addChild(node)">
                <title>新增节点</title>
                <circle r="8" />
                <path d="M -3.5 0 L 3.5 0 M 0 -3.5 L 0 3.5" />
              </g>
              <g
                v-if="node.depth > 0"
                class="fm-mm-act fm-mm-act--danger"
                transform="translate(0, 19)"
                @click.stop="removeNode(node)"
              >
                <title>删除节点</title>
                <circle r="8" />
                <path d="M -3.5 0 L 3.5 0" />
              </g>
            </g>

            <!-- 拖拽时的放置提示 -->
            <g v-if="dropHint && dropHint.key === node.key" class="fm-mm-drop">
              <line
                v-if="dropHint.mode !== 'child'"
                :x1="-node.w / 2 - 8"
                :x2="node.w / 2 + 8"
                :y1="dropHint.mode === 'before' ? -node.h / 2 - 7 : node.h / 2 + 7"
                :y2="dropHint.mode === 'before' ? -node.h / 2 - 7 : node.h / 2 + 7"
              />
              <rect
                v-else
                :x="-node.w / 2 - 5"
                :y="-node.h / 2 - 5"
                :width="node.w + 10"
                :height="node.h + 10"
                rx="9"
              />
            </g>
          </g>
        </g>
      </svg>

      <!-- 编辑态：直接覆盖在节点上的内联输入框 -->
      <textarea
        v-if="editingNode"
        ref="editorRef"
        v-model="editValue"
        class="fm-mm-editor"
        :style="editorStyle"
        :maxlength="EDIT_MAX"
        spellcheck="false"
        rows="1"
        @mousedown.stop
        @keydown.stop="onEditorKeydown"
        @blur="commitEdit"
      />

      <p class="fm-mm-hint">
        {{
          editing
            ? '单击选中 · 双击改名 · Tab 子节点 · Enter 同级 · Delete 删除 · 拖拽节点可调整层级与顺序'
            : '拖动空白平移 · 滚轮缩放 · 双击适应屏幕'
        }}
      </p>
    </div>
  </div>
</template>
