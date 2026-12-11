<script setup>
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import PageHeader from '@/components/PageHeader.vue'
import { createProject, deleteProject, updateProject } from '../services/projectService'
import { useProjectStore } from '../store'

defineOptions({ name: 'ProjectCenter' })

const router = useRouter()
const projectStore = useProjectStore()

const loading = ref(false)

const projects = computed(() => projectStore.state.projects)
const currentId = computed(() => projectStore.state.current?.id ?? null)
const isEmpty = computed(() => !loading.value && projects.value.length === 0)

/** 加载项目列表；列表与当前项目统一由 store 维护，侧栏下拉同步更新 */
async function loadProjects() {
  loading.value = true
  try {
    await projectStore.loadProjects({ force: true })
  } catch (err) {
    ElMessage.error(err.message || '项目列表加载失败')
  } finally {
    loading.value = false
  }
}

/** 点击卡片：切换当前项目并进入工作空间 */
function openProject(project) {
  projectStore.setCurrent(project)
  ElMessage.success(`已切换到项目「${project.name}」`)
  router.push('/workspace')
}

onMounted(loadProjects)

/* ---------- 新建 / 编辑 ---------- */

const dialogVisible = ref(false)
const editingId = ref(null)
const formRef = ref(null)
const form = reactive(emptyForm())

function emptyForm() {
  return { name: '', workspacePath: '', description: '' }
}

const rules = {
  name: [
    { required: true, message: '请输入项目名称', trigger: 'blur' },
    { max: 50, message: '项目名称长度不能超过 50 位', trigger: 'blur' }
  ]
}

function openCreate() {
  editingId.value = null
  Object.assign(form, emptyForm())
  dialogVisible.value = true
  nextTick(() => formRef.value?.clearValidate())
}

function openEdit(project) {
  editingId.value = project.id
  Object.assign(form, {
    name: project.name,
    workspacePath: project.workspacePath,
    description: project.description
  })
  dialogVisible.value = true
  nextTick(() => formRef.value?.clearValidate())
}

async function submit() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  try {
    if (editingId.value === null) {
      await createProject({ ...form })
      ElMessage.success('项目已创建')
    } else {
      await updateProject(editingId.value, { ...form })
      ElMessage.success('项目信息已更新')
    }
    dialogVisible.value = false
    loadProjects()
  } catch (err) {
    ElMessage.error(err.message || '保存失败')
  }
}

/* ---------- 删除 ---------- */

async function handleDelete(project) {
  try {
    await ElMessageBox.confirm(
      `确定删除项目「${project.name}」？删除后该项目不再出现在项目中心。`,
      '删除确认',
      { confirmButtonText: '删除', cancelButtonText: '取消', type: 'warning' }
    )
  } catch {
    return
  }

  try {
    await deleteProject(project.id)
    ElMessage.success('项目已删除')
    loadProjects()
  } catch (err) {
    ElMessage.error(err.message || '删除失败')
  }
}
</script>

<template>
  <div class="page">
    <PageHeader
      title="项目中心"
      subtitle="点击项目卡片可切换当前项目并进入工作空间；默认项目不可编辑或删除。"
    >
      <el-button type="primary" @click="openCreate">
        <el-icon><Plus /></el-icon>
        新建项目
      </el-button>
    </PageHeader>

    <div v-loading="loading" class="project-grid">
      <article
        v-for="project in projects"
        :key="project.id"
        class="project-card"
        :class="{ 'is-current': project.id === currentId }"
        @click="openProject(project)"
      >
        <div class="project-card__head">
          <span class="project-card__icon">
            <el-icon :size="20"><FolderOpened /></el-icon>
          </span>
          <div class="project-card__name">
            <h3 :title="project.name">{{ project.name }}</h3>
            <span class="mono project-card__code">
              {{ project.isDefault ? 'DEFAULT PROJECT' : `PROJECT #${project.id}` }}
            </span>
          </div>
          <div class="project-card__tags">
            <span v-if="project.isDefault" class="project-tag project-tag--default">默认</span>
            <span v-if="project.id === currentId" class="project-tag project-tag--current">当前</span>
          </div>
        </div>

        <p class="project-card__desc">{{ project.description || '暂无项目描述' }}</p>

        <div class="project-card__path" :title="project.workspacePath">
          <el-icon><Folder /></el-icon>
          <span class="mono">{{ project.workspacePath }}</span>
        </div>

        <div class="project-card__foot">
          <span class="mono project-card__time">更新于 {{ project.updatedAt }}</span>
          <div class="project-card__actions">
            <el-button
              v-if="!project.isDefault"
              size="small"
              plain
              @click.stop="openEdit(project)"
            >
              编辑
            </el-button>
            <el-button
              v-if="!project.isDefault"
              size="small"
              type="danger"
              plain
              @click.stop="handleDelete(project)"
            >
              删除
            </el-button>
          </div>
        </div>
      </article>
    </div>

    <div v-if="isEmpty" class="panel">
      <div class="empty">
        <span class="empty__icon">
          <el-icon :size="20"><FolderOpened /></el-icon>
        </span>
        <strong>NO PROJECT</strong>
        <span>暂无可用项目，点击右上角「新建项目」开始。</span>
      </div>
    </div>

    <el-dialog
      v-model="dialogVisible"
      :title="editingId === null ? '新建项目' : '编辑项目'"
      width="540px"
      append-to-body
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-position="top">
        <el-form-item label="项目名称" prop="name">
          <el-input v-model="form.name" maxlength="50" placeholder="请输入项目名称" />
        </el-form-item>

        <el-form-item label="工作空间目录" prop="workspacePath">
          <el-input
            v-model="form.workspacePath"
            maxlength="200"
            placeholder="选填，例如 /Users/<用户名>/workspace/demo"
          />
          <p class="dialog-hint">不填则使用默认目录 ~/.huace_data/workspace/{项目名称} 下</p>
        </el-form-item>

        <el-form-item label="项目描述" prop="description">
          <el-input
            v-model="form.description"
            type="textarea"
            :rows="3"
            maxlength="500"
            show-word-limit
            placeholder="选填，简要说明项目用途"
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submit">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>
