<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'

import { useToast } from '@/composables/useToast'
import { useYunzhai } from '@/composables/useYunzhai'
import { formatBytes } from '@/utils/format'

import AppIcon from './AppIcon.vue'

interface NavItem {
  label: string
  icon: string
  routeName: string
  count?: number
}

const route = useRoute()
const router = useRouter()
const { toastMessage, notify } = useToast()
const {
  models,
  loading,
  loadError,
  readyCount,
  uploadingCount,
  totalBytes,
  totalFiles,
  bucketName,
  s3Connected,
  mongoConnected,
  refreshAll,
} = useYunzhai()

const mobileMenuOpen = ref(false)
const globalSearch = ref('')
const headerSearch = ref<HTMLInputElement | null>(null)

const workspaceNav = computed<NavItem[]>(() => [
  { label: '工作台', icon: 'dashboard', routeName: 'dashboard' },
  { label: '模型仓库', icon: 'cube', routeName: 'models', count: models.value.length },
  { label: '上传模型', icon: 'upload', routeName: 'upload' },
  { label: '存储管理', icon: 'database', routeName: 'storage' },
  { label: '上传任务', icon: 'list', routeName: 'tasks', count: uploadingCount.value },
])

const systemNav: NavItem[] = [
  { label: '访问凭证', icon: 'key', routeName: 'access' },
  { label: '系统设置', icon: 'settings', routeName: 'settings' },
]

const pageTitle = computed(() => String(route.meta.title ?? '工作台'))
const pageSection = computed(() => String(route.meta.section ?? '工作区'))
const isModelArea = computed(
  () => route.name === 'models' || route.name === 'model-detail',
)

function isActive(routeName: string): boolean {
  if (routeName === 'models' && route.name === 'model-detail') return true
  return route.name === routeName
}

function submitGlobalSearch() {
  const query = globalSearch.value.trim()
  void router.push({ name: 'models', query: query ? { q: query } : {} })
}

function showHealth() {
  notify(
    mongoConnected.value && s3Connected.value
      ? 'MongoDB 与 RustFS 均运行正常'
      : '服务连接异常，请检查后端配置',
  )
}

function handleKeyboard(event: KeyboardEvent) {
  if (
    event.key !== '/' ||
    event.metaKey ||
    event.ctrlKey ||
    event.altKey ||
    ['INPUT', 'TEXTAREA', 'SELECT'].includes((event.target as HTMLElement)?.tagName)
  ) {
    return
  }

  event.preventDefault()
  headerSearch.value?.focus()
}

watch(
  () => route.fullPath,
  () => {
    mobileMenuOpen.value = false
  },
)

onMounted(() => {
  void refreshAll()
  window.addEventListener('keydown', handleKeyboard)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleKeyboard)
})
</script>

