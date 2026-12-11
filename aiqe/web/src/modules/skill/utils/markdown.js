/**
 * Skill 详情页 Markdown 预览
 *
 * 轻量解析，不引入新依赖：标题、代码块、列表、引用、分隔线、表格、
 * 行内代码 / 粗体 / 链接。所有文本先转义，避免 SKILL.md 内容被当作 HTML 执行。
 */

function escapeHtml(text) {
  return String(text).replace(/[&<>"']/g, (ch) => {
    const map = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }
    return map[ch]
  })
}

function renderInline(text) {
  return text
    .replace(/`([^`\n]+)`/g, '<code class="skill-md__code">$1</code>')
    .replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>')
    .replace(/\[([^\]\n]+)\]\((https?:\/\/[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
}

function renderTable(rows) {
  const cells = (line) =>
    line
      .replace(/^\s*\|/, '')
      .replace(/\|\s*$/, '')
      .split('|')
      .map((cell) => cell.trim())
  const head = cells(rows[0])
  const body = rows.slice(2).map(cells)
  const thead = `<thead><tr>${head.map((c) => `<th>${renderInline(escapeHtml(c))}</th>`).join('')}</tr></thead>`
  const tbody = `<tbody>${body
    .map((row) => `<tr>${row.map((c) => `<td>${renderInline(escapeHtml(c))}</td>`).join('')}</tr>`)
    .join('')}</tbody>`
  return `<table>${thead}${tbody}</table>`
}

export function renderSkillMarkdown(source) {
  const lines = String(source || '').replace(/\r\n/g, '\n').split('\n')
  const html = []
  let index = 0

  while (index < lines.length) {
    const line = lines[index]

    // 围栏代码块
    if (/^\s*```/.test(line)) {
      const code = []
      index += 1
      while (index < lines.length && !/^\s*```/.test(lines[index])) {
        code.push(lines[index])
        index += 1
      }
      index += 1
      html.push(`<pre class="skill-md__block"><code>${escapeHtml(code.join('\n'))}</code></pre>`)
      continue
    }

    // 表格：当前行含 |，下一行是分隔行
    if (line.includes('|') && /^\s*\|?[\s:|-]+\|[\s:|-]*$/.test(lines[index + 1] || '')) {
      const rows = []
      while (index < lines.length && lines[index].includes('|')) {
        rows.push(lines[index])
        index += 1
      }
      if (rows.length >= 2) {
        html.push(renderTable(rows))
        continue
      }
    }

    // 标题
    const heading = line.match(/^(#{1,6})\s+(.*)$/)
    if (heading) {
      const level = heading[1].length
      html.push(`<h${level}>${renderInline(escapeHtml(heading[2]))}</h${level}>`)
      index += 1
      continue
    }

    // 分隔线
    if (/^\s*(---|\*\*\*)\s*$/.test(line)) {
      html.push('<hr />')
      index += 1
      continue
    }

    // 引用
    if (/^\s*>\s?/.test(line)) {
      const quote = []
      while (index < lines.length && /^\s*>\s?/.test(lines[index])) {
        quote.push(lines[index].replace(/^\s*>\s?/, ''))
        index += 1
      }
      html.push(`<blockquote>${renderInline(escapeHtml(quote.join('\n')))}</blockquote>`)
      continue
    }

    // 列表
    if (/^\s*([-*]|\d+\.)\s+/.test(line)) {
      const ordered = /^\s*\d+\.\s+/.test(line)
      const items = []
      while (index < lines.length && /^\s*([-*]|\d+\.)\s+/.test(lines[index])) {
        items.push(
          `<li>${renderInline(escapeHtml(lines[index].replace(/^\s*([-*]|\d+\.)\s+/, '')))}</li>`
        )
        index += 1
      }
      const tag = ordered ? 'ol' : 'ul'
      html.push(`<${tag}>${items.join('')}</${tag}>`)
      continue
    }

    // 空行 / 普通段落
    if (!line.trim()) {
      index += 1
      continue
    }
    html.push(`<p>${renderInline(escapeHtml(line))}</p>`)
    index += 1
  }

  return html.join('\n')
}
