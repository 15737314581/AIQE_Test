import { fileURLToPath, URL } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// AIQE 测试管理平台前端工程配置
export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      // 统一使用 @ 指向 src，模块之间引用保持稳定
      '@': fileURLToPath(new URL('./src', import.meta.url))
    }
  },
  server: {
    host: true,
    port: 5175,
    open: false,
    proxy: {
      // 开发环境把 /api 转发给本地后端，规避跨域
      '/api': {
        // 默认转发 8000，端口被占用时可用 VITE_API_TARGET 覆盖
        target: process.env.VITE_API_TARGET || 'http://127.0.0.1:8000',
        changeOrigin: true
      }
    }
  },
  build: {
    outDir: 'dist',
    chunkSizeWarningLimit: 1200
  }
})
