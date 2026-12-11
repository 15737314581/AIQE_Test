import { createApp } from 'vue'
import ElementPlus from 'element-plus'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

// 先加载 Element 本体样式，再由 element-override.css 覆盖
import 'element-plus/dist/index.css'
import 'element-plus/theme-chalk/dark/css-vars.css'
import './styles/tokens.css'
import './styles/base.css'
import './styles/layout.css'
import './styles/components.css'
import './styles/pages.css'
import './styles/element-override.css'
import './styles/light.css'
import './styles/theme-purple.css'

import App from './App.vue'
import router from './router'
import { useSettingsStore } from './stores/settings'

// 默认深色；本地配置加载后由 settings 决定明暗
document.documentElement.classList.add('dark')

// 应用本地保存的主题配置
useSettingsStore().initSettings()

const app = createApp(App)

// 全量注册图标，菜单/模块通过字符串名引用，避免逐处 import
for (const [name, component] of Object.entries(ElementPlusIconsVue)) {
  app.component(name, component)
}

app.use(ElementPlus, { locale: zhCn })
app.use(router)
app.mount('#app')
