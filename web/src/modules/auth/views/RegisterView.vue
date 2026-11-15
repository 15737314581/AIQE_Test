<script setup>
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import BrandMark from '@/components/BrandMark.vue'
import { useSettingsStore } from '@/stores/settings'

const router = useRouter()
const settings = useSettingsStore()

/** 与顶栏一致：平台名称拆成主副标题 */
const brand = computed(() => {
  const full = settings.state.platformName || 'AIQE 测试管理平台'
  const index = full.indexOf(' ')
  return index > 0
    ? { head: full.slice(0, index), tail: full.slice(index + 1) }
    : { head: full, tail: '' }
})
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
        <span class="auth__tag"><i></i>ACCOUNT ACCESS</span>

        <div class="auth__head">
          <h1>注册账号</h1>
          <p>当前系统不开放自助注册</p>
        </div>

        <div class="auth__notice">
          账号由系统管理员统一创建。请将姓名、手机号与所需角色提供给管理员，由管理员在「系统管理 /
          用户管理」中开通。
        </div>

        <el-button class="auth__submit" type="primary" @click="router.replace('/login')">
          返回登录
        </el-button>

        <div class="auth__switch">
          已有账号？
          <router-link to="/login">去登录</router-link>
        </div>
      </div>
    </div>
  </div>
</template>
