<template>
  <div class="page skill-detail">
    <PageHeader
      title="Skill 详情"
      subtitle="查看并编辑当前项目的 SKILL.md，保存后立即写回工作空间。"
      inline-subtitle
    />

    <div class="detail-stat">
      <span class="detail-stat__label">当前项目 Skill 总数</span>
      <span class="detail-stat__value">{{ total }}</span>
      <span class="detail-stat__hint">
        存放位置 <code>.aiqe/skills/{{ route.params.name }}/</code>
      </span>
    </div>

    <div v-loading="loading" class="detail-stack">
      <template v-if="notFound">
        <section class="detail-section">
          <el-empty description="Skill 不存在或已被删除" />
        </section>
      </template>

      <template v-else>
        <section class="detail-section">
          <header class="detail-section__head" @click="infoOpen = !infoOpen">
            <el-icon class="detail-section__icon"><InfoFilled /></el-icon>
            <span class="detail-section__title">基本信息</span>
            <span class="detail-section__chip mono">{{ skill.name || route.params.name }}</span>
            <span class="detail-section__spacer"></span>
            <el-button
              type="primary"
              size="small"
              class="detail-save-btn"
              :loading="saving"
              :disabled="!dirty"
              @click.stop="save"
            >
              保存
            </el-button>
            <el-button size="small" @click.stop="goBack">返回列表</el-button>
            <el-icon class="detail-section__arrow" :class="{ 'is-open': infoOpen }">
              <ArrowRight />
            </el-icon>
          </header>

          <div v-show="infoOpen" class="detail-section__body info-grid">
            <label class="info-item">
              <span class="info-item__label">名称</span>
              <el-input :model-value="skill.name || route.params.name" disabled />
            </label>
            <label class="info-item">
              <span class="info-item__label">目录</span>
              <el-input
                :model-value="`.aiqe/skills/${route.params.name}/`"
                class="mono"
                disabled
              />
            </label>
            <label class="info-item info-item--full">
              <span class="info-item__label">说明</span>
              <el-input
                v-model="description"
                maxlength="500"
                show-word-limit
                placeholder="简要说明这个 Skill 的用途"
              />
            </label>
            <div class="info-item info-item--full info-item--meta">
              <span>更新时间：<b class="mono">{{ skill.updatedAt || '—' }}</b></span>
              <span v-if="dirty" class="badge badge--warn">有未保存修改</span>
              <span v-else class="badge badge--ok">已保存</span>
            </div>
          </div>
        </section>

        <section class="detail-section">
          <header class="detail-section__head detail-section__head--static">
            <el-icon class="detail-section__icon"><Document /></el-icon>
            <span class="detail-section__title">SKILL.md 正文</span>
            <span class="detail-section__spacer"></span>
            <div class="mode-switch">
              <button
                type="button"
                :class="{ 'is-active': mode === 'edit' }"
                @click="mode = 'edit'"
              >
                编辑
              </button>
              <button
                type="button"
                :class="{ 'is-active': mode === 'preview' }"
                @click="mode = 'preview'"
              >
                预览
              </button>
            </div>
          </header>

          <div class="editor-body" :class="{ 'editor-body--preview': mode === 'preview' }">
            <div v-show="mode === 'edit'" class="editor-pane">
              <el-input
                ref="editorRef"
                v-model="content"
                type="textarea"
                :rows="22"
                maxlength="20000"
                resize="none"
                placeholder="在此编辑 SKILL.md 的 Markdown 正文"
                class="editor-pane__input"
              />
            </div>
            <div class="preview-pane skill-md" v-html="previewHtml"></div>
          </div>

          <footer class="editor-foot">
            <span class="mono">{{ content.length }} 字符</span>
            <span class="muted">
              根目录建议（<code>.aiqe/skills/&lt;名称&gt;/</code>），创建后不可修改
            </span>
          </footer>
        </section>

        <section class="detail-section">
          <header class="detail-section__head" @click="fullOpen = !fullOpen">
            <el-icon class="detail-section__icon"><Tickets /></el-icon>
            <span class="detail-section__title">SKILL.md 全文（含 frontmatter）</span>
            <span class="detail-section__spacer"></span>
            <el-icon class="detail-section__arrow" :class="{ 'is-open': fullOpen }">
              <ArrowRight />
            </el-icon>
          </header>
          <pre v-show="fullOpen" class="full-text">{{ fullText }}</pre>
        </section>
      </template>
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import PageHeader from '@/components/PageHeader.vue'
import { useProjectStore } from '@/modules/project/store'
import { getSkill, listSkills, updateSkill } from '../services/skillService'
import { renderSkillMarkdown } from '../utils/markdown'

const route = useRoute()
const router = useRouter()
const projectStore = useProjectStore()
const projectId = computed(() => projectStore.state.current?.id ?? null)

