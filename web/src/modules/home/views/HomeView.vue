<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/modules/auth/store'
import { useSettingsStore } from '@/stores/settings'
import { getUserCount } from '@/modules/system/services/userService'

defineOptions({ name: 'Home' })

const router = useRouter()
const { state: authState } = useAuthStore()
const settings = useSettingsStore()

const metrics = [
  { label: '测试用例', value: 128, icon: 'Document', tone: 'cyan' },
  { label: '已通过', value: 112, icon: 'CircleCheck', tone: 'green' },
  { label: '失败', value: 12, icon: 'Warning', tone: 'amber' },
  { label: '阻塞', value: 4, icon: 'CircleClose', tone: 'red' }
]

const quickEntries = [
  { title: '用户管理', desc: '系统用户的增删改查', route: '/system/user', icon: 'UserFilled' },
  { title: '菜单示例', desc: '演示二级菜单与页签跳转', route: '/demo/menu', icon: 'Menu' },
  { title: '个人中心', desc: '查看与修改个人信息', route: '/profile', icon: 'User' },
  { title: '系统设置', desc: '平台基础配置演示', route: '/settings', icon: 'Setting' }
]

const userCount = ref(0)
const now = ref('')

function tick() {
  const d = new Date()
  const pad = (n) => String(n).padStart(2, '0')
  now.value = `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(
    d.getHours()
  )}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`
}

let timer = null

onMounted(() => {
  tick()
  timer = setInterval(tick, 1000)
  userCount.value = 0
  getUserCount()
    .then((total) => {
      userCount.value = total
    })
    .catch(() => {})
})

onBeforeUnmount(() => {
  clearInterval(timer)
})

const welcomeName = computed(() => authState.user?.nickname || '管理员')
</script>

<template>
  <div class="page dashboard">
    <section class="welcome">
      <h1>欢迎回来，{{ welcomeName }}</h1>
      <p>
        这是 {{ settings.state.platformName }} 演示版本（Vue 3 + Element Plus），今天也要元气满满地写测试哦～
      </p>
    </section>

    <div class="metric-grid">
      <article
        v-for="item in metrics"
        :key="item.label"
        class="metric"
        :class="`metric--${item.tone}`"
      >
        <span class="metric__icon">
          <el-icon :size="22"><component :is="item.icon" /></el-icon>
        </span>
        <div class="metric__meta">
          <strong>{{ item.value }}</strong>
          <span>{{ item.label }}</span>
        </div>
      </article>
    </div>

    <div class="dash-grid">
      <section class="panel">
        <div class="panel__head">
          <h3>系统状态</h3>
        </div>
        <div class="panel__body">
          <dl class="sys-rows">
            <div><dt>platform</dt><dd>AIQE V2.0.0</dd></div>
            <div><dt>status</dt><dd class="is-ok"><i></i>RUNNING</dd></div>
            <div><dt>stack</dt><dd>Vue 3 + Element Plus</dd></div>
            <div><dt>storage</dt><dd class="is-ok">localStorage OK</dd></div>
            <div><dt>currentUser</dt><dd>{{ authState.user?.username }}</dd></div>
            <div><dt>userCount</dt><dd>{{ userCount }}</dd></div>
            <div><dt>time</dt><dd class="mono">{{ now }}</dd></div>
          </dl>
        </div>
      </section>

      <section class="panel">
        <div class="panel__head">
          <h3>常用功能</h3>
        </div>
        <div class="panel__body">
          <div class="quick-grid">
            <button
              v-for="entry in quickEntries"
              :key="entry.route"
              class="quick-card"
              type="button"
              @click="router.push(entry.route)"
            >
              <span class="quick-card__icon">
                <el-icon :size="20"><component :is="entry.icon" /></el-icon>
              </span>
              <strong>{{ entry.title }}</strong>
              <span>{{ entry.desc }}</span>
            </button>
          </div>
        </div>
      </section>
    </div>

    <section class="panel about-panel">
      <div class="panel__head">
        <h3>关于本演示</h3>
      </div>
      <div class="panel__body">
        <p class="about-text">
          本页面是演示项目，使用 Vue 3 + Vite + Element Plus 重构。通过 keep-alive + 自定义页签系统实现多页面切换；
          通过模块自动注册实现高内聚低耦合，新增业务模块不需要改动已有代码。
        </p>
      </div>
    </section>
  </div>
</template>
