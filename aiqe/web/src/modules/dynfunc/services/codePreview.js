/**
 * 生成与后端 codegen.build_file 一致的完整函数文件文本。
 *
 * 仅用于编辑器右侧「完整文件预览」，不参与保存与执行；
 * 后端仍是唯一的落盘来源，改动生成规则时需同步 aiqe/backend/app/modules/dynfunc/codegen.py。
 */

const META_PREFIX = '# AIQE-META:'

/** 按 Python json.dumps 默认格式输出（键值间带空格、不转义中文） */
function pyJsonDumps(value) {
  if (Array.isArray(value)) {
    return `[${value.map((item) => pyJsonDumps(item)).join(', ')}]`
  }
  if (value && typeof value === 'object') {
    const pairs = Object.entries(value).map(
      ([key, item]) => `${JSON.stringify(key)}: ${pyJsonDumps(item)}`
    )
    return `{${pairs.join(', ')}}`
  }
  return JSON.stringify(value)
}

/** 把换行替换为空格并按后端规则截断说明 */
function cleanDescription(text) {
  return String(text || '').replace(/\n/g, ' ').trim().slice(0, 80)
}

function normalizeParam(item) {
  const code = String(item.code || '').trim()
  return {
    code,
    name: String(item.name || '').trim() || code,
    type: String(item.type || 'string').trim() || 'string',
    required: Boolean(item.required),
    default: item.default === undefined || item.default === null ? '' : String(item.default),
    description: String(item.description || '').trim(),
    test_value:
      item.testValue === undefined || item.testValue === null ? '' : String(item.testValue)
  }
}

function normalizeOutput(item) {
  const key = String(item.key || '').trim()
  return {
    key,
    name: String(item.name || '').trim() || key,
    type: String(item.type || 'any').trim() || 'any',
    description: String(item.description || '').trim()
  }
}

/** 按参数类型生成默认值字面量，非法默认值退回类型零值 */
function defaultLiteral(param) {
  const kind = param.type || 'string'
  const raw = (param.default || '').trim()

  if (kind === 'integer') {
    return raw && /^[+-]?\d+$/.test(raw) ? String(Number.parseInt(raw, 10)) : '0'
  }
  if (kind === 'number') {
    if (!raw) return '0.0'
    const value = Number(raw)
    if (Number.isNaN(value)) return '0.0'
    return Number.isInteger(value) ? `${value}.0` : String(value)
  }
  if (kind === 'boolean') {
    return ['true', '1', 'yes', 'on'].includes(raw.toLowerCase()) ? 'True' : 'False'
  }
  if (kind === 'array' || kind === 'object') {
    const empty = kind === 'array' ? '[]' : '{}'
    if (!raw) return empty
    try {
      const value = JSON.parse(raw)
      const matched = kind === 'array' ? Array.isArray(value) : value && typeof value === 'object' && !Array.isArray(value)
      if (matched) {
        return `json.loads(${JSON.stringify(pyJsonDumps(value))})`
      }
    } catch {
      return empty
    }
    return empty
  }
  return JSON.stringify(raw)
}

/** 生成从 params 读取参数并做类型转换的表达式 */
function valueExpression(param) {
  const code = param.code
  const kind = param.type || 'string'
  const required = Boolean(param.required)

  if (required) {
    const raw = `params["${code}"]`
    if (kind === 'string') return `str(${raw})`
    if (kind === 'integer') return `int(${raw})`
    if (kind === 'number') return `float(${raw})`
    if (kind === 'boolean') return `bool(${raw})`
    return raw
  }

  const fallback = defaultLiteral(param)
  const raw = `params.get("${code}")`
  if (kind === 'string') {
    return `str(${raw} if ${raw} is not None else ${fallback})`
  }
  if (kind === 'integer' || kind === 'number') {
    const cast = kind === 'integer' ? 'int' : 'float'
    return `${cast}(${raw} if ${raw} not in (None, "") else ${fallback})`
  }
  if (kind === 'boolean') {
    return `bool(${raw}) if ${raw} is not None else ${fallback}`
  }
  return `${raw} if ${raw} is not None else ${fallback}`
}

/** 执行入口中的参数注入代码 */
function buildAssignments(params) {
  if (!params.length) return ''
  const lines = []
  params.forEach((param) => {
    const description = cleanDescription(param.description)
    if (description) {
      lines.push(`    # ${description}`)
    }
    lines.push(`    ${param.code} = ${valueExpression(param)}`)
  })
  return lines.join('\n')
}

/** 与 textwrap.indent 一致：仅缩进非空白行 */
function indentBody(body) {
  return String(body || '')
    .replace(/\n+$/, '')
    .split('\n')
    .map((line) => (line.trim() ? `    ${line}` : line))
    .join('\n')
}

/**
 * 生成完整函数文件。
 *
 * @param {{ code: string, name: string, description: string, enabled: boolean,
 *   params: Array, outputs: Array, body: string }} form 编辑器表单
 * @returns {string} 保存后落盘的完整文件内容
 */
export function buildFunctionFile(form) {
  const params = (form.params || [])
    .map((item) => normalizeParam(item))
    .filter((item) => item.code)
  const outputs = (form.outputs || [])
    .map((item) => normalizeOutput(item))
    .filter((item) => item.key)

  const meta = {
    code: form.code || '',
    name: form.name || '',
    description: form.description || '',
    enabled: Boolean(form.enabled),
    params,
    outputs
  }

  const assignments = buildAssignments(params)
  const lines = [
    '# -*- coding: utf-8 -*-',
    `${META_PREFIX} ${pyJsonDumps(meta)}`,
    '',
    'import json',
    '',
    '',
    'def execute(env_context="{}", params=None):',
    '    """AIQE 标准执行入口。',
    '',
    '    :param env_context: 环境变量上下文（JSON 字符串）',
    '    :param params: 输入参数（dict）',
    '    """',
    '    context = json.loads(env_context or "{}")',
    '    params = params or {}',
    ''
  ]

  if (assignments) {
    lines.push('    # >>> AIQE-PARAMS-BEGIN', assignments, '    # <<< AIQE-PARAMS-END', '')
  }

  lines.push('    # >>> AIQE-BODY-BEGIN', indentBody(form.body), '    # <<< AIQE-BODY-END')
  return `${lines.join('\n')}\n`
}
