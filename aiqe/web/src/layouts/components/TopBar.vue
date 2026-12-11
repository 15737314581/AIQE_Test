<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useAuthStore } from '@/modules/auth/store'
import { useProjectStore } from '@/modules/project/store'
import { useAppStore } from '@/stores/app'
import { useTabsStore } from '@/stores/tabs'
import { useSettingsStore } from '@/stores/settings'
import { useChatDockStore } from '@/stores/chatDock'
import BrandMark from '@/components/BrandMark.vue'

const route = useRoute()
const router = useRouter()
const { state: authState, logout } = useAuthStore()
const app = useAppStore()
const tabs = useTabsStore()
const settings = useSettingsStore()
const projectStore = useProjectStore()
const chatDock = useChatDockStore()

/** 顶栏项目切换下拉：数据与项目中心共用 store */
const projects = computed(() => projectStore.state.projects)
const currentProjectId = computed(() => projectStore.state.current?.id ?? null)
const currentProjectName = computed(() => projectStore.state.current?.name || '未选择项目')

async function handleSwitchProject(id) {
  const target = projects.value.find((item) => item.id === id)
  if (!target || target.id === currentProjectId.value) return

  try {
    await ElMessageBox.confirm(`确定要切换到项目 ${target.name} 吗？`, '切换项目', {
      type: 'warning',
      confirmButtonText: '切换',
      cancelButtonText: '取消'
    })
  } catch {
    return
  }

  projectStore.setCurrent(target)
  ElMessage.success(`已切换到项目「${target.name}」`)
}

/** 顶栏只展示主标题，如平台名称「AIQE 测试管理平台」→ AIQE */
const brandHead = computed(() => {
  const full = settings.state.platformName || 'AIQE 测试管理平台'
  const index = full.indexOf(' ')
  return index > 0 ? full.slice(0, index) : full
})

/** 面包屑：首页 / 路由 meta.breadcrumb */
const crumbs = computed(() => route.meta.breadcrumb ?? (route.meta.title ? [route.meta.title] : []))

/** 顶栏「智能体中心」入口 */
function openAgentCenter() {
  router.push('/agent')
}

/** 顶栏「Skill 中心」入口 */
function openSkillCenter() {
  router.push('/skill')
}

/** 顶栏「MCP 中心」入口 */
function openMcpCenter() {
  router.push('/mcp')
}

/** 顶栏「模型中心」入口 */
function openModelCenter() {
  router.push('/model')
}

/** 顶栏「提示词中心」入口 */
function openPromptCenter() {
  router.push('/prompt-center')
}

/** 顶栏「知识库」入口 */
function openKnowledge() {
  router.push('/knowledge')
}

const menuOpen = ref(false)
const noticeOpen = ref(false)
const noticeRead = ref(false)
const isFullscreen = ref(false)

const notices = [
  { title: '每日数据快照已完成', desc: '本次共归档 128 条用例记录', time: '今天 06:00' },
  { title: '自动化任务执行完成', desc: 'auto-2048 通过率 96.4%', time: '18 分钟前' },
  { title: '缺陷 BUG-1024 待确认', desc: '订单状态不同步，请及时处理', time: '1 小时前' }
]

const hasUnread = computed(() => settings.state.notifyNew && !noticeRead.value)

const isLight = computed(() => settings.state.theme === 'light')

/** 深色 / 浅色切换，写回基础配置 */
function toggleTheme() {
  settings.save({ theme: isLight.value ? 'deep' : 'light' })
}

async function toggleFullscreen() {
  try {
    if (document.fullscreenElement) {
      await document.exitFullscreen()
    } else {
      await document.documentElement.requestFullscreen()
    }
  } catch {
    ElMessage.warning('当前浏览器不支持全屏')
  }
}

function syncFullscreen() {
  isFullscreen.value = !!document.fullscreenElement
}

function toggleNotices() {
  noticeOpen.value = !noticeOpen.value
  menuOpen.value = false
}

function readAll() {
  noticeRead.value = true
}

function onDocClick(event) {
  if (!event.target.closest('.user-menu')) menuOpen.value = false
  if (!event.target.closest('.notice-menu')) noticeOpen.value = false
}

function goProfile() {
  menuOpen.value = false
  router.push('/profile')
}

async function handleLogout() {
  menuOpen.value = false
  await logout()
  tabs.resetTabs()
  router.replace({ name: 'Login' })
  ElMessage.success('已安全退出')
}

onMounted(() => {
  document.addEventListener('click', onDocClick)
  document.addEventListener('fullscreenchange', syncFullscreen)
})

onBeforeUnmount(() => {
  document.removeEventListener('click', onDocClick)
  document.removeEventListener('fullscreenchange', syncFullscreen)
})
</script>

