<script setup>
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import PageHeader from '@/components/PageHeader.vue'
import { useProjectStore } from '@/modules/project/store'
import EnvVarDialog from '../components/EnvVarDialog.vue'
import { createEnv, deleteEnv, queryEnvs, setDefaultEnv, toggleEnv } from '../services/envService'

defineOptions({ name: 'TestEnvConfig' })

const projectStore = useProjectStore()

/** 环境按项目隔离，切换项目后重新拉取 */
const projectId = computed(() => projectStore.state.current?.id ?? null)
const projectName = computed(() => projectStore.state.current?.name ?? '')
const subtitle = computed(() =>
  projectName.value
    ? `当前项目「${projectName.value}」；环境以「文件夹 + meta.yaml」存放在工作空间 AI-环境变量 下。`
    : '每个项目独立维护一套测试环境，请先在项目中心选择项目。'
)

const loading = ref(false)
const envs = ref([])

async function loadEnvs() {
  if (!projectId.value) {
    envs.value = []
    return
  }
  loading.value = true
  try {
    envs.value = await queryEnvs(projectId.value)
  } catch (err) {
    ElMessage.error(err.message || '环境列表加载失败')
  } finally {
    loading.value = false
  }
}

watch(projectId, loadEnvs)
onMounted(loadEnvs)

/* ---------- 新增环境 ---------- */

const dialogVisible = ref(false)
const formRef = ref(null)
const form = reactive({ key: '', name: '', description: '' })

const rules = {
  key: [
    { required: true, message: '请输入环境标识', trigger: 'blur' },
    {
      pattern: /^[A-Za-z]+$/,
      message: '仅允许英文字母，将作为文件名',
      trigger: 'blur'
    },
    { max: 50, message: '环境标识长度不能超过 50 位', trigger: 'blur' }
  ],
  name: [
    { required: true, message: '请输入环境名称', trigger: 'blur' },
    { max: 50, message: '环境名称长度不能超过 50 位', trigger: 'blur' }
  ],
  description: [{ max: 500, message: '用途说明长度不能超过 500 位', trigger: 'blur' }]
}

function openCreate() {
  Object.assign(form, { key: '', name: '', description: '' })
  dialogVisible.value = true
  nextTick(() => formRef.value?.clearValidate())
}

async function submit() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  try {
    await createEnv(projectId.value, { ...form })
    ElMessage.success('环境已创建')
    dialogVisible.value = false
    loadEnvs()
  } catch (err) {
    ElMessage.error(err.message || '环境创建失败')
  }
}

/* ---------- 卡片操作 ---------- */

async function handleSetDefault(env) {
  try {
    await setDefaultEnv(projectId.value, env.key)
    ElMessage.success(`已将「${env.name}」设为默认环境`)
    loadEnvs()
  } catch (err) {
    ElMessage.error(err.message || '设置默认环境失败')
  }
}

async function handleToggle(env) {
  if (env.isDefault) {
    ElMessage.warning('默认环境不能禁用')
    return
  }
  try {
    await toggleEnv(projectId.value, env.key)
    ElMessage.success(`环境「${env.name}」已${env.enabled ? '禁用' : '启用'}`)
    loadEnvs()
  } catch (err) {
    ElMessage.error(err.message || '环境状态切换失败')
  }
}

/** 删除环境：默认环境不可删除，删除时一并移除该环境目录与变量配置 */
async function handleDelete(env) {
  if (env.isDefault) {
    ElMessage.warning('默认环境不允许删除')
    return
  }

  try {
    await ElMessageBox.confirm(
      `确定删除环境「${env.name}」？该环境目录及变量配置将一并删除。`,
      '删除确认',
      { confirmButtonText: '删除', cancelButtonText: '取消', type: 'warning' }
    )
  } catch {
    return
  }

  try {
    await deleteEnv(projectId.value, env.key)
    ElMessage.success(`环境「${env.name}」已删除`)
    loadEnvs()
  } catch (err) {
    ElMessage.error(err.message || '环境删除失败')
  }
}

/* ---------- 环境变量 ---------- */

