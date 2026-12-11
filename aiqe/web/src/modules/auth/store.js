import { computed, reactive } from 'vue'
import { read, write, remove } from '@/core/storage'
import { loginAccount, logoutAccount } from './services/accountService'
import { updateUser } from '@/modules/system/services/userService'

/** 登录态：token 与用户信息持久化在 localStorage，实际校验由后端完成 */
const state = reactive({
  token: read('token', ''),
  user: read('user', null)
})

async function login(username, password) {
  const { token, user } = await loginAccount(username, password)
  state.token = token
  state.user = user
  write('token', token)
  write('user', user)
  return user
}

/** 修改个人资料：调用后端更新用户，并同步当前会话 */
async function updateProfile(patch) {
  if (!state.user) throw new Error('登录已失效，请重新登录')
  const user = await updateUser(state.user.id, {
    username: state.user.username,
    nickname: patch.nickname ?? state.user.nickname,
    phone: patch.phone ?? state.user.phone,
    role: state.user.role,
    status: state.user.status
  })
  state.user = user
  write('user', user)
  return user
}

async function logout() {
  await logoutAccount()
  state.token = ''
  state.user = null
  remove('token')
  remove('user')
}

const isLoggedIn = computed(() => !!state.token)

export function useAuthStore() {
  return { state, isLoggedIn, login, updateProfile, logout }
}
