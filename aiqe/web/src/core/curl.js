/**
 * cURL 命令解析：把浏览器/终端「Copy as cURL」的文本还原成调试面板的请求配置。
 * 支持 bash 反斜杠续行、Windows cmd 脱字符续行、PowerShell 反引号续行，
 * 以及 Chrome 对非 ASCII 内容生成的 $'...' ANSI-C 引号写法。
 */

/** 无需取值的开关：直接跳过 */
const BOOL_FLAGS = new Set([
  '-k', '--insecure', '-L', '--location', '-s', '--silent', '-S', '--show-error',
  '-v', '--verbose', '-i', '--include', '-I', '--head', '--compressed', '-g', '--globoff',
  '--http1.1', '--http2', '--http2-prior-knowledge', '--no-progress-meter', '-N', '--no-buffer',
  '-f', '--fail', '--fail-with-body', '--no-keepalive', '--tlsv1.2', '--tlsv1.3',
  '-4', '--ipv4', '-6', '--ipv6', '--raw', '--path-as-is'
])

/** 需要取值但面板用不上的开关：连带值一起跳过，避免把值误判成 URL */
const IGNORED_VALUE_FLAGS = new Set([
  '-m', '--max-time', '--connect-timeout', '--retry', '--retry-delay', '--retry-max-time',
  '--resolve', '-o', '--output', '-w', '--write-out', '-E', '--cert', '--key', '--cacert',
  '--capath', '-x', '--proxy', '--proxy-user', '-c', '--cookie-jar', '--interface',
  '--limit-rate', '-T', '--upload-file', '--keepalive-time', '--expect100-timeout',
  '--happy-eyeballs-timeout-ms', '-y', '--speed-time', '-Y', '--speed-limit', '--max-redirs'
])

/** 取值的短选项，用于识别 -XPOST、-H'x: y' 这类紧凑写法 */
const SHORT_VALUE_FLAGS = new Set(['-X', '-H', '-d', '-u', '-b', '-A', '-e', '-F', '-o', '-m', '-w', '-E', '-x', '-c', '-T', '-y', '-Y'])

const ESCAPE_MAP = { n: '\n', t: '\t', r: '\r', '\\': '\\', "'": "'", '"': '"', $: '$', '`': '`' }

/** UTF-8 字符串转 Base64，用于 -u user:pass 生成 Basic 鉴权头 */
function toBase64(value) {
  const bytes = new TextEncoder().encode(value)
  let binary = ''
  bytes.forEach((byte) => {
    binary += String.fromCharCode(byte)
  })
  return btoa(binary)
}

/** 把续行符合并为空格，再按引号规则切成 token（保留引号内的空白） */
function tokenize(text) {
  const tokens = []
  let current = ''
  let quote = null
  let ansiQuote = false

  for (let i = 0; i < text.length; i += 1) {
    const ch = text[i]
    const next = text[i + 1]

    if (quote) {
      if (ch === '\\' && (ansiQuote || quote === '"')) {
        if (next === 'u' && ansiQuote) {
          const code = text.slice(i + 2, i + 6)
          if (/^[0-9a-f]{4}$/i.test(code)) {
            current += String.fromCharCode(parseInt(code, 16))
            i += 5
            continue
          }
        }
        const escaped = ESCAPE_MAP[next]
        if (escaped !== undefined) {
          current += escaped
          i += 1
          continue
        }
        current += ch
        continue
      }
      if (ch === quote) {
        quote = null
        ansiQuote = false
        continue
      }
      current += ch
      continue
    }

    if ((ch === '$' && next === "'") ) {
      quote = "'"
      ansiQuote = true
      i += 1
      continue
    }
    if (ch === "'" || ch === '"') {
      quote = ch
      continue
    }
    // 三种续行写法：bash 的 \、cmd 的 ^、PowerShell 的反引号
    if ((ch === '\\' || ch === '^' || ch === '`') && (next === '\n' || next === '\r')) {
      continue
    }
    if (/\s/.test(ch)) {
      if (current) {
        tokens.push(current)
        current = ''
      }
      continue
    }
    current += ch
  }

  if (current) tokens.push(current)
  return tokens
}

/** 按 Content-Type 或请求体形态推断面板的请求体类型 */
function detectBodyType(contentType, body) {
  if (/x-www-form-urlencoded/i.test(contentType)) return 'form'
  if (/json/i.test(contentType)) return 'json'
  if (contentType) return 'raw'
  if (!body) return 'json'
  try {
    JSON.parse(body)
    return 'json'
  } catch {
    return body.includes('=') ? 'form' : 'raw'
  }
}

