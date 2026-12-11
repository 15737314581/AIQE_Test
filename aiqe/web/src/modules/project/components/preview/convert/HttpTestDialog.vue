<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import {
  loadEnvContext,
  queryEnvs,
  renderWithContext
} from '@/modules/testenv/services/envService'
import { httpTest } from '../../../services/fileService'
import { md5 } from '@/core/md5'
import { parseCurl } from '@/core/curl'

/**
 * 接口调试弹窗（Postman 风格）
 * - 由 apidoc 的「在线测试」与 apitest 的「执行用例」共用
 * - 请求由后端代发，规避浏览器跨域限制
 */
const props = defineProps({
  visible: { type: Boolean, default: false },
  projectId: { type: [Number, String], required: true },
  /** 打开时预填的请求参数 */
  defaults: { type: Object, default: () => ({}) },
  /** 由接口文档打开时，允许把当前请求信息同步回文档 */
  syncable: { type: Boolean, default: false }
})

const emit = defineEmits(['update:visible', 'sync'])

const METHODS = ['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'HEAD', 'OPTIONS']
// 环境变量占位符说明（模板里直接展示，避免与 Vue 插值语法冲突）
const PLACEHOLDER_HINT = '{{变量Key}}'
// 签名密钥占位提示（同样避开模板插值，使用常量绑定）
const SIGN_SECRET_PLACEHOLDER = '签名密钥，支持 {{变量Key}} 占位符'
// cURL 粘贴框占位示例（多行换行用常量，不在模板里写转义）
const CURL_PLACEHOLDER = "粘贴 curl 命令，例如：\ncurl 'https://example.com/api' \\\n  -H 'Content-Type: application/json' \\\n  -d '{\"page\":1}'"

const testTab = ref('params')
const respTab = ref('body')
const testing = ref(false)
// 导入 cURL：粘贴框开关与内容
const curlVisible = ref(false)
const curlText = ref('')
const testResult = ref(null)
// 环境变量：用例执行时按所选环境注入上下文
const envs = ref([])
const envKey = ref('')

const testForm = reactive({
  method: 'GET',
  url: '',
  baseUrl: '',
  authType: 'none',
  token: '',
  bodyType: 'json',
  params: [],
  headers: [],
  body: '',
  // 动态签名：发送前按「MD5(密钥 + 时间戳)」写入时间戳与签名请求头
  signEnabled: false,
  signSecret: '',
  signTimestampHeader: 'Timestamp',
  signHeader: 'Sign'
})

const dialogVisible = computed({
  get: () => props.visible,
  set: (value) => emit('update:visible', value)
})

function emptyRow() {
  return { key: '', value: '', desc: '' }
}

/** 拷贝预填行，避免弹窗内编辑改到调用方数据 */
function cloneRows(rows) {
  const list = (rows || []).map((row) => ({
    key: row.key ?? '',
    value: row.value ?? '',
    desc: row.desc ?? ''
  }))
  return list.length ? list : [emptyRow()]
}

/** 请求体类型 → 默认 Content-Type */
const BODY_CONTENT_TYPES = {
  json: 'application/json',
  raw: 'text/plain',
  form: 'application/x-www-form-urlencoded'
}

watch(
  () => props.visible,
  (value) => {
    if (!value) return
    const preset = props.defaults || {}
    testForm.method = preset.method || 'GET'
    testForm.url = preset.url || ''
    testForm.baseUrl = preset.baseUrl || ''
    testForm.authType = preset.authType || 'none'
    testForm.token = preset.token || ''
    testForm.bodyType = preset.bodyType || 'json'
    testForm.params = cloneRows(preset.params)
    testForm.headers = cloneRows(preset.headers)
    testForm.body = preset.body || ''
    // 签名配置默认沿用上一次填写，便于连续调试同一接口；显式传入 sign 时以传入值为准
    if (preset.sign) {
      testForm.signEnabled = !!preset.sign.enabled
      testForm.signSecret = preset.sign.secret || ''
      testForm.signTimestampHeader = preset.sign.timestampHeader || 'Timestamp'
      testForm.signHeader = preset.sign.header || 'Sign'
    }
    testResult.value = null
    testTab.value = 'params'
    respTab.value = 'body'
    loadEnvs()
  }
)

/** 加载项目环境，默认选中默认环境；加载失败时退化为不使用环境 */
async function loadEnvs() {
  try {
    const list = await queryEnvs(props.projectId)
    envs.value = list
    const fallback = list.find((item) => item.isDefault) || list[0]
    envKey.value = fallback?.key || ''
  } catch (err) {
    envs.value = []
    envKey.value = ''
    ElMessage.warning(err.message || '环境列表加载失败，本次不使用环境变量')
  }
}

/** 读取所选环境的变量上下文；未选择环境时返回空上下文 */
async function resolveContext() {
  if (!envKey.value) return {}
  try {
    return await loadEnvContext(props.projectId, envKey.value)
  } catch (err) {
    throw new Error(err.message || '环境变量加载失败')
  }
}

function toObject(rows) {
  const result = {}
  rows.forEach(({ key, value }) => {
    const name = (key || '').trim()
    if (name) result[name] = value ?? ''
  })
  return result
}

function addRow(rows) {
  rows.push(emptyRow())
}

function removeRow(rows, index) {
  rows.splice(index, 1)
}

/** 支持填写相对路径，再由 Base URL 拼出完整地址 */
function resolveUrl() {
  const raw = (testForm.url || '').trim()
  const base = (testForm.baseUrl || '').trim().replace(/\/+$/, '')
  if (!raw) return base
  if (/^https?:\/\//i.test(raw)) return raw
  if (raw.startsWith('/')) return `${base}${raw}`
  return base ? `${base}/${raw}` : raw
}

/** 请求体 JSON 美化；非 JSON 时提示 */
function formatBody() {
  const raw = (testForm.body || '').trim()
  if (!raw) return
  try {
    testForm.body = JSON.stringify(JSON.parse(raw), null, 2)
  } catch {
    ElMessage.warning('请求体不是合法 JSON，无法格式化')
  }
}

/** 复制响应体；剪贴板不可用时回退到临时 textarea */
async function copyResponse() {
  const text = prettyBody.value
  if (!text) {
    ElMessage.warning('暂无可复制的响应内容')
    return
  }
  let copied = false
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text)
      copied = true
    }
  } catch {
    copied = false
  }
  if (!copied) {
    try {
      const area = document.createElement('textarea')
      area.value = text
      area.style.position = 'fixed'
      area.style.opacity = '0'
      document.body.appendChild(area)
      area.select()
      copied = document.execCommand('copy')
      document.body.removeChild(area)
    } catch {
      copied = false
    }
  }
  if (copied) {
    ElMessage.success('响应内容已复制')
  } else {
    ElMessage.error('复制失败，请手动选择内容复制')
  }
}

