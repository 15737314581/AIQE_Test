<script setup>
import { reactive } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import PageHeader from '@/components/PageHeader.vue'
import { remove } from '@/core/storage'
import {
  PAGE_SIZE_OPTIONS,
  THEME_OPTIONS,
  useSettingsStore
} from '@/stores/settings'

defineOptions({ name: 'Settings' })

const settings = useSettingsStore()

// 表单是配置的草稿，点击保存后才写入全局配置
const form = reactive({
  platformName: settings.state.platformName,
  theme: settings.state.theme,
  pageSize: settings.state.pageSize,
  notifyNew: settings.state.notifyNew,
  notifyEmail: settings.state.notifyEmail
})

function handleSave() {
  const name = form.platformName.trim()
  if (!name) {
    ElMessage.warning('平台名称不能为空')
    return
  }

  settings.save({ ...form, platformName: name })
  ElMessage.success('基础配置已保存')
}

/** 清空 localStorage 中的演示数据，下次访问自动重新初始化 */
async function handleClearData() {
  try {
    await ElMessageBox.confirm(
      '将清空本地演示数据（用户列表与注册账号），平台配置会保留。是否继续？',
      '清空所有演示数据',
      {
        confirmButtonText: '清空',
        cancelButtonText: '取消',
        type: 'warning'
      }
    )
  } catch {
    return
  }

  remove('users')
  remove('accounts')
  ElMessage.success('演示数据已清空，下次访问将恢复初始数据')
}
</script>

<template>
  <div class="page">
    <PageHeader title="系统设置" />

    <div class="panel settings">
      <div class="panel__head">
        <h3>基础配置</h3>
      </div>

      <div class="panel__body">
        <div class="setting-row">
          <label class="setting-label" for="setting-name">平台名称</label>
          <el-input
            id="setting-name"
            v-model="form.platformName"
            placeholder="显示在顶栏与登录页"
            maxlength="30"
            show-word-limit
          />
        </div>

        <div class="setting-row">
          <label class="setting-label">默认主题</label>
          <el-select v-model="form.theme" style="width: 100%">
            <el-option
              v-for="option in THEME_OPTIONS"
              :key="option.value"
              :label="option.label"
              :value="option.value"
            />
          </el-select>
        </div>

        <div class="setting-row">
          <label class="setting-label">每页条数</label>
          <el-select v-model="form.pageSize" style="width: 100%">
            <el-option
              v-for="option in PAGE_SIZE_OPTIONS"
              :key="option.value"
              :label="option.label"
              :value="option.value"
            />
          </el-select>
        </div>

        <div class="setting-row">
          <span class="setting-label">系统通知</span>
          <div class="setting-checks">
            <el-checkbox v-model="form.notifyNew">开启新消息提醒</el-checkbox>
            <el-checkbox v-model="form.notifyEmail" disabled>开启邮件通知（规划中）</el-checkbox>
          </div>
        </div>

        <div class="setting-actions">
          <el-button type="primary" @click="handleSave">保存</el-button>
          <el-button type="danger" @click="handleClearData">清空所有演示数据</el-button>
        </div>
      </div>
    </div>

    <div class="panel about">
      <div class="panel__head">
        <h3>关于</h3>
      </div>
      <div class="panel__body">
        <dl class="about-list">
          <div><dt>版本</dt><dd>v2.0.0-demo</dd></div>
          <div><dt>技术栈</dt><dd>Vue 3 + Vite + Element Plus + Vue Router</dd></div>
          <div><dt>数据存储</dt><dd>浏览器 localStorage</dd></div>
          <div><dt>目录</dt><dd>模块化分层，业务模块自包含，扩展新功能不改旧代码</dd></div>
        </dl>
      </div>
    </div>
  </div>
</template>