const loading = ref(false)
const saving = ref(false)
const notFound = ref(false)
const total = ref(0)
const skill = ref({})
const content = ref('')
const description = ref('')
const original = ref({ content: '', description: '' })
const editorRef = ref(null)
const infoOpen = ref(false)
const fullOpen = ref(false)
const mode = ref('edit')

const dirty = computed(
  () =>
    content.value !== original.value.content || description.value !== original.value.description
)
const previewHtml = computed(() => renderSkillMarkdown(content.value))
const fullText = computed(() => {
  const name = skill.value.name || route.params.name
  return [
    '---',
    `name: ${JSON.stringify(name)}`,
    `description: ${JSON.stringify(description.value)}`,
    '---',
    '',
    content.value
  ].join('\n')
})

async function load() {
  if (!projectId.value) {
    notFound.value = true
    return
  }
  loading.value = true
  notFound.value = false
  try {
    const [detail, list] = await Promise.all([
      getSkill(projectId.value, route.params.name),
      listSkills(projectId.value)
    ])
    skill.value = detail
    content.value = detail.content || ''
    description.value = detail.description || ''
    original.value = { content: content.value, description: description.value }
    total.value = list.total
    // 内容回填后把编辑框复位到开头，避免浏览器/聚焦把光标落到文末
    await nextTick()
    resetEditorScroll(route.query.edit === '1')
  } catch (error) {
    notFound.value = true
    ElMessage.error(error.message)
  } finally {
    loading.value = false
  }
}

/** 编辑器滚动与光标复位到起始位置；需要时聚焦编辑器 */
function resetEditorScroll(focus = false) {
  const textarea =
    editorRef.value?.textarea || editorRef.value?.$el?.querySelector('textarea')
  if (!textarea) return
  textarea.scrollTop = 0
  if (focus) {
    textarea.focus()
    textarea.setSelectionRange(0, 0)
    textarea.scrollTop = 0
  }
}

async function save() {
  saving.value = true
  try {
    const updated = await updateSkill(
      projectId.value,
      route.params.name,
      content.value,
      description.value
    )
    skill.value = updated
    content.value = updated.content || ''
    description.value = updated.description || ''
    original.value = { content: content.value, description: description.value }
    ElMessage.success('SKILL.md 已保存')
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    saving.value = false
  }
}

function goBack() {
  router.push('/skill')
}

watch(() => [projectId.value, route.params.name], load)
onMounted(load)
</script>

<style scoped>
.skill-detail {
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.detail-stat {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 16px;
  margin-bottom: 14px;
  border: 1px solid var(--line);
  border-radius: var(--radius-lg);
  background: var(--surface);
  font-size: 13px;
  color: var(--text-2);
}

.detail-stat__label {
  color: var(--text-3);
}

.detail-stat__value {
  font-family: var(--font-mono);
  font-size: 20px;
  font-weight: 700;
  color: var(--text);
}

.detail-stat__hint {
  margin-left: auto;
  color: var(--text-3);
}

.detail-stat__hint code,
.editor-foot code {
  font-family: var(--font-mono);
  color: var(--text-2);
}

.detail-stack {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-height: 0;
}

.detail-section {
  border: 1px solid var(--line);
  border-radius: var(--radius-lg);
  background: var(--surface);
  overflow: hidden;
}

.detail-section__head {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 12px 16px;
  cursor: pointer;
  user-select: none;
  transition: background 0.2s ease;
}

.detail-section__head:hover {
  background: var(--surface-2);
}

.detail-section__head--static {
  cursor: default;
}

.detail-section__icon {
  color: var(--accent);
}

.detail-section__title {
  font-size: 14px;
  font-weight: 600;
  color: var(--text);
}

.detail-section__chip {
  padding: 2px 9px;
  border: 1px solid var(--line);
  border-radius: 999px;
  font-size: 12px;
  color: var(--text-2);
}

.detail-section__spacer {
  flex: 1;
}

.detail-section__arrow {
  color: var(--text-3);
  transition: transform 0.2s ease;
}

.detail-section__arrow.is-open {
  transform: rotate(90deg);
}

.detail-section__body {
  padding: 4px 16px 18px;
  border-top: 1px solid var(--line);
}

/* 保存按钮提高对比度：亮色主色底 + 深色文字 */
.detail-save-btn {
  --el-button-bg-color: var(--accent);
  --el-button-border-color: var(--accent);
  --el-button-text-color: #04131c;
  --el-button-hover-bg-color: var(--accent);
  --el-button-hover-border-color: var(--accent);
  --el-button-hover-text-color: #04131c;
  font-weight: 600;
  color: #04131c !important;
}

.detail-save-btn.is-disabled,
.detail-save-btn.is-disabled:hover {
  border-color: var(--line) !important;
  background: var(--surface-2) !important;
  color: var(--text-3) !important;
}

.info-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px 18px;
  padding-top: 16px;
}