/** 解析粘贴的 cURL，回填方法、地址、请求头与请求体 */
function applyCurl() {
  const text = curlText.value.trim()
  if (!text) {
    ElMessage.warning('请先粘贴 cURL 命令')
    return
  }
  let parsed
  try {
    parsed = parseCurl(text)
  } catch (err) {
    ElMessage.error(err.message || 'cURL 解析失败')
    return
  }
  const base = (testForm.baseUrl || '').trim().replace(/\/+$/, '')
  // 与 Base URL 同源时只填相对路径，换环境域名后仍可直接复用
  testForm.url = base && parsed.url.startsWith(`${base}/`) ? parsed.url.slice(base.length) : parsed.url
  testForm.method = parsed.method
  testForm.body = parsed.body
  testForm.bodyType = parsed.bodyType
  testForm.headers = parsed.headers.length
    ? parsed.headers.map(({ key, value }) => ({ key, value, desc: '' }))
    : [emptyRow()]
  // cURL 自带 Authorization 时关闭 Bearer，避免发送前被再覆盖一次
  testForm.authType = 'none'
  testForm.token = ''
  testTab.value = parsed.body ? 'body' : 'headers'
  curlVisible.value = false
  curlText.value = ''
  if (parsed.warnings.length) {
    ElMessage.warning(parsed.warnings.join('；'))
  } else {
    ElMessage.success(`已导入 cURL：${parsed.method}，${parsed.headers.length} 个请求头`)
  }
}