<template>
  <header class="topbar">
    <div class="topbar__left">
      <button
        class="icon-btn"
        type="button"
        :title="app.state.collapsed ? '展开菜单' : '收起菜单'"
        @click="app.toggleSidebar()"
      >
        <el-icon :size="18">
          <Expand v-if="app.state.collapsed" />
          <Fold v-else />
        </el-icon>
      </button>

      <div class="brand">
        <BrandMark />
        <div class="brand__name" :title="settings.state.platformName">{{ brandHead }}</div>
      </div>

      <nav class="topbar__crumb" aria-label="面包屑">
        <button type="button" class="crumb-link" @click="router.push('/workspace/dashboard')">首页</button>
        <template v-for="item in crumbs" :key="item">
          <span class="crumb-sep">/</span>
          <span class="crumb-current">{{ item }}</span>
        </template>
      </nav>
    </div>

    <div class="topbar__right">
      <button
        class="topbar-entry"
        :class="{ 'is-active': route.path === '/agent' }"
        type="button"
        title="智能体中心"
        data-testid="topbar-agent-entry"
        @click="openAgentCenter"
      >
        <el-icon :size="16"><Avatar /></el-icon>
        <span>智能体中心</span>
      </button>

      <button
        class="topbar-entry"
        :class="{ 'is-active': route.path === '/skill' }"
        type="button"
        title="Skill 中心"
        data-testid="topbar-skill-entry"
        @click="openSkillCenter"
      >
        <el-icon :size="16"><MagicStick /></el-icon>
        <span>Skill 中心</span>
      </button>

      <button
        class="topbar-entry"
        :class="{ 'is-active': route.path === '/mcp' }"
        type="button"
        title="MCP 中心"
        data-testid="topbar-mcp-entry"
        @click="openMcpCenter"
      >
        <el-icon :size="16"><Connection /></el-icon>
        <span>MCP 中心</span>
      </button>

      <button
        class="topbar-entry"
        :class="{ 'is-active': route.path === '/model' }"
        type="button"
        title="模型中心"
        data-testid="topbar-model-entry"
        @click="openModelCenter"
      >
        <el-icon :size="16"><Cpu /></el-icon>
        <span>模型中心</span>
      </button>

      <button
        class="topbar-entry"
        :class="{ 'is-active': route.path === '/prompt-center' }"
        type="button"
        title="提示词中心"
        data-testid="topbar-prompt-entry"
        @click="openPromptCenter"
      >
        <el-icon :size="16"><ChatLineSquare /></el-icon>
        <span>提示词中心</span>
      </button>

      <button
        class="topbar-entry"
        :class="{ 'is-active': route.path === '/knowledge' }"
        type="button"
        title="知识库"
        data-testid="topbar-knowledge-entry"
        @click="openKnowledge"
      >
        <el-icon :size="16"><Collection /></el-icon>
        <span>知识库</span>
      </button>

      <el-tooltip :content="chatDock.state.open ? '收起 AI 对话' : '打开 AI 对话'" placement="bottom">
        <button
          class="tool-btn"
          :class="{ 'is-active': chatDock.state.open }"
          type="button"
          data-testid="topbar-chat-toggle"
          @click="chatDock.toggle()"
        >
          <el-icon :size="18"><ChatDotRound /></el-icon>
        </button>
      </el-tooltip>

      <el-tooltip :content="isLight ? '切换到深色' : '切换到浅色'" placement="bottom">
        <button class="tool-btn" type="button" @click="toggleTheme">
          <el-icon :size="18">
            <Sunny v-if="isLight" />
            <Moon v-else />
          </el-icon>
        </button>
      </el-tooltip>

      <el-tooltip :content="isFullscreen ? '退出全屏' : '全屏'" placement="bottom">
        <button class="tool-btn" type="button" @click="toggleFullscreen">
          <el-icon :size="18"><FullScreen /></el-icon>
        </button>
      </el-tooltip>

      <div class="notice-menu">
        <el-tooltip content="消息" placement="bottom">
          <button class="tool-btn" type="button" @click.stop="toggleNotices">
            <el-icon :size="18"><Bell /></el-icon>
            <span v-if="hasUnread" class="tool-dot"></span>
          </button>
        </el-tooltip>

        <div v-if="noticeOpen" class="dropdown notice-dropdown">
          <div class="notice-head">
            <strong>消息通知</strong>
            <button type="button" class="link" @click="readAll">全部已读</button>
          </div>
          <ul class="notice-list">
            <li v-for="item in notices" :key="item.title">
              <p>{{ item.title }}</p>
              <span>{{ item.desc }}</span>
              <time>{{ item.time }}</time>
            </li>
          </ul>
        </div>
      </div>

      <el-dropdown trigger="click" @command="handleSwitchProject">
        <button class="project-switch" type="button" title="切换当前项目">
          <span class="project-switch__dot"></span>
          <span class="project-switch__name">{{ currentProjectName }}</span>
          <el-icon class="project-switch__caret" :size="14"><ArrowDown /></el-icon>
        </button>

        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item
              v-for="project in projects"
              :key="project.id"
              :command="project.id"
              :disabled="project.id === currentProjectId"
            >
              <span class="project-switch__option">{{ project.name }}</span>
              <span v-if="project.isDefault" class="project-switch__flag">默认</span>
            </el-dropdown-item>
            <el-dropdown-item v-if="!projects.length" disabled>暂无可用项目</el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>

      <div class="user-menu">
        <button
          class="user-chip"
          :class="{ 'is-open': menuOpen }"
          type="button"
          @click.stop="menuOpen = !menuOpen; noticeOpen = false"
        >
          <span class="avatar avatar--user">{{ (authState.user?.nickname || 'U').slice(0, 1) }}</span>
          <span class="user-chip__name">{{ authState.user?.nickname || '未登录' }}</span>
          <el-icon class="user-chip__chev" :size="14"><ArrowDown /></el-icon>
        </button>

        <div v-if="menuOpen" class="dropdown">
          <button class="dropdown__item" type="button" @click="goProfile">
            <el-icon><User /></el-icon>个人中心
          </button>
          <div class="dropdown__divider"></div>
          <button class="dropdown__item dropdown__item--danger" type="button" @click="handleLogout">
            <el-icon><SwitchButton /></el-icon>退出登录
          </button>
        </div>
      </div>
    </div>
  </header>
</template>
