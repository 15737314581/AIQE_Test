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
