<script setup>
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import PageHeader from '@/components/PageHeader.vue'
import { ROLE_OPTIONS, roleLabel } from '@/core/dict'
import { useSettingsStore } from '@/stores/settings'
import {
  createUser,
  deleteUser,
  queryUsers,
  resetPassword,
  toggleUserStatus,
  updateUser
} from '../services/userService'

defineOptions({ name: 'SystemUser' })

const settings = useSettingsStore()
// 分页大小跟随「系统设置」中的每页条数
const size = computed(() => settings.state.pageSize)

// 草稿筛选条件，点击「搜索」后才生效
const draft = reactive({ keyword: '', role: '', status: '' })
const filters = reactive({ keyword: '', role: '', status: '' })
const page = ref(1)

const data = ref({ items: [], total: 0, page: 1, size: 10 })
const loading = ref(false)

function load() {
  loading.value = true
  queryUsers({
    ...filters,
    page: page.value,
    size: size.value
  })
    .then((result) => {
      data.value = result
      if (result.page !== page.value) page.value = result.page
    })
    .catch((err) => {
      ElMessage.error(err.message || '用户列表加载失败')
    })
    .finally(() => {
      loading.value = false
    })
}

function handleSearch() {
  Object.assign(filters, draft)
  page.value = 1
  load()
}

function handleResetFilter() {
  Object.assign(draft, { keyword: '', role: '', status: '' })
  Object.assign(filters, { keyword: '', role: '', status: '' })
  page.value = 1
  load()
}

watch(page, load)

watch(size, () => {
  page.value = 1
  load()
})

onMounted(load)

/* ---------- 新建 / 编辑 ---------- */

const dialogVisible = ref(false)
const editingId = ref(null)
const formRef = ref(null)
const form = reactive(emptyForm())

function emptyForm() {
  return {
    username: '',
    nickname: '',
    phone: '',
    password: '',
    role: 'tester',
    status: 'active'
  }
}

const rules = {
  username: [
    { required: true, message: '请输入账号', trigger: 'blur' },
    {
      pattern: /^[a-zA-Z0-9_-]{3,20}$/,
      message: '3-20 位字母、数字、下划线或短横线',
      trigger: 'blur'
    }
  ],
  nickname: [{ required: true, message: '请输入姓名', trigger: 'blur' }],
  phone: [
    { required: true, message: '请输入手机号', trigger: 'blur' },
    { pattern: /^1\d{10}$/, message: '请输入 11 位手机号', trigger: 'blur' }
  ],
  password: [
    { required: true, message: '请输入登录密码', trigger: 'blur' },
    { min: 6, max: 20, message: '密码长度为 6-20 位', trigger: 'blur' }
  ]
}

function openCreate() {
  editingId.value = null
  Object.assign(form, emptyForm())
  dialogVisible.value = true
  nextTick(() => formRef.value?.clearValidate())
}

function openEdit(row) {
  editingId.value = row.id
  Object.assign(form, {
    username: row.username,
    nickname: row.nickname,
    phone: row.phone,
    password: '',
    role: row.role,
    status: row.status
  })
  dialogVisible.value = true
  nextTick(() => formRef.value?.clearValidate())
}

async function submit() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  try {
    if (editingId.value === null) {
      await createUser({ ...form })
      ElMessage.success('用户已创建')
    } else {
      // 编辑时不修改密码，避免覆盖已有密码
      const { password, ...rest } = form
      await updateUser(editingId.value, rest)
      ElMessage.success('用户信息已更新')
    }
    dialogVisible.value = false
    load()
  } catch (err) {
    ElMessage.error(err.message || '保存失败')
  }
}

/* ---------- 行操作 ---------- */

/* ---------- 重置密码 ---------- */

const pwdDialogVisible = ref(false)
const pwdFormRef = ref(null)
const pwdForm = reactive({ id: '', nickname: '', password: '123456' })
const pwdRules = {
  password: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 6, max: 20, message: '密码长度为 6-20 位', trigger: 'blur' }
  ]
}

function openResetPassword(row) {
  Object.assign(pwdForm, { id: row.id, nickname: row.nickname, password: '123456' })
  pwdDialogVisible.value = true
  nextTick(() => pwdFormRef.value?.clearValidate())
}

async function submitResetPassword() {
  const valid = await pwdFormRef.value?.validate().catch(() => false)
  if (!valid) return

  try {
    const password = await resetPassword(pwdForm.id, pwdForm.password)
    pwdDialogVisible.value = false
    ElMessage.success(`用户「${pwdForm.nickname}」的密码已重置为 ${password}`)
  } catch (err) {
    ElMessage.error(err.message || '重置失败')
  }
}

async function handleToggleStatus(row) {
  const next = row.status === 'active' ? '禁用' : '启用'
  try {
    await ElMessageBox.confirm(`确定${next}用户「${row.nickname}」？`, `${next}确认`, {
      confirmButtonText: next,
      cancelButtonText: '取消',
      type: 'warning'
    })
  } catch {
    return
  }

  toggleUserStatus(row.id)
    .then(() => {
      ElMessage.success(`已${next}该用户`)
      load()
    })
    .catch((err) => {
      ElMessage.error(err.message || '操作失败')
    })
}

async function handleDelete(row) {
  try {
    await ElMessageBox.confirm(`确定删除用户「${row.nickname}」？该操作不可撤销。`, '删除确认', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning'
    })
  } catch {
    return
  }

  deleteUser(row.id)
    .then(() => {
      ElMessage.success('用户已删除')
      load()
    })
    .catch((err) => {
      ElMessage.error(err.message || '删除失败')
    })
}
</script>

