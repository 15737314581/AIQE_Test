/**
 * 轻量 Markdown 渲染（对话场景专用）
 *
 * 只处理三种最常用格式：围栏代码块（带高亮）、行内代码、粗体，其余按纯文本
 * 保留换行。输入先做 HTML 转义，避免模型输出被当作标签执行。
 */
import hljs from 'highlight.js/lib/common'

const ESCAPE_MAP = {
  '&': '&amp;',
  '<': '&lt;',
  '>': '&gt;',
  '"': '&quot;',
  "'": '&#39;'
}

/** HTML 转义 */
export function escapeHtml(text) {
  return String(text).replace(/[&<>"']/g, (ch) => ESCAPE_MAP[ch])
}

/** 行内代码与粗体（入参已转义） */
function renderInline(text) {
  return text
    .replace(/`([^`\n]+)`/g, '<code class="chat-md__inline">$1</code>')
    .replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>')
}

/** 普通文本：转义 → 行内格式 → 换行 */
function renderPlain(text) {
  return renderInline(escapeHtml(text)).replace(/\n/g, '<br>')
}

/** 代码块：按语言高亮，未标注语言时自动识别 */
function renderCode(code, lang) {
  let html
  try {
    html =
      lang && hljs.getLanguage(lang)
        ? hljs.highlight(code, { language: lang }).value
        : hljs.highlightAuto(code).value
  } catch {
    html = escapeHtml(code)
  }
  const label = escapeHtml(lang || 'text')
  return (
    '<div class="chat-md__code">' +
    `<div class="chat-md__code-bar"><span>${label}</span></div>` +
    `<pre><code class="hljs">${html}</code></pre>` +
    '</div>'
  )
}

/**
 * 把 Markdown 文本转成可安全渲染的 HTML
 *
 * 按 ``` 切分：偶数段是普通文本，奇数段是代码块（首行为语言标记）。
 * 流式输出时末尾代码块可能尚未闭合，此时整段按代码渲染，避免内容跳动。
 */
export function renderMarkdown(source) {
  const text = String(source ?? '')
  return text
    .split('```')
    .map((part, index) => {
      if (index % 2 === 0) return renderPlain(part)

      const newline = part.indexOf('\n')
      const firstLine = (newline === -1 ? part : part.slice(0, newline)).trim()
      const hasLang = /^[A-Za-z0-9_+#-]*$/.test(firstLine)
      const lang = hasLang ? firstLine.toLowerCase() : ''
      const code = (hasLang && newline !== -1 ? part.slice(newline + 1) : part).replace(/\n$/, '')
      return renderCode(code, lang)
    })
    .join('')
}
