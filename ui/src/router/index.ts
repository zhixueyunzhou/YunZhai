import { createRouter, createWebHistory } from 'vue-router'

import AppShell from '@/components/AppShell.vue'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/',
      component: AppShell,
      children: [
        {
          path: '',
          name: 'dashboard',
          component: () => import('@/views/DashboardView.vue'),
          meta: { title: '工作台', section: '工作区' },
        },
        {
          path: 'models',
          name: 'models',
          component: () => import('@/views/ModelsView.vue'),
          meta: { title: '模型仓库', section: '工作区' },
        },
        {
          path: 'models/:modelId',
          name: 'model-detail',
          component: () => import('@/views/ModelDetailView.vue'),
          meta: { title: '模型详情', section: '工作区' },
        },
        {
          path: 'upload',
          name: 'upload',
          component: () => import('@/views/UploadView.vue'),
          meta: { title: '上传模型', section: '工作区' },
        },
        {
          path: 'storage',
          name: 'storage',
          component: () => import('@/views/StorageView.vue'),
          meta: { title: '存储管理', section: '工作区' },
        },
        {
          path: 'tasks',
          name: 'tasks',
          component: () => import('@/views/TasksView.vue'),
          meta: { title: '上传任务', section: '工作区' },
        },
        {
          path: 'access',
          name: 'access',
          component: () => import('@/views/AccessView.vue'),
          meta: { title: '访问凭证', section: '系统' },
        },
        {
          path: 'settings',
          name: 'settings',
          component: () => import('@/views/SettingsView.vue'),
          meta: { title: '系统设置', section: '系统' },
        },
        {
          path: 'about',
          redirect: { name: 'dashboard' },
        },
      ],
    },
    {
      path: '/:pathMatch(.*)*',
      redirect: { name: 'dashboard' },
    },
  ],
})

router.afterEach((to) => {
  const title = typeof to.meta.title === 'string' ? to.meta.title : '工作台'
  document.title = `${title} · 云斋 YunZhai`
})

export default router