.info-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.info-item--full {
  grid-column: 1 / -1;
}

.info-item__label {
  font-size: 12.5px;
  color: var(--text-3);
}

.info-item--meta {
  flex-direction: row;
  align-items: center;
  gap: 12px;
  font-size: 13px;
  color: var(--text-2);
}

.mode-switch {
  display: inline-flex;
  padding: 2px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--bg-deep);
}

.mode-switch button {
  padding: 4px 14px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  font-size: 12.5px;
  color: var(--text-2);
  cursor: pointer;
  transition: all 0.2s ease;
}

.mode-switch button.is-active {
  background: var(--accent);
  color: var(--on-accent, #04131c);
}

.editor-body {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  height: 62vh;
  border-top: 1px solid var(--line);
}

.editor-body--preview {
  grid-template-columns: minmax(0, 1fr);
}

.editor-pane,
.preview-pane {
  min-height: 0;
  overflow: auto;
  overscroll-behavior: contain;
}

.editor-pane {
  border-right: 1px solid var(--line);
}

.editor-pane__input :deep(textarea) {
  height: 62vh;
  padding: 16px;
  border: 0;
  border-radius: 0;
  background: transparent;
  font-family: var(--font-mono);
  font-size: 12.5px;
  line-height: 1.75;
  color: var(--text);
}

.preview-pane {
  height: 100%;
  padding: 18px 22px;
}

.editor-foot {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  padding: 10px 16px;
  border-top: 1px solid var(--line);
  font-size: 12.5px;
  color: var(--text-3);
}

.full-text {
  max-height: 46vh;
  overflow: auto;
  margin: 0;
  padding: 16px;
  border-top: 1px solid var(--line);
  background: var(--bg-deep);
  font-family: var(--font-mono);
  font-size: 12.5px;
  line-height: 1.75;
  color: var(--text-2);
  white-space: pre-wrap;
  word-break: break-word;
  overscroll-behavior: contain;
}

/* Markdown 预览排版 */
.skill-md :deep(h1),
.skill-md :deep(h2),
.skill-md :deep(h3),
.skill-md :deep(h4) {
  margin: 18px 0 10px;
  font-weight: 700;
  line-height: 1.35;
  color: var(--text);
}

.skill-md :deep(h1) {
  margin-top: 4px;
  font-size: 22px;
}

.skill-md :deep(h2) {
  font-size: 18px;
}

.skill-md :deep(h3) {
  font-size: 15.5px;
}

.skill-md :deep(p) {
  margin: 8px 0;
  font-size: 13.5px;
  line-height: 1.8;
  color: var(--text-2);
}

.skill-md :deep(ul),
.skill-md :deep(ol) {
  margin: 8px 0;
  padding-left: 22px;
  font-size: 13.5px;
  line-height: 1.8;
  color: var(--text-2);
}

.skill-md :deep(li) {
  margin: 4px 0;
}

.skill-md :deep(hr) {
  margin: 16px 0;
  border: 0;
  border-top: 1px solid var(--line);
}

.skill-md :deep(blockquote) {
  margin: 10px 0;
  padding: 8px 12px;
  border-left: 3px solid var(--accent);
  background: var(--bg-deep);
  font-size: 13px;
  line-height: 1.75;
  color: var(--text-2);
  white-space: pre-wrap;
}

.skill-md :deep(.skill-md__code) {
  padding: 1px 5px;
  border-radius: 4px;
  background: var(--bg-deep);
  font-family: var(--font-mono);
  font-size: 12.5px;
  color: var(--accent);
}

.skill-md :deep(.skill-md__block) {
  margin: 10px 0;
  padding: 12px 14px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--bg-deep);
  overflow: auto;
  font-family: var(--font-mono);
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--text-2);
}

.skill-md :deep(table) {
  width: 100%;
  margin: 10px 0;
  border-collapse: collapse;
  font-size: 13px;
  color: var(--text-2);
}

.skill-md :deep(th),
.skill-md :deep(td) {
  padding: 7px 10px;
  border: 1px solid var(--line);
  text-align: left;
}

.skill-md :deep(th) {
  background: var(--surface-2);
  color: var(--text);
}

.skill-md :deep(a) {
  color: var(--accent);
  text-decoration: none;
}

@media (max-width: 1080px) {
  .editor-body {
    grid-template-columns: minmax(0, 1fr);
    height: auto;
    max-height: none;
  }

  .editor-pane {
    border-right: 0;
    border-bottom: 1px solid var(--line);
  }

  .editor-pane__input :deep(textarea) {
    height: 40vh;
  }

  .preview-pane {
    height: auto;
    max-height: 60vh;
  }

  .info-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