/** 把当前请求信息回写接口文档；由 apidoc 打开时才会显示入口 */
function syncToDoc() {
  const url = resolveUrl()
  if (!url) {
    ElMessage.warning('请先填写请求地址或 Base URL')
    return
  }
  // 动态签名每次发送前重新生成，不把导入时的旧值写进文档
  const dynamic = new Set()
  if (testForm.signEnabled) {
    dynamic.add((testForm.signTimestampHeader.trim() || 'Timestamp').toLowerCase())
    dynamic.add((testForm.signHeader.trim() || 'Sign').toLowerCase())
  }
  const headers = testForm.headers
    .map((row) => ({ key: (row.key || '').trim(), value: row.value ?? '' }))
    .filter((row) => row.key && !dynamic.has(row.key.toLowerCase()))
  if (testForm.authType === 'bearer' && testForm.token.trim()) {
    const token = `Bearer ${testForm.token.trim()}`
    const exist = headers.find((row) => row.key.toLowerCase() === 'authorization')
    if (exist) exist.value = token
    else headers.push({ key: 'Authorization', value: token })
  }
  emit('sync', {
    method: testForm.method,
    url,
    headers,
    params: testForm.params
      .map((row) => ({
        key: (row.key || '').trim(),
        value: row.value ?? '',
        desc: (row.desc || '').trim()
      }))
      .filter((row) => row.key),
    body: testForm.body || '',
    bodyType: testForm.bodyType
  })
}

async function sendTest() {
  const rawUrl = resolveUrl()
  if (!rawUrl) {
    ElMessage.warning('请先填写请求地址或 Base URL')
    return
  }

  // 把所选环境的变量注入请求，{{变量Key}} 占位符在发送前统一替换
  let context = {}
  try {
    context = await resolveContext()
  } catch (err) {
    ElMessage.error(err.message)
    return
  }

  const url = renderWithContext(rawUrl, context)
  const headers = Object.fromEntries(
    Object.entries(toObject(testForm.headers)).map(([key, value]) => [
      renderWithContext(key, context),
      renderWithContext(value, context)
    ])
  )
  const params = Object.fromEntries(
    Object.entries(toObject(testForm.params)).map(([key, value]) => [
      key,
      renderWithContext(value, context)
    ])
  )
  if (testForm.authType === 'bearer' && testForm.token.trim()) {
    headers.Authorization = `Bearer ${renderWithContext(testForm.token.trim(), context)}`
  }
  if (testForm.signEnabled) {
    const secret = renderWithContext(testForm.signSecret.trim(), context)
    if (!secret) {
      ElMessage.warning('请先填写签名密钥')
      return
    }
    const timestamp = String(Date.now())
    const timestampName = testForm.signTimestampHeader.trim() || 'Timestamp'
    const signName = testForm.signHeader.trim() || 'Sign'
    // 覆盖文档里带出的静态旧值（请求头名不区分大小写）
    Object.keys(headers).forEach((name) => {
      const lower = name.toLowerCase()
      if (lower === timestampName.toLowerCase() || lower === signName.toLowerCase()) {
        delete headers[name]
      }
    })
    headers[timestampName] = timestamp
    headers[signName] = md5(secret + timestamp)
  }
  const body = renderWithContext(testForm.body || '', context)
  // 未声明 Content-Type 时按请求体类型补一个；cURL 导入的原始值保持不动
  if (body.trim() && !Object.keys(headers).some((name) => name.toLowerCase() === 'content-type')) {
    headers['Content-Type'] = BODY_CONTENT_TYPES[testForm.bodyType] || 'application/json'
  }
  testing.value = true
  try {
    testResult.value = await httpTest(props.projectId, {
      method: testForm.method,
      url,
      headers,
      params,
      body,
      timeout: 15
    })
    respTab.value = 'body'
  } catch (err) {
    testResult.value = null
    ElMessage.error(err.message || '请求发送失败')
  } finally {
    testing.value = false
  }
}

const prettyBody = computed(() => {
  const result = testResult.value
  if (!result?.body) return ''
  if ((result.content_type || '').includes('json')) {
    try {
      return JSON.stringify(JSON.parse(result.body), null, 2)
    } catch {
      return result.body
    }
  }
  return result.body
})

const resultHeaders = computed(() =>
  Object.entries(testResult.value?.headers || {}).map(([key, value]) => ({ key, value: String(value) }))
)

