/**
 * convert 专属视图的 Markdown 解析与还原
 *
 * 约定（见《渲染规范-AIQE 平台・文档生成提示词.md》）：
 * - 文件头部 YAML frontmatter 中的 convert 决定渲染类型
 * - 文档标题用 #，章节用 ##，用例小节用 ###
 * - 章节内容只支持表格 / 列表 / 代码块 / 纯文本
 *
 * 解析后的结构可直接编辑，保存时由 stringifyDocument 转回 Markdown。
 */

export const CONVERT_TYPES = ['apidoc', 'apitest', 'uitest', 'mindmap']

/** 拆分 frontmatter 与正文 */
export function parseFrontmatter(content) {
  const text = content ?? ''
  const match = /^---\r?\n([\s\S]*?)\r?\n---\r?\n?/.exec(text)
  if (!match) return { meta: {}, body: text }

  const meta = {}
  match[1].split(/\r?\n/).forEach((line) => {
    const index = line.indexOf(':')
    if (index === -1) return
    const key = line.slice(0, index).trim()
    const value = line.slice(index + 1).trim()
    if (key) meta[key] = value
  })
  return { meta, body: text.slice(match[0].length) }
}

/** 读取 frontmatter 中的 convert 类型，缺失或非法返回 null */
export function parseConvert(content) {
  const value = (parseFrontmatter(content).meta.convert ?? '').trim()
  return CONVERT_TYPES.includes(value) ? value : null
}

function splitCells(line) {
  return line
    .trim()
    .replace(/^\|/, '')
    .replace(/\|$/, '')
    .split('|')
    .map((cell) => cell.trim())
}

function isSeparatorRow(cells) {
  return cells.length > 0 && cells.every((cell) => /^:?-{2,}:?$/.test(cell))
}

/** 解析单个章节正文：表格 / 代码块 / 列表 / 纯文本 */
function parseBlock(raw) {
  const text = raw.trim()
  if (!text) return { kind: 'none', raw: '' }

  if (text.startsWith('```')) {
    const lines = text.split('\n')
    const language = lines[0].replace(/^```/, '').trim()
    const end = lines[lines.length - 1].trim() === '```' ? lines.length - 1 : lines.length
    return {
      kind: 'code',
      raw: text,
      language,
      code: lines.slice(1, end).join('\n')
    }
  }

  const lines = text.split('\n').filter((line) => line.trim())
  if (lines[0]?.trim().startsWith('|')) {
    const rows = lines.map(splitCells).filter((cells) => !isSeparatorRow(cells))
    return {
      kind: 'table',
      raw: text,
      headers: rows[0] ?? [],
      rows: rows.slice(1)
    }
  }

  const bullet = /^(\s*)([-*+]|\d+[.)])\s+(.*)$/
  if (lines.every((line) => bullet.test(line))) {
    const parsed = lines.map((line) => bullet.exec(line))
    const indents = parsed.map((match) => match[1].replace(/\t/g, '  ').length)
    const unit = Math.min(...indents.filter((value) => value > 0), 2)
    return {
      kind: 'list',
      raw: text,
      ordered: /^\s*\d+[.)]/.test(lines[0]),
      items: parsed.map((match) => match[3]),
      // 缩进层级：用于恢复子项（0 为顶层）
      itemLevels: indents.map((value) => Math.round(value / unit))
    }
  }

  return { kind: 'text', raw: text }
}

