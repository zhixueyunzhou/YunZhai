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
          name: 'home',
          component: () => import('@/views/HomeView.vue'),
          meta: { title: '首页', section: 'YunZhai' },
        },
        {
          path: 'dashboard',
          name: 'dashboard',
          component: () => import('@/views/DashboardView.vue'),
          meta: { title: '存储情况', section: '工作' },
        },
        {
          path: 'models',
          name: 'models',
          component: () => import('@/views/ModelsView.vue'),
          meta: { title: '模型仓库', section: '工作' },
        },
        {
          path: 'models/:modelId',
          name: 'model-detail',
          component: () => import('@/views/ModelDetailView.vue'),
          meta: { title: '模型详情', section: '工作' },
        },
        {
          path: 'databases',
          name: 'databases',
          component: () => import('@/views/DatabasesView.vue'),
          meta: { title: '数据仓库', section: '工作' },
        },
        {
          path: 'databases/:databaseId',
          name: 'database-detail',
          component: () => import('@/views/DatabaseDetailView.vue'),
          meta: { title: '数据库详情', section: '工作' },
        },
        {
          path: 'upload',
          name: 'upload',
          component: () => import('@/views/UploadView.vue'),
          meta: { title: '上传模型', section: '工作' },
        },
        {
          path: 'storage',
          name: 'storage',
          component: () => import('@/views/StorageView.vue'),
          meta: { title: '存储管理', section: '工作' },
        },
        {
          path: 'tasks',
          name: 'tasks',
          component: () => import('@/views/TasksView.vue'),
          meta: { title: '上传任务', section: '工作' },
        },
        {
          path: 'settings',
          name: 'settings',
          component: () => import('@/views/SettingsView.vue'),
          meta: { title: '系统设置', section: '系统' },
        },
        {
          path: 'about',
          name: 'about',
          component: () => import('@/views/AboutView.vue'),
          meta: { title: '关于云斋', section: '系统' },
        },
      ],
    },
    {
      path: '/:pathMatch(.*)*',
      redirect: { name: 'home' },
    },
  ],
})

router.afterEach((to) => {
  const title = typeof to.meta.title === 'string' ? to.meta.title : '首页'
  document.title = `${title} · YunZhai`
})

export default router