function formatSize(size) {
  if (!size) return '0 B'
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${(size / 1024 / 1024).toFixed(2)} MB`
}
</script>

<template>
  <el-dialog
    v-model="dialogVisible"
    title="在线测试"
    width="980px"
    append-to-body
    :close-on-click-modal="false"
    class="fm-debug"
  >
    <div class="fm-debug__bar">
      <el-select v-model="testForm.method" class="fm-debug__method">
        <el-option v-for="item in METHODS" :key="item" :label="item" :value="item" />
      </el-select>
      <el-input
        v-model="testForm.url"
        placeholder="请求地址，可填 /user/userInfo 或完整 http:// 地址"
        spellcheck="false"
      />
      <el-button @click="curlVisible = true">导入 cURL</el-button>
      <el-button type="primary" :loading="testing" @click="sendTest">发送</el-button>
      <el-button
        v-if="syncable"
        type="success"
        title="把当前请求信息回写到当前接口文档"
        @click="syncToDoc"
      >
        同步到文档
      </el-button>
    </div>

    <div class="fm-debug__base">
      <span class="fm-debug__base-label">Base URL</span>
      <el-input
        v-model="testForm.baseUrl"
        size="small"
        placeholder="http://127.0.0.1:8000"
        spellcheck="false"
      />
      <span class="fm-debug__base-label">环境</span>
      <el-select
        v-model="envKey"
        size="small"
        class="fm-debug__env"
        placeholder="不使用环境"
        clearable
      >
        <el-option
          v-for="env in envs"
          :key="env.key"
          :label="`${env.name}（${env.key}）`"
          :value="env.key"
        />
      </el-select>
    </div>
    <p class="fm-hint fm-debug__env-hint">
      支持 <span class="mono">{{ PLACEHOLDER_HINT }}</span> 占位符，发送前会按所选环境的变量自动替换。
    </p>

    <div class="fm-debug__panes">
      <section class="fm-debug__pane">
        <header class="fm-debug__pane-head">
          <span class="fm-debug__pane-title">Request</span>
        </header>
        <el-tabs v-model="testTab" class="fm-debug__tabs">
          <el-tab-pane label="Params" name="params">
            <div class="fm-debug__table-wrap">
              <table class="fm-debug__table">
                <thead>
                  <tr>
                    <th>参数</th>
                    <th>值</th>
                    <th>说明</th>
                    <th class="is-op"></th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="(row, index) in testForm.params" :key="index">
                    <td><el-input v-model="row.key" size="small" placeholder="参数名" /></td>
                    <td><el-input v-model="row.value" size="small" placeholder="参数值" /></td>
                    <td><el-input v-model="row.desc" size="small" placeholder="说明" /></td>
                    <td class="is-op">
                      <el-button link type="danger" size="small" @click="removeRow(testForm.params, index)">
                        删除
                      </el-button>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
            <el-button class="fm-debug__add" size="small" text @click="addRow(testForm.params)">
              + 添加参数
            </el-button>
          </el-tab-pane>

          <el-tab-pane label="Headers" name="headers">
            <div class="fm-debug__table-wrap">
              <table class="fm-debug__table">
                <thead>
                  <tr>
                    <th>字段</th>
                    <th>值</th>
                    <th>说明</th>
                    <th class="is-op"></th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="(row, index) in testForm.headers" :key="index">
                    <td><el-input v-model="row.key" size="small" placeholder="字段名" /></td>
                    <td><el-input v-model="row.value" size="small" placeholder="字段值" /></td>
                    <td><el-input v-model="row.desc" size="small" placeholder="说明" /></td>
                    <td class="is-op">
                      <el-button link type="danger" size="small" @click="removeRow(testForm.headers, index)">
                        删除
                      </el-button>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
            <el-button class="fm-debug__add" size="small" text @click="addRow(testForm.headers)">
              + 添加字段
            </el-button>
          </el-tab-pane>

          <el-tab-pane label="Body" name="body">
            <div class="fm-debug__body-tools">
              <el-radio-group v-model="testForm.bodyType" size="small">
                <el-radio-button label="json">JSON</el-radio-button>
                <el-radio-button label="raw">Raw</el-radio-button>
                <el-radio-button label="form">Form</el-radio-button>
              </el-radio-group>
              <el-button link type="primary" size="small" @click="formatBody">格式化</el-button>
            </div>
            <el-input
              v-model="testForm.body"
              type="textarea"
              :rows="10"
              class="fm-editor-input"
              spellcheck="false"
              :placeholder="
                testForm.bodyType === 'form'
                  ? '表单格式，如 username=xxx&password=xxx'
                  : 'JSON 或原始文本，GET 请求可留空'
              "
            />
          </el-tab-pane>

          <el-tab-pane label="Auth" name="auth">
            <div class="fm-debug__auth">
              <el-radio-group v-model="testForm.authType" size="small">
                <el-radio-button label="none">无需鉴权</el-radio-button>
                <el-radio-button label="bearer">Bearer Token</el-radio-button>
              </el-radio-group>
              <el-input
                v-if="testForm.authType === 'bearer'"
                v-model="testForm.token"
                size="small"
                placeholder="Token，发送时写入 Authorization: Bearer ..."
                spellcheck="false"
              />
              <p v-else class="fm-hint">默认不附加鉴权信息，也可在 Headers 中手动填写。</p>
            </div>
          </el-tab-pane>

          <el-tab-pane label="签名" name="sign">
            <div class="fm-debug__auth">
              <el-switch v-model="testForm.signEnabled" active-text="启用动态签名" />
              <p class="fm-hint">
                发送前自动生成毫秒时间戳并计算
                <span class="mono">Sign = MD5(密钥 + 时间戳)</span>
                ，覆盖下方两个请求头中的静态旧值。
              </p>
              <p class="fm-hint">
                若接口还校验 User-Agent、From、Sid 等业务头，请在 Headers 中按浏览器抓包原样填写。
              </p>
              <el-input
                v-model="testForm.signSecret"
                size="small"
                :disabled="!testForm.signEnabled"
                :placeholder="SIGN_SECRET_PLACEHOLDER"
                spellcheck="false"
              />
              <div class="fm-debug__sign-headers">
                <el-input
                  v-model="testForm.signTimestampHeader"
                  size="small"
                  :disabled="!testForm.signEnabled"
                  placeholder="时间戳请求头名，默认 Timestamp"
                  spellcheck="false"
                />
                <el-input
                  v-model="testForm.signHeader"
                  size="small"
                  :disabled="!testForm.signEnabled"
                  placeholder="签名请求头名，默认 Sign"
                  spellcheck="false"
                />
              </div>
            </div>
          </el-tab-pane>
</el-tabs>
      </section>

      <section class="fm-debug__pane">
        <header class="fm-debug__pane-head">
          <span class="fm-debug__pane-title">Response</span>
          <div v-if="testResult" class="fm-debug__meta">
            <span class="fm-api-status" :class="testResult.ok ? 'is-ok' : 'is-error'">
              {{ testResult.status }}
            </span>
            <span>{{ testResult.elapsed_ms }} ms</span>
            <span>{{ formatSize(testResult.size) }}</span>
            <span class="is-truncate" :title="testResult.content_type">
              {{ testResult.content_type || '未知类型' }}
            </span>
            <span v-if="testResult.truncated">已截断</span>
          </div>
        </header>
        <el-tabs v-model="respTab" class="fm-debug__tabs">
          <el-tab-pane label="Body" name="body">
            <p v-if="!testResult" class="fm-debug__empty">
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d="M12 3 5 10h4v7h6v-7h4z" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round" />
                <path d="M4 17v3h16v-3" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" />
              </svg>
              点击「发送」测试
            </p>
            <pre v-else class="fm-api-code fm-api-code--resp">{{ prettyBody || '（空响应体）' }}</pre>
          </el-tab-pane>
          <el-tab-pane label="Headers" name="headers">
            <p v-if="!testResult" class="fm-debug__empty fm-debug__empty--sm">发送后展示响应头</p>
            <table v-else class="fm-debug__table">
              <thead>
                <tr>
                  <th>字段</th>
                  <th>值</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="header in resultHeaders" :key="header.key">
                  <td>{{ header.key }}</td>
                  <td class="is-wrap">{{ header.value }}</td>
                </tr>
              </tbody>
            </table>
          </el-tab-pane>
        </el-tabs>
        <div class="fm-debug__resp-actions">
          <el-button size="small" :disabled="!testResult" @click="copyResponse">复制</el-button>
          <el-button size="small" :disabled="!testResult" :loading="testing" @click="sendTest">
            重发
          </el-button>
        </div>
      </section>
    </div>

    <el-dialog
      v-model="curlVisible"
      title="导入 cURL"
      width="680px"
      append-to-body
      :close-on-click-modal="false"
      class="fm-debug-curl"
    >
      <el-input
        v-model="curlText"
        type="textarea"
        :rows="10"
        spellcheck="false"
        :placeholder="CURL_PLACEHOLDER"
      />
      <p class="fm-hint fm-debug__curl-hint">
        支持 -X、-H、-d、--url、-u、-b、-A、-e 等常用参数；导入后会覆盖当前的方法、地址、Headers 与 Body。
      </p>
      <template #footer>
        <el-button @click="curlVisible = false">取消</el-button>
        <el-button type="primary" @click="applyCurl">解析并导入</el-button>
      </template>
    </el-dialog>
  </el-dialog>
</template>
