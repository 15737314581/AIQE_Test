<template>
  <div class="page">
    <PageHeader
      title="Skill 中心"
      subtitle="管理当前项目工作空间 .aiqe/skills 下的技能包，每个 Skill 是一个包含 SKILL.md 的目录。"
      inline-subtitle
    >
      <span class="badge badge--ok">
        <i class="badge__dot"></i>
        当前项目：{{ projectName }}
      </span>
    </PageHeader>

    <div class="skill-stat">
      <div class="skill-stat__icon">
        <el-icon :size="22"><MagicStick /></el-icon>
      </div>
      <div>
        <div class="skill-stat__label">Skill 总数</div>
        <div class="skill-stat__value">{{ total }}</div>
      </div>
      <div class="skill-stat__hint">
        存放位置
        <code>{{ skillsPath }}</code>
      </div>
    </div>

    <div class="panel skill-panel">
      <div class="toolbar">
        <span class="toolbar__title">Skill 列表</span>
        <span class="toolbar__spacer"></span>
        <el-button :loading="loading" :disabled="!projectId" @click="load">
          <el-icon><Refresh /></el-icon>
          刷新
        </el-button>
        <el-button type="primary" :disabled="!projectId" @click="openCreate">
          <el-icon><Plus /></el-icon>
          新增 Skill
        </el-button>
        <el-button :disabled="!projectId || uploading" :loading="uploading" @click="pickZip">
          <el-icon><Upload /></el-icon>
          上传技能包
        </el-button>
        <input
          ref="fileInput"
          class="hidden-input"
          type="file"
          accept=".zip,application/zip"
          @change="handleZipChange"
        />
      </div>

      <div v-if="!projectId" class="skill-empty">
        <el-empty description="请先在顶栏选择项目，再管理该项目的 Skill" />
      </div>
      <div v-else v-loading="loading" class="skill-body">
        <el-empty
          v-if="!skills.length && !loading"
          description="当前项目还没有 Skill，点击「新增 Skill」创建"
        />
        <div v-else class="skill-grid">
          <article v-for="skill in skills" :key="skill.dirName" class="skill-card">
            <div class="skill-card__head">
              <span class="skill-card__icon">
                <el-icon :size="16"><MagicStick /></el-icon>
              </span>
              <span class="skill-card__name" :title="skill.name">{{ skill.name }}</span>
            </div>
            <p class="skill-card__desc">{{ skill.description || '暂无说明' }}</p>
            <div class="skill-card__meta">更新于 {{ skill.updatedAt || '—' }}</div>
            <div class="skill-card__actions">
              <el-button size="small" plain @click="openView(skill)">查看</el-button>
              <el-button size="small" plain type="danger" @click="handleDelete(skill)">
                删除
              </el-button>
            </div>
          </article>
        </div>
      </div>
    </div>

    <el-dialog v-model="createVisible" title="新增 Skill" width="620px" append-to-body>
      <el-form ref="formRef" :model="form" :rules="rules" label-width="86px">
        <el-form-item label="名称" prop="name">
          <el-input
            v-model="form.name"
            maxlength="64"
            show-word-limit
            placeholder="必填，作为目录名，例如 代码审查助手"
          />
        </el-form-item>
        <el-form-item label="描述" prop="description">
          <el-input
            v-model="form.description"
            type="textarea"
            :rows="2"
            maxlength="500"
            show-word-limit
            placeholder="简要说明这个 Skill 的用途"
          />
        </el-form-item>
        <el-form-item label="内容" prop="content">
          <el-input
            v-model="form.content"
            type="textarea"
            :rows="10"
            maxlength="20000"
            placeholder="SKILL.md 的 Markdown 正文，例如使用说明、步骤、示例"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitCreate">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="viewVisible"
      :title="viewSkill.name ? `查看 Skill · ${viewSkill.name}` : '查看 Skill'"
      width="720px"
      append-to-body
    >
      <div class="skill-view">
        <div class="skill-view__meta">
          <span>{{ viewSkill.description || '暂无说明' }}</span>
          <span class="mono muted">更新于 {{ viewSkill.updatedAt || '—' }}</span>
        </div>
        <pre class="skill-view__content">{{ viewSkill.content || '（SKILL.md 正文为空）' }}</pre>
      </div>
      <template #footer>
        <el-button @click="viewVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import PageHeader from '@/components/PageHeader.vue'
import { useProjectStore } from '@/modules/project/store'
import {
  createSkill,
  deleteSkill,
  getSkill,
  listSkills,
  uploadSkillPack
} from '../services/skillService'

const projectStore = useProjectStore()
const projectId = computed(() => projectStore.state.current?.id ?? null)
const projectName = computed(() => projectStore.state.current?.name || '未选择项目')
const skillsPath = computed(() => '.aiqe/skills/')

const loading = ref(false)
const uploading = ref(false)
const saving = ref(false)
const skills = ref([])
const total = ref(0)

const createVisible = ref(false)
const viewVisible = ref(false)
const viewSkill = ref({})
const formRef = ref(null)
const fileInput = ref(null)
const form = reactive({ name: '', description: '', content: '' })