/**
 * 解析 cURL 命令
 * @param {string} command 粘贴的 curl 文本
 * @returns {{ method: string, url: string, headers: Array<{key: string, value: string}>, body: string, bodyType: string, warnings: string[] }}
 */
export function parseCurl(command) {
  const text = String(command || '').trim()
  if (!text) throw new Error('请先粘贴 cURL 命令')

  const tokens = tokenize(text)
  if (!tokens.length) throw new Error('未识别到 cURL 内容')

  // 允许省略 curl 前缀，直接从第一个参数开始粘贴
  const start = tokens.findIndex((token) => /^curl(\.exe)?$/i.test(token))
  if (start < 0 && !/^https?:\/\//i.test(tokens[0] || '')) {
    throw new Error('未识别到 cURL 命令，请确认粘贴内容以 curl 开头')
  }
  const args = tokens.slice(start < 0 ? 0 : start + 1)

  let method = ''
  let url = ''
  const headers = []
  const bodyParts = []
  const warnings = []

  const pushHeader = (raw) => {
    const value = String(raw || '')
    const index = value.indexOf(':')
    if (index <= 0) return
    headers.push({ key: value.slice(0, index).trim(), value: value.slice(index + 1).trim() })
  }

  for (let i = 0; i < args.length; i += 1) {
    const token = args[i]
    if (!token.startsWith('-')) {
      if (!url) url = token
      continue
    }

    // 拆出 --flag=value 与 -XPOST / -H'x: y' 的紧凑写法
    let flag = token
    let attached
    const eqIndex = token.startsWith('--') ? token.indexOf('=') : -1
    if (eqIndex > 0) {
      flag = token.slice(0, eqIndex)
      attached = token.slice(eqIndex + 1)
    } else if (token.length > 2 && SHORT_VALUE_FLAGS.has(token.slice(0, 2))) {
      flag = token.slice(0, 2)
      attached = token.slice(2)
    }

    const take = () => {
      if (attached !== undefined) return attached
      i += 1
      return args[i]
    }

    switch (flag) {
      case '-X':
      case '--request':
        method = String(take() || '').toUpperCase()
        break
      case '-H':
      case '--header':
        pushHeader(take())
        break
      case '-d':
      case '--data':
      case '--data-raw':
      case '--data-binary':
      case '--data-ascii':
        bodyParts.push(String(take() ?? ''))
        break
      case '--data-urlencode': {
        const raw = String(take() ?? '')
        const [name, ...rest] = raw.split('=')
        bodyParts.push(rest.length ? `${name}=${encodeURIComponent(rest.join('='))}` : encodeURIComponent(raw))
        break
      }
      case '--url':
        url = String(take() || '')
        break
      case '-u':
      case '--user':
        headers.push({ key: 'Authorization', value: `Basic ${toBase64(String(take() || ''))}` })
        break
      case '-b':
      case '--cookie':
        headers.push({ key: 'Cookie', value: String(take() || '') })
        break
      case '-A':
      case '--user-agent':
        headers.push({ key: 'User-Agent', value: String(take() || '') })
        break
      case '-e':
      case '--referer':
        headers.push({ key: 'Referer', value: String(take() || '') })
        break
      case '-F':
      case '--form':
      case '--form-string':
        take()
        warnings.push('已忽略 -F 表单字段：面板暂不支持 multipart 请求体')
        break
      default: {
        if (IGNORED_VALUE_FLAGS.has(flag)) {
          take()
          break
        }
        // 未知开关：下一个值不像新开关也不像地址时，视为该开关的取值并跳过
        if (!BOOL_FLAGS.has(flag) && attached === undefined) {
          const next = args[i + 1]
          if (next && !next.startsWith('-') && !/^https?:\/\//i.test(next)) i += 1
        }
      }
    }
  }

  if (!url) throw new Error('未识别到请求地址，请确认 cURL 中包含完整 URL')
  if (!/^https?:\/\//i.test(url)) throw new Error('请求地址需以 http:// 或 https:// 开头')
  if (headers.some((item) => !item.key)) throw new Error('请求头格式有误，请检查 -H 参数')

  const body = bodyParts.join('&')
  const contentType = (headers.find((item) => item.key.toLowerCase() === 'content-type') || {}).value || ''

  return {
    method: method || (body ? 'POST' : 'GET'),
    url,
    headers,
    body,
    bodyType: detectBodyType(contentType, body),
    warnings
  }
}