<template>
  <div class="page">
    <PageHeader
      title="系统管理 / 用户管理"
      subtitle="系统用户的增删改查，数据由后端 /api/v1/users 接口提供。"
    />

    <div class="panel">
      <div class="toolbar">
        <el-input
          v-model="draft.keyword"
          placeholder="搜索账号 / 姓名 / 手机号"
          clearable
          style="width: 240px"
          @keyup.enter="handleSearch"
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>

        <el-select v-model="draft.role" placeholder="全部角色" clearable style="width: 150px">
          <el-option
            v-for="option in ROLE_OPTIONS"
            :key="option.value"
            :label="option.label"
            :value="option.value"
          />
        </el-select>

        <el-select v-model="draft.status" placeholder="全部状态" clearable style="width: 130px">
          <el-option label="启用" value="active" />
          <el-option label="禁用" value="disabled" />
        </el-select>

        <el-button type="primary" @click="handleSearch">
          <el-icon><Search /></el-icon>
          搜索
        </el-button>
        <el-button @click="handleResetFilter">重置</el-button>

        <span class="toolbar__spacer"></span>

        <el-button type="primary" @click="openCreate">
          <el-icon><Plus /></el-icon>
          新增用户
        </el-button>
      </div>

      <el-table v-loading="loading" :data="data.items" style="width: 100%">
        <el-table-column prop="id" label="ID" width="80">
          <template #default="{ row }">
            <span class="mono muted">{{ row.id }}</span>
          </template>
        </el-table-column>

        <el-table-column prop="username" label="账号" min-width="100">
          <template #default="{ row }">
            <span class="cell-strong">{{ row.username }}</span>
          </template>
        </el-table-column>

        <el-table-column prop="nickname" label="姓名" min-width="90" />
        <el-table-column prop="phone" label="手机号" min-width="130" />

        <el-table-column label="角色" min-width="110">
          <template #default="{ row }">{{ roleLabel(row.role) }}</template>
        </el-table-column>

        <el-table-column label="状态" width="80">
          <template #default="{ row }">
            <span
              class="status-tag"
              :class="row.status === 'active' ? 'status-tag--on' : 'status-tag--off'"
            >
              {{ row.status === 'active' ? '启用' : '禁用' }}
            </span>
          </template>
        </el-table-column>

        <el-table-column prop="createdAt" label="创建时间" width="170">
          <template #default="{ row }">
            <span class="mono muted">{{ row.createdAt }}</span>
          </template>
        </el-table-column>

        <el-table-column label="操作" width="270" fixed="right">
          <template #default="{ row }">
            <div class="row-actions row-actions--btns">
              <el-button size="small" plain @click="openEdit(row)">编辑</el-button>
              <el-button size="small" plain @click="openResetPassword(row)">重置密码</el-button>
              <el-button size="small" plain @click="handleToggleStatus(row)">
                {{ row.status === 'active' ? '禁用' : '启用' }}
              </el-button>
              <el-button size="small" type="danger" plain @click="handleDelete(row)">删除</el-button>
            </div>
          </template>
        </el-table-column>
      </el-table>

      <div class="table-foot">
        <el-pagination
          v-model:current-page="page"
          :page-size="size"
          :total="data.total"
          layout="total, prev, pager, next, jumper"
          background
        />
      </div>
    </div>

    <el-dialog
      v-model="dialogVisible"
      :title="editingId === null ? '新增用户' : '编辑用户'"
      width="540px"
      append-to-body
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-position="top">
        <div class="form-grid">
          <el-form-item label="账号" prop="username">
            <el-input v-model="form.username" placeholder="登录账号" />
          </el-form-item>

          <el-form-item label="姓名" prop="nickname">
            <el-input v-model="form.nickname" placeholder="显示名称" />
          </el-form-item>

          <el-form-item label="手机号" prop="phone">
            <el-input v-model="form.phone" maxlength="11" placeholder="11 位手机号" />
          </el-form-item>

          <el-form-item label="角色" prop="role">
            <el-select v-model="form.role" style="width: 100%">
              <el-option
                v-for="option in ROLE_OPTIONS"
                :key="option.value"
                :label="option.label"
                :value="option.value"
              />
            </el-select>
          </el-form-item>

          <el-form-item v-if="editingId === null" label="密码" prop="password">
            <el-input
              v-model="form.password"
              maxlength="20"
              placeholder="6-20 位登录密码"
              show-password
            />
          </el-form-item>

          <el-form-item
            label="状态"
            prop="status"
            :class="{ 'field--full': editingId !== null }"
          >
            <el-select v-model="form.status" style="width: 100%">
              <el-option label="启用" value="active" />
              <el-option label="禁用" value="disabled" />
            </el-select>
          </el-form-item>
        </div>
      </el-form>

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submit">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="pwdDialogVisible"
      title="重置密码"
      width="440px"
      append-to-body
      class="dialog--reset-pwd"
    >
      <el-form ref="pwdFormRef" :model="pwdForm" :rules="pwdRules" label-position="top">
        <el-form-item label="新密码" prop="password">
          <el-input
            v-model="pwdForm.password"
            placeholder="请输入新密码"
            maxlength="20"
          />
        </el-form-item>
      </el-form>
      <p class="dialog-hint">提示：演示环境，重置后立即生效</p>

      <template #footer>
        <el-button @click="pwdDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitResetPassword">确认重置</el-button>
      </template>
    </el-dialog>
  </div>
</template>
