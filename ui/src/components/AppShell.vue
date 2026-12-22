<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, RouterView, useRoute } from 'vue-router'

import { useToast } from '@/composables/useToast'
import { useYunzhai } from '@/composables/useYunzhai'

import AppIcon from './AppIcon.vue'
import SocialLinks from './SocialLinks.vue'

interface NavItem {
  label: string
  icon: string
  routeName: string
}

const route = useRoute()
const { toastMessage } = useToast()
const {
  loading,
  loadError,
  refreshAll,
} = useYunzhai()

const mobileMenuOpen = ref(false)

const workspaceNav = computed<NavItem[]>(() => [
  { label: '存储情况', icon: 'dashboard', routeName: 'dashboard' },
  { label: '模型仓库', icon: 'cube', routeName: 'models' },
  { label: '数据仓库', icon: 'database', routeName: 'databases' },
  { label: '上传模型', icon: 'upload', routeName: 'upload' },
  { label: '存储管理', icon: 'archive', routeName: 'storage' },
  { label: '上传任务', icon: 'list', routeName: 'tasks' },
])

const systemNav: NavItem[] = [
  { label: '系统设置', icon: 'settings', routeName: 'settings' },
  { label: '关于云斋', icon: 'info', routeName: 'about' },
]

const pageTitle = computed(() => String(route.meta.title ?? '首页'))
const pageSection = computed(() => String(route.meta.section ?? 'YunZhai'))
const isDashboard = computed(() => route.name === 'dashboard')
const isHome = computed(() => route.name === 'home')
const isStorage = computed(() => route.name === 'storage')
const isRepositoryArea = computed(
  () =>
    route.name === 'models' ||
    route.name === 'model-detail' ||
    route.name === 'databases' ||
    route.name === 'database-detail',
)

function isActive(routeName: string): boolean {
  if (routeName === 'models' && route.name === 'model-detail') return true
  if (routeName === 'databases' && route.name === 'database-detail') return true
  return route.name === routeName
}

watch(
  () => route.fullPath,
  () => {
    mobileMenuOpen.value = false
  },
)

onMounted(() => {
  void refreshAll()
})
</script>