const rules = {
  name: [
    { required: true, message: '请输入 Skill 名称', trigger: 'blur' },
    { max: 64, message: '名称不能超过 64 位', trigger: 'blur' },
    {
      validator: (rule, value, callback) => {
        const text = (value || '').trim()
        if (!text) return callback()
        if (/[\\/:*?"<>|]/.test(text) || text.includes('..') || text.startsWith('.')) {
          return callback(new Error('名称不能包含 \\ / : * ? " < > |，且不能以点开头'))
        }
        callback()
      },
      trigger: 'blur'
    }
  ]
}

async function load() {
  if (!projectId.value) {
    skills.value = []
    total.value = 0
    return
  }
  loading.value = true
  try {
    const data = await listSkills(projectId.value)
    skills.value = data.items
    total.value = data.total
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    loading.value = false
  }
}

function openCreate() {
  form.name = ''
  form.description = ''
  form.content = ''
  createVisible.value = true
  formRef.value?.clearValidate()
}

async function submitCreate() {
  try {
    await formRef.value.validate()
  } catch {
    return
  }
  saving.value = true
  try {
    await createSkill({
      projectId: projectId.value,
      name: form.name.trim(),
      description: form.description,
      content: form.content
    })
    ElMessage.success('Skill 已创建')
    createVisible.value = false
    await load()
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    saving.value = false
  }
}

function pickZip() {
  fileInput.value?.click()
}

async function handleZipChange(event) {
  const file = event.target.files?.[0]
  event.target.value = ''
  if (!file) return
  if (!file.name.toLowerCase().endsWith('.zip')) {
    ElMessage.warning('仅支持 .zip 格式的技能包')
    return
  }
  uploading.value = true
  try {
    const data = await uploadSkillPack(projectId.value, file)
    ElMessage.success(`已导入 ${(data?.created || []).length} 个 Skill`)
    await load()
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    uploading.value = false
  }
}

async function openView(skill) {
  try {
    viewSkill.value = await getSkill(projectId.value, skill.dirName)
    viewVisible.value = true
  } catch (error) {
    ElMessage.error(error.message)
  }
}

async function handleDelete(skill) {
  try {
    await ElMessageBox.confirm(
      `删除后将移除整个目录 .aiqe/skills/${skill.dirName}，且无法恢复，是否继续？`,
      '删除 Skill',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' }
    )
  } catch {
    return
  }
  try {
    await deleteSkill(projectId.value, skill.dirName)
    ElMessage.success('Skill 已删除')
    await load()
  } catch (error) {
    ElMessage.error(error.message)
  }
}

watch(projectId, load)
onMounted(load)
</script>

<style scoped>
.skill-stat {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 18px 22px;
  margin-bottom: 16px;
  border: 1px solid var(--line);
  border-radius: var(--radius-lg);
  background: var(--surface);
}

.skill-stat__icon {
  display: grid;
  place-items: center;
  width: 44px;
  height: 44px;
  border-radius: 12px;
  color: var(--accent);
  background: var(--accent-soft, rgba(0, 200, 255, 0.12));
}

.skill-stat__label {
  font-size: 12.5px;
  color: var(--text-3);
}

.skill-stat__value {
  font-family: var(--font-mono);
  font-size: 28px;
  font-weight: 700;
  line-height: 1.2;
  color: var(--text);
}

.skill-stat__hint {
  margin-left: auto;
  font-size: 12.5px;
  color: var(--text-3);
}

.skill-stat__hint code {
  margin-left: 4px;
  font-family: var(--font-mono);
  color: var(--text-2);
}

.skill-panel {
  padding: 18px 20px 22px;
}

.skill-body {
  min-height: 180px;
}

.skill-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 14px;
}

.skill-card {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 16px;
  border: 1px solid var(--line);
  border-radius: var(--radius-lg);
  background: var(--surface-2);
  transition: border-color 0.2s ease;
}

.skill-card:hover {
  border-color: var(--accent);
}

.skill-card__head {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.skill-card__icon {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  flex-shrink: 0;
  border-radius: 8px;
  color: var(--accent);
  background: var(--accent-soft, rgba(0, 200, 255, 0.12));
}

.skill-card__name {
  overflow: hidden;
  font-size: 14.5px;
  font-weight: 600;
  color: var(--text);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.skill-card__desc {
  display: -webkit-box;
  overflow: hidden;
  min-height: 40px;
  margin: 0;
  font-size: 13px;
  line-height: 1.55;
  color: var(--text-2);
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.skill-card__meta {
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--text-3);
}

.skill-card__actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  padding-top: 6px;
  border-top: 1px dashed var(--line);
}

.skill-empty {
  padding: 16px 0;
}

.hidden-input {
  display: none;
}

.skill-view__meta {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 12px;
  font-size: 13px;
  color: var(--text-2);
}

.skill-view__content {
  max-height: 52vh;
  overflow: auto;
  margin: 0;
  padding: 14px 16px;
  border: 1px solid var(--line);
  border-radius: var(--radius-lg);
  background: var(--bg-deep);
  font-family: var(--font-mono);
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--text);
  white-space: pre-wrap;
  word-break: break-word;
  overscroll-behavior: contain;
}
</style>
