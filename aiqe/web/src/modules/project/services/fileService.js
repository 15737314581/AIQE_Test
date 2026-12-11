/**
 * 工作空间文件接口封装：文件树、内容读取与常用文件操作
 * 对应后端 /api/v1/projects/{id}/files
 */
import { http } from '@/core/http'

const BASE_URL = '/api/v1'

/** 后端文件树节点 snake_case → 前端 camelCase */
function toFileNode(node) {
  return {
    name: node.name,
    type: node.type,
    extension: node.extension,
    path: node.path,
    relPath: node.rel_path,
    parentPath: node.parent_path,
    size: node.size,
    modifiedAt: node.modified_at || 0,
    children: (node.children || []).map(toFileNode)
  }
}

/** 递归文件树；path 为空时从工作空间根目录开始 */
export async function getFileTree(projectId, path = '') {
  const data = await http.get(`/projects/${projectId}/files`, { path })
  return {
    projectId: data.project_id,
    workspacePath: data.workspace_path,
    workspaceRoot: data.workspace_root,
    presetDirs: data.preset_dirs || [],
    tree: toFileNode(data.tree)
  }
}

/** 文件内容预览；二进制文件 content 为 null */
export async function getFileContent(projectId, path) {
  const data = await http.get(`/projects/${projectId}/files/content`, { path })
  return {
    name: data.name,
    path: data.path,
    relPath: data.rel_path,
    extension: data.extension,
    size: data.size,
    modifiedAt: data.modified_at || 0,
    encoding: data.encoding || '',
    isBinary: data.is_binary,
    content: data.content
  }
}

/** 补齐项目工作空间中缺失的预置目录 */
export async function initWorkspace(projectId) {
  await http.post(`/projects/${projectId}/workspace/init`)
}

/** 新建文件夹 */
export async function mkdir(projectId, { parentPath = '', name }) {
  return toFileNode(
    await http.post(`/projects/${projectId}/files/mkdir`, {
      parent_path: parentPath,
      name
    })
  )
}

/** 新建文件：无扩展名由后端自动补 .md */
export async function createFile(projectId, { parentPath = '', name, content = '' }) {
  return toFileNode(
    await http.post(`/projects/${projectId}/files/create`, {
      parent_path: parentPath,
      name,
      content
    })
  )
}

/** 保存文本内容（写回磁盘） */
export async function saveFile(projectId, { path, content }) {
  return toFileNode(
    await http.put(`/projects/${projectId}/files/content`, { path, content })
  )
}

/** 重命名文件或文件夹 */
export async function renameEntry(projectId, { path, newName }) {
  return toFileNode(
    await http.post(`/projects/${projectId}/files/rename`, {
      path,
      new_name: newName
    })
  )
}

/** 移动文件或文件夹到目标目录 */
export async function moveEntry(projectId, { path, targetDir = '' }) {
  return toFileNode(
    await http.post(`/projects/${projectId}/files/move`, {
      path,
      target_dir: targetDir
    })
  )
}

/** 删除文件或文件夹 */
export async function deleteEntry(projectId, path) {
  await http.delete(`/projects/${projectId}/files`, { path })
}

/** 接口在线测试：由后端代发 HTTP 请求，规避浏览器跨域限制 */
export async function httpTest(projectId, { method, url, headers, params, body, timeout }) {
  return http.post(`/projects/${projectId}/http-test`, {
    method,
    url,
    headers: headers || {},
    params: params || {},
    body: body || '',
    timeout: timeout || 15
  })
}

/** 多文件上传到指定目录 */
export async function uploadFiles(projectId, parentPath, fileList) {
  const form = new FormData()
  form.append('parent_path', parentPath || '')
  Array.from(fileList).forEach((file) => form.append('files', file))
  const data = await http.postForm(`/projects/${projectId}/files/upload`, form)
  return data.map(toFileNode)
}

/** 下载单文件或文件夹（目录由后端打包 zip） */
export async function downloadEntry(projectId, path) {
  return http.download(`/projects/${projectId}/files/download`, { path })
}

/**
 * 原始文件地址：用于 <img> / <iframe>，鉴权依赖登录 Cookie
 * 使用路径形式而非查询参数，HTML 内的相对路径资源才能按同目录解析
 */
export function rawFileUrl(projectId, path) {
  const encoded = (path || '')
    .split('/')
    .map((segment) => encodeURIComponent(segment))
    .join('/')
  return `${BASE_URL}/projects/${projectId}/files/raw/${encoded}`
}

// 内嵌请求鉴权同步只做一次；失败时允许下次重试
let inlineAuthPromise = null

/**
 * 图片 / iframe 等浏览器内嵌请求无法带 Authorization 头，
 * 先用当前 Header 登录态换取一次 Cookie，再发起 raw 请求。
 */
export function ensureInlineAuth() {
  if (!inlineAuthPromise) {
    inlineAuthPromise = http.post('/auth/session').catch((err) => {
      inlineAuthPromise = null
      throw err
    })
  }
  return inlineAuthPromise
}
