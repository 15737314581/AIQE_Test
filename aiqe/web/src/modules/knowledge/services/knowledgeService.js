/**
 * 知识库接口封装：对应后端 /api/v1/knowledge
 *
 * 所有 path 均相对于知识库根目录（工作空间下的 AI-知识库），空字符串表示根目录。
 */
import { http } from '@/core/http'

/** 树节点 snake_case → camelCase */
function toTreeNode(node) {
  return {
    name: node.name,
    path: node.path,
    children: (node.children || []).map(toTreeNode)
  }
}

function toFolder(item) {
  return { name: item.name, path: item.path }
}

function toFile(item) {
  return {
    name: item.name,
    path: item.path,
    extension: item.extension,
    size: item.size,
    modifiedAt: item.modified_at
  }
}

export async function getKnowledgeTree(projectId) {
  return toTreeNode(await http.get('/knowledge/tree', { project_id: projectId }))
}

export async function listKnowledgeDirectory(projectId, path = '') {
  const data = await http.get('/knowledge', { project_id: projectId, path })
  return {
    path: data.path,
    breadcrumbs: (data.breadcrumbs || []).map((item) => ({ name: item.name, path: item.path })),
    folders: (data.folders || []).map(toFolder),
    files: (data.files || []).map(toFile)
  }
}

export async function createKnowledgeFolder({ projectId, parentPath, name }) {
  return http.post('/knowledge/folders', {
    project_id: projectId,
    parent_path: parentPath || '',
    name
  })
}

export async function uploadKnowledgeFiles({ projectId, parentPath, files }) {
  const form = new FormData()
  form.append('project_id', projectId)
  form.append('parent_path', parentPath || '')
  files.forEach((file) => form.append('files', file))
  return http.postForm('/knowledge/upload', form)
}

export async function getKnowledgeContent(projectId, path) {
  const data = await http.get('/knowledge/content', { project_id: projectId, path })
  return {
    name: data.name,
    path: data.rel_path,
    extension: data.extension,
    size: data.size,
    modifiedAt: data.modified_at,
    encoding: data.encoding,
    isBinary: data.is_binary,
    content: data.content
  }
}

export async function searchKnowledgeFiles(projectId, keyword) {
  const data = await http.get('/knowledge/search', { project_id: projectId, keyword })
  return data.map(toFile)
}

export async function deleteKnowledgeEntry(projectId, path) {
  await http.delete('/knowledge', { project_id: projectId, path })
}

export async function downloadKnowledgeFile(projectId, path) {
  return http.download('/knowledge/download', { project_id: projectId, path })
}