<template>
  <div
    class="min-h-screen bg-white text-ink"
    :class="isDashboard || isHome || isStorage ? 'h-screen overflow-hidden' : ''"
  >
    <Transition
      enter-active-class="transition duration-200"
      enter-from-class="opacity-0"
      enter-to-class="opacity-100"
      leave-active-class="transition duration-150"
      leave-from-class="opacity-100"
      leave-to-class="opacity-0"
    >
      <button
        v-if="!isHome && mobileMenuOpen"
        type="button"
        class="fixed inset-0 z-40 bg-black/65 backdrop-blur-sm lg:hidden"
        aria-label="关闭导航栏"
        @click="mobileMenuOpen = false"
      />
    </Transition>

    <aside
      v-if="!isHome"
      class="fixed inset-y-0 left-0 z-50 flex w-[248px] flex-col border-r border-ink/10 bg-white transition-transform duration-300 lg:translate-x-0"
      :class="mobileMenuOpen ? 'translate-x-0' : '-translate-x-full'"
      aria-label="主导航"
    >
      <div class="relative flex h-[68px] items-center border-b border-ink/10">
        <RouterLink
          to="/"
          aria-label="YunZhai 首页"
          class="group relative flex h-full w-full items-center px-4"
        >
          <img
            src="/logo.png"
            alt=""
            class="-m-3 h-16 w-16 shrink-0 object-contain drop-shadow-[0_10px_18px_rgba(0,0,0,0.16)] transition-transform duration-300 group-hover:-rotate-3"
          />
          <span
            class="pointer-events-none absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 text-xl font-semibold leading-none tracking-[-0.02em]"
            aria-hidden="true"
          >
            YunZhai
          </span>
        </RouterLink>
        <button
          type="button"
          class="absolute right-4 z-10 grid h-9 w-9 place-items-center rounded-xl text-ink-soft transition hover:bg-black/[0.05] hover:text-ink lg:hidden"
          aria-label="关闭导航栏"
          @click="mobileMenuOpen = false"
        >
          <AppIcon name="close" class="h-5 w-5" />
        </button>
      </div>

      <nav class="flex-1 overflow-y-auto px-3 py-5">
        <p class="px-3 text-xs font-bold uppercase tracking-[0.16em] text-ink-soft">工作</p>
        <div class="mt-2 space-y-1">
          <RouterLink
            v-for="item in workspaceNav"
            :key="item.routeName"
            :to="{ name: item.routeName }"
            class="relative flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm font-medium transition"
            :class="
              isActive(item.routeName)
                ? 'bg-jade-light font-semibold text-jade'
                : 'text-ink-soft hover:bg-black/[0.05] hover:text-ink'
            "
          >
            <span
              v-if="isActive(item.routeName)"
              class="absolute -left-3 h-5 w-1 rounded-r-full bg-jade"
            />
            <AppIcon :name="item.icon" class="h-[18px] w-[18px] shrink-0" />
            <span class="flex-1">{{ item.label }}</span>
          </RouterLink>
        </div>

        <p class="mt-7 px-3 text-xs font-bold uppercase tracking-[0.16em] text-ink-soft">系统</p>
        <div class="mt-2 space-y-1">
          <RouterLink
            v-for="item in systemNav"
            :key="item.routeName"
            :to="{ name: item.routeName }"
            class="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm font-medium transition"
            :class="
              isActive(item.routeName)
                ? 'bg-jade-light font-semibold text-jade'
                : 'text-ink-soft hover:bg-black/[0.05] hover:text-ink'
            "
          >
            <AppIcon :name="item.icon" class="h-[18px] w-[18px] shrink-0" />
            <span class="flex-1">{{ item.label }}</span>
            <AppIcon name="chevronRight" class="h-3.5 w-3.5 text-ink-soft" />
          </RouterLink>
        </div>
      </nav>

    </aside>

    <div
      class="flex min-h-screen flex-col"
      :class="[
        isHome ? 'h-screen overflow-hidden' : 'lg:pl-[248px]',
        isStorage ? 'h-screen min-h-0' : '',
      ]"
    >
      <header
        v-if="!isHome"
        class="sticky top-0 z-30 h-[68px] border-b border-ink/10 bg-white/85 backdrop-blur-xl"
      >
        <div class="flex h-full items-center gap-3 px-4 sm:px-6 lg:px-8">
          <button
            type="button"
            class="grid h-10 w-10 shrink-0 place-items-center rounded-xl border border-ink/10 bg-surface text-ink lg:hidden"
            aria-label="打开导航栏"
            @click="mobileMenuOpen = true"
          >
            <AppIcon name="menu" class="h-5 w-5" />
          </button>

          <div class="shrink-0">
            <p class="hidden text-sm text-ink-soft sm:block">
              {{ pageSection }}
              <span class="mx-1.5 text-ink-soft">/</span>
              <span class="font-semibold text-ink">{{ pageTitle }}</span>
            </p>
            <p class="font-display text-lg font-bold sm:hidden">{{ pageTitle }}</p>
          </div>

          <SocialLinks class="ml-auto" />
        </div>
      </header>

      <main
        class="mx-auto flex w-full flex-col"
        :class="
          isHome
            ? 'h-screen min-h-0 max-w-none flex-none overflow-hidden'
            : isDashboard
              ? 'h-[calc(100vh-68px)] min-h-0 max-w-none flex-none overflow-hidden'
              : isStorage
                ? 'h-full min-h-0 max-w-none flex-1 overflow-hidden'
              : [
                  'flex-1 px-4 py-6 sm:px-6 lg:px-8 lg:py-8',
                  isRepositoryArea ? 'max-w-none' : 'max-w-[1540px]',
                ]
        "
      >
        <div
          v-if="loadError"
          class="mb-5 flex flex-col gap-3 rounded-2xl border border-red-200 bg-red-50 px-4 py-3.5 text-sm text-red-700 sm:flex-row sm:items-center sm:justify-between"
        >
          <span class="flex items-center gap-2">
            <AppIcon name="alert" class="h-4 w-4 shrink-0" />
            {{ loadError }}
          </span>
          <button
            type="button"
            class="self-start rounded-lg border border-red-200 bg-surface px-3 py-1.5 font-semibold sm:self-auto"
            :disabled="loading"
            @click="refreshAll(true)"
          >
            重新连接
          </button>
        </div>

        <RouterView v-slot="{ Component }">
          <Transition
            enter-active-class="transition duration-500 ease-out"
            enter-from-class="translate-y-3 scale-[0.985] opacity-0"
            enter-to-class="translate-y-0 scale-100 opacity-100"
            leave-active-class="transition duration-300 ease-in"
            leave-from-class="translate-y-0 scale-100 opacity-100"
            leave-to-class="-translate-y-2 scale-[0.99] opacity-0"
            mode="out-in"
          >
            <component :is="Component" :key="String(route.name)" />
          </Transition>
        </RouterView>
      </main>

      <footer
        v-if="!isDashboard && !isHome"
        class="mt-auto border-t border-ink/10 px-4 py-5 text-xs text-ink-soft sm:px-6 lg:px-8"
      >
        <div class="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <p>© 2026 YunZhai · 一方云斋，尽藏模型与数据</p>
          <p>面向本地运行的开源模型藏馆，发现并管理来自各方的万千模型。</p>
        </div>
      </footer>
    </div>

    <Transition
      enter-active-class="transition duration-200 ease-out"
      enter-from-class="translate-y-3 opacity-0"
      enter-to-class="translate-y-0 opacity-100"
      leave-active-class="transition duration-150 ease-in"
      leave-from-class="translate-y-0 opacity-100"
      leave-to-class="translate-y-3 opacity-0"
    >
      <div
        v-if="toastMessage"
        class="fixed bottom-6 left-1/2 z-[70] flex max-w-[calc(100vw-2rem)] -translate-x-1/2 items-center gap-2.5 rounded-full border border-white/10 bg-elevated px-5 py-3 text-sm font-medium text-white shadow-2xl"
        role="status"
        aria-live="polite"
      >
        <span class="grid h-5 w-5 shrink-0 place-items-center rounded-full bg-white text-black">
          <AppIcon name="check" class="h-3 w-3" />
        </span>
        <span class="truncate">{{ toastMessage }}</span>
      </div>
    </Transition>
  </div>
</template>