/** 解析整篇文档为可编辑结构 */
export function parseDocument(content) {
  const { meta, body } = parseFrontmatter(content)
  const lines = body.split(/\r?\n/)

  let title = ''
  let preamble = ''
  let current = null
  let buffer = []
  let inFence = false
  const sections = []

  const flush = () => {
    if (!current) return
    Object.assign(current, parseBlock(buffer.join('\n')))
    sections.push(current)
    current = null
    buffer = []
  }

  lines.forEach((line) => {
    if (line.trim().startsWith('```')) inFence = !inFence

    const heading = /^(#{1,6})\s+(.*)$/.exec(line)
    if (heading && !inFence) {
      const level = heading[1].length
      if (level === 1 && !title) {
        title = heading[2].trim()
        return
      }
      if (level >= 2) {
        flush()
        current = { heading: heading[2].trim(), level, raw: '', kind: 'none' }
        return
      }
    }

    if (current) buffer.push(line)
    else preamble = preamble ? `${preamble}\n${line}` : line
  })
  flush()

  return { meta, title, preamble: preamble.trim(), sections }
}

function stringifySection(section) {
  if (section.kind === 'table' && section.headers?.length) {
    const header = `| ${section.headers.join(' | ')} |`
    const divider = `| ${section.headers.map(() => '---').join(' | ')} |`
    const rows = (section.rows ?? [])
      .filter((row) => row.some((cell) => String(cell).trim()))
      .map((row) => `| ${section.headers.map((_, index) => row[index] ?? '').join(' | ')} |`)
    return [header, divider, ...rows]
  }
  if (section.kind === 'code') {
    return [`\`\`\`${section.language ?? ''}`, section.code ?? '', '```']
  }
  if (section.kind === 'list') {
    const levels = section.itemLevels ?? []
    const rows = (section.items ?? [])
      .map((item, index) => ({ text: String(item).trim(), level: levels[index] ?? 0 }))
      .filter((row) => row.text)
    return rows.map((row, index) => {
      const indent = '  '.repeat(Math.max(0, row.level))
      return `${indent}${section.ordered ? `${index + 1}.` : '-'} ${row.text}`
    })
  }
  return section.raw ? section.raw.split('\n') : []
}

/** 结构 → Markdown 文本（保留 frontmatter 与标题） */
export function stringifyDocument(doc) {
  const lines = []
  const metaEntries = Object.entries(doc.meta ?? {}).filter(([, value]) => String(value).trim())
  if (metaEntries.length) {
    lines.push('---', ...metaEntries.map(([key, value]) => `${key}: ${value}`), '---')
  }
  if (doc.title) lines.push(`# ${doc.title}`)
  if (doc.preamble) lines.push('', doc.preamble)

  doc.sections.forEach((section) => {
    lines.push('', `${'#'.repeat(section.level || 2)} ${section.heading}`)
    lines.push(...stringifySection(section))
  })

  return `${lines.join('\n').trimEnd()}\n`
}

/** 按 ## 分组为用例列表（apitest / uitest 使用） */
export function groupCases(sections) {
  const cases = []
  sections.forEach((section) => {
    if (section.level <= 2) {
      cases.push({ title: section.heading, sections: [] })
    } else if (cases.length) {
      cases[cases.length - 1].sections.push(section)
    }
  })
  return cases
}

/** 读取用例「用例信息」表格中的字段，例如 用例编号 / 优先级 / 平台 */
export function caseInfoValue(caseItem, name) {
  const section = (caseItem?.sections || []).find(
    (item) => item.heading?.includes('用例信息') && item.kind === 'table'
  )
  const row = (section?.rows || []).find((item) => String(item[0] ?? '').trim() === name)
  return row ? String(row[1] ?? '').trim() : ''
}

/** 读取用例指定标题下的列表项，例如 测试步骤 / 预期结果 */
export function caseList(caseItem, headingKeyword) {
  const section = (caseItem?.sections || []).find(
    (item) => item.heading?.includes(headingKeyword) && item.kind === 'list'
  )
  return (section?.items || []).map((item) => String(item).trim()).filter(Boolean)
}

/** 指定标题表格中某个字段的值，例如「请求信息」的 请求URL / 请求方法 */
function caseTableField(caseItem, heading, name) {
  const section = (caseItem?.sections || []).find(
    (item) => item.heading?.includes(heading) && item.kind === 'table'
  )
  const row = (section?.rows || []).find((item) => String(item[0] ?? '').trim() === name)
  return row ? String(row[1] ?? '').trim() : ''
}

/** 指定标题表格 → 参数行（参数名 / 值 / 说明），跳过完全空行 */
function caseTableParams(caseItem, heading) {
  const section = (caseItem?.sections || []).find(
    (item) => item.heading?.includes(heading) && item.kind === 'table'
  )
  return (section?.rows || [])
    .map((row) => ({
      name: String(row[0] ?? '').trim(),
      value: String(row[1] ?? '').trim(),
      desc: String(row[2] ?? '').trim()
    }))
    .filter((row) => row.name)
}

/** 接口用例请求结构：URL 变量统一为 {{api_project_url}}，与自动化用例约定一致 */
export function buildApiRequest(caseItem) {
  return {
    url: caseTableField(caseItem, '请求信息', '请求URL').replace(
      /\{\{\s*URL\s*\}\}/gi,
      '{{api_project_url}}'
    ),
    method: caseTableField(caseItem, '请求信息', '请求方法'),
    headers: caseTableParams(caseItem, '请求头'),
    urlParams: caseTableParams(caseItem, 'URL参数'),
    bodyParams: caseTableParams(caseItem, '请求体参数')
  }
}

/** 组装同步到自动化用例的请求体，字段与后端 CaseSyncPayload 对齐 */
export function buildCaseSyncPayload({ caseItem, type, sourcePath }) {
  const title = caseInfoValue(caseItem, '测试标题') || caseInfoValue(caseItem, '用例名称')
  const payload = {
    sourcePath,
    caseType: type,
    caseId: caseInfoValue(caseItem, '用例编号'),
    caseTitle: title || caseItem?.title || '',
    casePriority: caseInfoValue(caseItem, '优先级'),
    casePrecondition: caseInfoValue(caseItem, '前置条件'),
    platform: caseInfoValue(caseItem, '平台'),
    steps: caseList(caseItem, '测试步骤'),
    expected: caseList(caseItem, '预期结果')
  }
  if (type === 'apitest') {
    payload.request = buildApiRequest(caseItem)
  }
  return payload
}
