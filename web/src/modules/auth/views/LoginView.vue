<script setup>
import { computed, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import BrandMark from '@/components/BrandMark.vue'
import { useSettingsStore } from '@/stores/settings'
import { useAuthStore } from '../store'

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()
const settings = useSettingsStore()

/** 与顶栏一致：平台名称拆成主副标题 */
const brand = computed(() => {
  const full = settings.state.platformName || 'AIQE 测试管理平台'
  const index = full.indexOf(' ')
  return index > 0
    ? { head: full.slice(0, index), tail: full.slice(index + 1) }
    : { head: full, tail: '' }
})

const form = reactive({ username: 'admin', password: '123456' })
const loading = ref(false)
const error = ref('')

function fill(username, password) {
  form.username = username
  form.password = password
}

async function submit() {
  error.value = ''
  if (!form.username || !form.password) {
    error.value = '请输入账号与密码'
    return
  }

  loading.value = true
  try {
    await auth.login(form.username.trim(), form.password)
    ElMessage.success('登录成功，正在进入控制台')
    router.replace(route.query.redirect || '/workspace/dashboard')
  } catch (err) {
    error.value = err.message || '登录失败，请稍后重试'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="auth">
    <div class="auth__bg"></div>

    <div class="auth__brand">
      <BrandMark />
      <div class="auth__brand-name">
        {{ brand.head }}<em v-if="brand.tail">{{ brand.tail }}</em>
      </div>
    </div>

    <div class="auth__wrap">
      <div class="auth__panel">
        <span class="auth__tag"><i></i>SECURE ACCESS</span>

        <div class="auth__head">
          <h1>登录控制台</h1>
          <p>输入账号凭据以进入 AIQE 测试管理平台</p>
        </div>

        <form class="auth__form" @submit.prevent="submit">
          <div class="field">
            <label for="login-user">账号 / USER</label>
            <el-input
              id="login-user"
              v-model="form.username"
              placeholder="请输入账号"
              autocomplete="username"
              size="large"
            />
          </div>

          <div class="field">
            <label for="login-pass">密码 / PASSWORD</label>
            <el-input
              id="login-pass"
              v-model="form.password"
              type="password"
              placeholder="请输入密码"
              autocomplete="current-password"
              show-password
              size="large"
            />
          </div>

          <div v-if="error" class="auth__form-error">{{ error }}</div>

          <el-button class="auth__submit" type="primary" native-type="submit" :loading="loading">
            进入平台
          </el-button>
        </form>

        <div class="auth__hint">
          <span>DEMO ACCOUNT</span>
          <button type="button" @click="fill('admin', '123456')">admin / 123456</button>
          <button type="button" @click="fill('test', '123456')">test / 123456</button>
        </div>

        <div class="auth__switch">
          还没有账号？
          <router-link to="/register">立即注册</router-link>
        </div>
      </div>
    </div>
  </div>
</template>
