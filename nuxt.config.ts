import tailwindcss from '@tailwindcss/vite'

export default defineNuxtConfig({
  compatibilityDate: '2025-07-15',
  devtools: { enabled: true },
  css: ['~/assets/css/main.css'],
  vite: {
    plugins: [tailwindcss()],
  },
  app: {
    head: {
      htmlAttrs: { lang: 'zh-CN' },
      title: '云斋 YunZhai — 一方云斋，尽藏万象模型',
      meta: [
        {
          name: 'description',
          content:
            '云斋 YunZhai 是面向私有化存储的开源模型与数据集藏馆，基于 S3 对象存储，通过 CLI 与 API 完成上传拉取。',
        },
        { name: 'theme-color', content: '#f6f5ef' },
      ],
    },
  },
})
