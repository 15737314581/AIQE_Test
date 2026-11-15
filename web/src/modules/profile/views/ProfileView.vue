<script setup>
import { computed, reactive } from 'vue'
import { ElMessage } from 'element-plus'
import PageHeader from '@/components/PageHeader.vue'
import { roleLabel } from '@/core/dict'
import { useAuthStore } from '@/modules/auth/store'

defineOptions({ name: 'Profile' })

const { state, updateProfile } = useAuthStore()

const form = reactive({
  nickname: state.user?.nickname ?? '',
  phone: state.user?.phone ?? ''
})

const initial = computed(() => (form.nickname || 'U').slice(0, 1))

function handleReset() {
  form.nickname = state.user?.nickname ?? ''
  form.phone = state.user?.phone ?? ''
}

async function handleSave() {
  const nickname = form.nickname.trim()
  const phone = form.phone.trim()

  if (!nickname) {
    ElMessage.warning('请输入姓名')
    return
  }
  if (phone && !/^1\d{10}$/.test(phone)) {
    ElMessage.warning('请输入 11 位手机号')
    return
  }

  try {
    await updateProfile({ nickname, phone })
    ElMessage.success('个人信息已保存')
  } catch (err) {
    ElMessage.error(err.message || '保存失败')
  }
}
</script>

<template>
  <div class="page profile-page">
    <PageHeader title="个人中心" subtitle="查看并修改当前登录账号的基础资料" />

    <div class="profile-card">
      <div class="profile-head">
        <span class="profile-avatar">{{ initial }}</span>
        <div class="profile-meta">
          <strong>{{ form.nickname || '未命名用户' }}</strong>
          <span class="profile-account">@{{ state.user?.username }}</span>
          <span class="badge">{{ roleLabel(state.user?.role) }}</span>
        </div>
      </div>

      <el-form label-position="top" class="profile-form">
        <el-form-item label="姓名">
          <el-input v-model="form.nickname" maxlength="20" placeholder="请输入姓名" />
        </el-form-item>

        <el-form-item label="手机号">
          <el-input v-model="form.phone" maxlength="11" placeholder="请输入手机号" />
        </el-form-item>

        <el-form-item label="账号">
          <el-input :model-value="state.user?.username" disabled />
        </el-form-item>

        <el-form-item label="角色">
          <el-input :model-value="roleLabel(state.user?.role)" disabled />
        </el-form-item>

        <el-form-item label="注册时间">
          <el-input :model-value="state.user?.createdAt || '-'" disabled />
        </el-form-item>

        <div class="profile-actions">
          <el-button type="primary" @click="handleSave">保存修改</el-button>
          <el-button @click="handleReset">重置</el-button>
        </div>
      </el-form>
    </div>
  </div>
</template>