const varVisible = ref(false)
const activeEnv = ref(null)

function openVariables(env) {
  activeEnv.value = env
  varVisible.value = true
}

/** 变量增删会改变变量数量，关闭弹窗后刷新卡片统计 */
function handleVarsChanged() {
  loadEnvs()
}
</script>

<template>
  <div class="page">
    <PageHeader title="AI-环境配置" :subtitle="subtitle">
      <el-button :disabled="!projectId" :loading="loading" @click="loadEnvs">
        <el-icon><Refresh /></el-icon>
        刷新
      </el-button>
      <el-button type="primary" :disabled="!projectId" @click="openCreate">
        <el-icon><Plus /></el-icon>
        新增环境
      </el-button>
    </PageHeader>

    <div v-if="!projectId" class="panel">
      <div class="empty">
        <span class="empty__icon">
          <el-icon :size="20"><Tools /></el-icon>
        </span>
        <strong>NO PROJECT</strong>
        <span>请先在项目中心选择当前项目，再配置测试环境。</span>
      </div>
    </div>

    <div v-else v-loading="loading" class="env-grid">
      <article v-for="env in envs" :key="env.key" class="env-card">
        <div class="env-card__head">
          <span class="env-card__icon">
            <el-icon :size="20"><Connection /></el-icon>
          </span>
          <div class="env-card__title">
            <h3 :title="env.name">{{ env.name }}</h3>
            <span class="mono env-card__key">{{ env.key }}</span>
          </div>
          <div class="env-card__tags">
            <span v-if="env.isDefault" class="env-tag env-tag--default">默认</span>
            <span v-if="!env.enabled" class="env-tag env-tag--off">已禁用</span>
          </div>
        </div>

        <p class="env-card__desc">{{ env.description || '暂无用途说明' }}</p>

        <div class="env-card__meta">
          <span class="mono">VARS {{ env.variableCount }}</span>
          <span class="mono">{{ env.key }}/meta.yaml</span>
        </div>

        <div class="env-card__actions">
          <el-button
            size="small"
            plain
            :disabled="env.isDefault"
            @click="handleSetDefault(env)"
          >
            设为默认
          </el-button>
          <el-button size="small" plain :disabled="env.isDefault" @click="handleToggle(env)">
            {{ env.enabled ? '禁用' : '启用' }}
          </el-button>
          <el-button size="small" type="primary" plain @click="openVariables(env)">
            环境变量配置
          </el-button>
          <el-button size="small" type="danger" plain :disabled="env.isDefault" @click="handleDelete(env)">
            删除
          </el-button>
        </div>
      </article>
    </div>

    <div v-if="projectId && !loading && !envs.length" class="panel">
      <div class="empty">
        <span class="empty__icon">
          <el-icon :size="20"><Connection /></el-icon>
        </span>
        <strong>NO ENV</strong>
        <span>暂无环境，点击右上角「新增环境」开始配置。</span>
      </div>
    </div>

    <el-dialog v-model="dialogVisible" title="新增环境" width="520px" append-to-body>
      <el-form ref="formRef" :model="form" :rules="rules" label-position="top">
        <el-form-item label="环境标识（Key）" prop="key">
          <el-input
            v-model="form.key"
            maxlength="50"
            placeholder="例如 dev、test、stage"
            spellcheck="false"
          />
          <p class="dialog-hint">仅允许英文字母，将作为文件名；创建后不可修改。</p>
        </el-form-item>
        <el-form-item label="环境名称" prop="name">
          <el-input v-model="form.name" maxlength="50" placeholder="例如 开发环境" />
        </el-form-item>
        <el-form-item label="用途说明" prop="description">
          <el-input
            v-model="form.description"
            type="textarea"
            :rows="3"
            maxlength="500"
            show-word-limit
            placeholder="选填，简要说明该环境的用途"
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submit">保存</el-button>
      </template>
    </el-dialog>

    <EnvVarDialog
      v-if="activeEnv"
      v-model:visible="varVisible"
      :project-id="projectId"
      :env="activeEnv"
      @changed="handleVarsChanged"
    />
  </div>
</template>