<template>
  <div class="min-h-screen bg-[#f4f4ee] text-ink">
    <Transition
      enter-active-class="transition duration-200"
      enter-from-class="opacity-0"
      enter-to-class="opacity-100"
      leave-active-class="transition duration-150"
      leave-from-class="opacity-100"
      leave-to-class="opacity-0"
    >
      <button
        v-if="mobileMenuOpen"
        type="button"
        class="fixed inset-0 z-40 bg-ink/30 backdrop-blur-sm lg:hidden"
        aria-label="关闭导航栏"
        @click="mobileMenuOpen = false"
      />
    </Transition>

    <aside
      class="fixed inset-y-0 left-0 z-50 flex w-[248px] flex-col border-r border-ink/10 bg-[#fafaf6] transition-transform duration-300 lg:translate-x-0"
      :class="mobileMenuOpen ? 'translate-x-0' : '-translate-x-full'"
      aria-label="主导航"
    >
      <div class="flex h-[68px] items-center justify-between border-b border-ink/10 px-4">
        <RouterLink to="/" class="group flex items-center gap-3 text-left">
          <span
            class="relative grid h-10 w-10 place-items-center rounded-[13px] bg-ink text-paper shadow-soft transition-transform duration-300 group-hover:-rotate-3"
          >
            <svg viewBox="0 0 32 32" class="h-6 w-6" fill="none" aria-hidden="true">
              <path
                d="M7 19.5c0-3.2 2.4-5.7 5.5-5.7.9-3.4 3.8-5.8 7.5-5.8 4.3 0 7.7 3.3 7.7 7.5 0 .7-.1 1.4-.3 2 1.4.8 2.3 2.3 2.3 4 0 2.6-2.2 4.7-4.9 4.7H11.2C8.7 26.2 7 24 7 21.3v-1.8Z"
                stroke="currentColor"
                stroke-width="1.7"
                stroke-linejoin="round"
              />
              <path
                d="M11.5 23.5h10.2M13.8 18.8h6.1"
                stroke="currentColor"
                stroke-width="1.7"
                stroke-linecap="round"
              />
            </svg>
            <span
              class="absolute -right-1 -top-1 h-2.5 w-2.5 rounded-full bg-seal ring-2 ring-[#fafaf6]"
            />
          </span>
          <span class="flex flex-col">
            <span class="font-display text-[21px] font-bold leading-none tracking-[0.08em]">云斋</span>
            <span
              class="mt-1 text-[9px] font-semibold uppercase leading-none tracking-[0.28em] text-ink-soft"
            >
              YunZhai
            </span>
          </span>
        </RouterLink>
        <button
          type="button"
          class="grid h-9 w-9 place-items-center rounded-xl text-ink-soft transition hover:bg-white hover:text-ink lg:hidden"
          aria-label="关闭导航栏"
          @click="mobileMenuOpen = false"
        >
          <AppIcon name="close" class="h-5 w-5" />
        </button>
      </div>

      <div class="px-3 pt-3">
        <RouterLink
          :to="{ name: 'storage' }"
          class="flex w-full items-center gap-3 rounded-2xl border border-ink/10 bg-white px-3 py-3 shadow-[0_8px_24px_-20px_rgba(23,35,29,0.4)] transition hover:border-ink/20"
        >
          <span class="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-jade-light text-jade">
            <AppIcon name="shield" class="h-[18px] w-[18px]" />
          </span>
          <span class="min-w-0 flex-1">
            <span class="block text-[13px] font-semibold text-ink">RustFS 私有仓</span>
            <span class="mt-0.5 block truncate font-mono text-[9px] text-ink-soft">
              s3://{{ bucketName }}
            </span>
          </span>
          <span
            class="h-2 w-2 shrink-0 rounded-full"
            :class="s3Connected ? 'bg-[#3c9a76]' : 'bg-seal'"
          />
        </RouterLink>
      </div>

      <nav class="flex-1 overflow-y-auto px-3 py-5">
        <p class="px-3 text-[10px] font-bold uppercase tracking-[0.18em] text-ink-soft/65">工作区</p>
        <div class="mt-2 space-y-1">
          <RouterLink
            v-for="item in workspaceNav"
            :key="item.routeName"
            :to="{ name: item.routeName }"
            class="relative flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-[13px] font-medium transition"
            :class="
              isActive(item.routeName)
                ? 'bg-[#e7efe9] font-semibold text-jade'
                : 'text-ink-soft hover:bg-white hover:text-ink'
            "
          >
            <span
              v-if="isActive(item.routeName)"
              class="absolute -left-3 h-5 w-1 rounded-r-full bg-jade"
            />
            <AppIcon :name="item.icon" class="h-[18px] w-[18px] shrink-0" />
            <span class="flex-1">{{ item.label }}</span>
            <span
              v-if="item.count !== undefined"
              class="rounded-full px-2 py-0.5 text-[10px] font-bold"
              :class="
                isActive(item.routeName) ? 'bg-white/80 text-jade' : 'bg-ink/5 text-ink-soft'
              "
            >
              {{ item.count }}
            </span>
          </RouterLink>
        </div>

        <p class="mt-7 px-3 text-[10px] font-bold uppercase tracking-[0.18em] text-ink-soft/65">系统</p>
        <div class="mt-2 space-y-1">
          <RouterLink
            v-for="item in systemNav"
            :key="item.routeName"
            :to="{ name: item.routeName }"
            class="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-[13px] font-medium transition"
            :class="
              isActive(item.routeName)
                ? 'bg-[#e7efe9] font-semibold text-jade'
                : 'text-ink-soft hover:bg-white hover:text-ink'
            "
          >
            <AppIcon :name="item.icon" class="h-[18px] w-[18px] shrink-0" />
            <span class="flex-1">{{ item.label }}</span>
            <AppIcon name="chevronRight" class="h-3.5 w-3.5 opacity-45" />
          </RouterLink>
        </div>
      </nav>

      <div class="border-t border-ink/10 p-3">
        <div class="rounded-2xl border border-ink/10 bg-white p-3.5">
          <div class="flex items-center justify-between">
            <span class="text-[11px] font-semibold text-ink">模型占用空间</span>
            <span class="font-mono text-[10px] font-semibold text-jade">
              {{ formatBytes(totalBytes) }}
            </span>
          </div>
          <div class="mt-2.5 h-1.5 overflow-hidden rounded-full bg-ink/5">
            <div
              class="h-full rounded-full bg-jade transition-all duration-500"
              :style="{ width: totalBytes > 0 ? '100%' : '0%' }"
            />
          </div>
          <div class="mt-2 flex items-center justify-between text-[10px] text-ink-soft">
            <span>{{ totalFiles }} 个文件</span>
            <span>{{ readyCount }} 个模型</span>
          </div>
        </div>

        <div class="mt-3 flex items-center gap-3 px-1 py-1">
          <span
            class="grid h-9 w-9 place-items-center rounded-full bg-ink font-display text-sm font-bold text-white"
          >
            斋
          </span>
          <div class="min-w-0 flex-1">
            <p class="truncate text-xs font-semibold text-ink">藏馆管理员</p>
            <p class="mt-0.5 truncate text-[10px] text-ink-soft">本地模型仓</p>
          </div>
          <span class="h-2 w-2 rounded-full bg-[#3c9a76]" title="在线" />
        </div>
      </div>
    </aside>

    <div class="flex min-h-screen flex-col lg:pl-[248px]">
      <header class="sticky top-0 z-30 border-b border-ink/10 bg-[#f4f4ee]/88 backdrop-blur-xl">
        <div class="flex h-[68px] items-center gap-3 px-4 sm:px-6 lg:px-8">
          <button
            type="button"
            class="grid h-10 w-10 shrink-0 place-items-center rounded-xl border border-ink/10 bg-white text-ink lg:hidden"
            aria-label="打开导航栏"
            @click="mobileMenuOpen = true"
          >
            <AppIcon name="menu" class="h-5 w-5" />
          </button>

          <div class="shrink-0">
            <p class="hidden text-xs text-ink-soft sm:block">
              {{ pageSection }}
              <span class="mx-1.5 text-ink/25">/</span>
              <span class="font-semibold text-ink">{{ pageTitle }}</span>
            </p>
            <p class="font-display text-lg font-bold sm:hidden">{{ pageTitle }}</p>
          </div>

          <form class="ml-auto hidden min-w-0 flex-1 justify-end sm:flex" @submit.prevent="submitGlobalSearch">
            <label class="relative block w-full max-w-[360px]">
              <span class="sr-only">搜索模型</span>
              <AppIcon
                name="search"
                class="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-soft"
              />
              <input
                ref="headerSearch"
                v-model="globalSearch"
                type="search"
                placeholder="搜索模型，回车打开模型仓库..."
                class="h-10 w-full rounded-xl border border-ink/10 bg-white pl-10 pr-14 text-xs text-ink outline-none transition placeholder:text-ink-soft/65 focus:border-jade/45 focus:ring-4 focus:ring-jade/10"
              />
              <kbd
                class="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 rounded-md border border-ink/10 bg-paper px-1.5 py-0.5 font-mono text-[9px] text-ink-soft/70"
              >
                /
              </kbd>
            </label>
          </form>

          <div class="ml-auto flex shrink-0 items-center gap-2 sm:ml-0">
            <RouterLink
              :to="{ name: 'storage' }"
              class="hidden items-center gap-1.5 rounded-full border border-ink/10 bg-white/70 px-3 py-2 text-[10px] font-semibold text-ink-soft transition hover:border-ink/20 xl:flex"
            >
              <span
                class="h-1.5 w-1.5 rounded-full"
                :class="s3Connected ? 'animate-pulse-soft bg-[#3c9a76]' : 'bg-seal'"
              />
              {{ s3Connected ? 'S3 已连接' : 'S3 未连接' }}
            </RouterLink>
            <button
              type="button"
              class="grid h-10 w-10 place-items-center rounded-xl text-ink-soft transition hover:bg-white hover:text-ink"
              aria-label="健康状态"
              @click="showHealth"
            >
              <AppIcon name="shield" class="h-[19px] w-[19px]" />
            </button>
            <button
              type="button"
              class="relative grid h-10 w-10 place-items-center rounded-xl text-ink-soft transition hover:bg-white hover:text-ink"
              aria-label="通知"
              @click="notify('暂无新的系统通知')"
            >
              <AppIcon name="bell" class="h-[19px] w-[19px]" />
              <span
                class="absolute right-2.5 top-2.5 h-1.5 w-1.5 rounded-full bg-seal ring-2 ring-[#f4f4ee]"
              />
            </button>
            <span
              class="grid h-9 w-9 place-items-center rounded-full bg-ink font-display text-xs font-bold text-white"
              title="藏馆管理员"
            >
              斋
            </span>
          </div>
        </div>
      </header>

      <main
        class="mx-auto flex w-full flex-1 flex-col px-4 py-6 sm:px-6 lg:px-8 lg:py-8"
        :class="
          isModelArea
            ? 'max-w-none'
            : 'max-w-[1540px]'
        "
      >
        <div
          v-if="loadError"
          class="mb-5 flex flex-col gap-3 rounded-2xl border border-[#d9aaa0] bg-[#fff8f6] px-4 py-3.5 text-xs text-[#8f3d2e] sm:flex-row sm:items-center sm:justify-between"
        >
          <span class="flex items-center gap-2">
            <AppIcon name="alert" class="h-4 w-4 shrink-0" />
            {{ loadError }}
          </span>
          <button
            type="button"
            class="self-start rounded-lg border border-[#d9aaa0] bg-white px-3 py-1.5 font-semibold sm:self-auto"
            :disabled="loading"
            @click="refreshAll(true)"
          >
            重新连接
          </button>
        </div>

        <RouterView v-slot="{ Component }">
          <Transition
            enter-active-class="transition duration-200"
            enter-from-class="translate-y-1 opacity-0"
            enter-to-class="translate-y-0 opacity-100"
            leave-active-class="transition duration-100"
            leave-from-class="translate-y-0 opacity-100"
            leave-to-class="-translate-y-1 opacity-0"
            mode="out-in"
          >
            <component :is="Component" :key="String(route.name)" />
          </Transition>
        </RouterView>
      </main>

      <footer class="mt-auto border-t border-ink/10 px-4 py-5 text-[10px] text-ink-soft/65 sm:px-6 lg:px-8">
        <div class="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <p>© 2026 YunZhai · 一方云斋，尽藏万象模型</p>
          <p>RustFS 私有存储 · CLI 上传下载 · MongoDB 元数据</p>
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
        class="fixed bottom-6 left-1/2 z-[70] flex max-w-[calc(100vw-2rem)] -translate-x-1/2 items-center gap-2.5 rounded-full border border-white/10 bg-ink px-5 py-3 text-xs font-medium text-white shadow-2xl"
        role="status"
        aria-live="polite"
      >
        <span class="grid h-5 w-5 shrink-0 place-items-center rounded-full bg-jade text-white">
          <AppIcon name="check" class="h-3 w-3" />
        </span>
        <span class="truncate">{{ toastMessage }}</span>
      </div>
    </Transition>
  </div>
</template>

