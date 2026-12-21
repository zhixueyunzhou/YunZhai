<script setup lang="ts">
import { computed, defineComponent, h, onBeforeUnmount, onMounted, ref } from 'vue'

type ArtifactKind = '模型' | '数据集'
type ArtifactFilter = '全部' | ArtifactKind

interface ArtifactItem {
  id: number
  name: string
  source: string
  kind: ArtifactKind
  category: string
  monogram: string
  size: string
  updated: string
  path: string
  tone: string
  stored: boolean
}

interface NavItem {
  id: string
  label: string
  icon: string
  target?: string
  filter?: ArtifactKind
  count?: string
  action?: string
}

const iconPaths: Record<string, string> = {
  dashboard: 'M4 4h6v6H4zM14 4h6v10h-6zM4 14h6v6H4zM14 18h6v2h-6z',
  cube: 'm12 2.8 8 4.4v9.6l-8 4.4-8-4.4V7.2l8-4.4Zm-8 4.4 8 4.4 8-4.4M12 11.6v9.6',
  layers: 'm12 3 9 4.5-9 4.5-9-4.5L12 3Zm-9 8.5 9 4.5 9-4.5M3 16l9 4.5 9-4.5',
  database:
    'M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3Zm0 0v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6',
  sync: 'M20 7v5h-5M4 17v-5h5M6.1 8a7 7 0 0 1 11.4-1L20 12M4 12l2.5 5a7 7 0 0 0 11.4-1',
  refresh: 'M20 7v5h-5M4 17v-5h5M6.1 8a7 7 0 0 1 11.4-1L20 12M4 12l2.5 5a7 7 0 0 0 11.4-1',
  key: 'M15 7a4 4 0 1 1-3.8 5.2L4 19.4V21h3v-2h2v-2h2l1.2-1.2A4 4 0 0 1 15 7Zm0 1.5h.01',
  terminal: 'm4 6 5 5-5 5M12 17h8',
  settings: 'M4 7h10M18 7h2M4 17h2M10 17h10M8 5v4M16 15v4',
  search: 'M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14Zm5 12 5 5',
  bell: 'M18 9a6 6 0 0 0-12 0c0 7-3 7-3 7h18s-3 0-3-7ZM10 20h4',
  plus: 'M12 5v14M5 12h14',
  upload: 'M12 16V4m0 0L7 9m5-5 5 5M5 20h14',
  download: 'M12 4v12m0 0 5-5m-5 5-5-5M5 20h14',
  check: 'm5 12 4 4L19 6',
  copy: 'M9 9h10v10H9zM5 15H4V5h10v1',
  chevronRight: 'm9 6 6 6-6 6',
  help: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM9.5 9a2.7 2.7 0 1 1 4.3 2.2c-1.2.8-1.8 1.3-1.8 2.8M12 18h.01',
  menu: 'M4 7h16M4 12h16M4 17h16',
  close: 'm6 6 12 12M18 6 6 18',
  shield: 'M12 3 20 6v6c0 5-3.4 8-8 9-4.6-1-8-4-8-9V6l8-3Zm-3 9 2 2 4-4',
  folder: 'M3 7a2 2 0 0 1 2-2h5l2 2h7a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7Z',
  arrowRight: 'M4 12h16m-6-6 6 6-6 6',
  external: 'M7 17 17 7M8 7h9v9',
}

const AppIcon = defineComponent({
  name: 'AppIcon',
  props: {
    name: { type: String, required: true },
  },
  setup(props) {
    return () =>
      h(
        'svg',
        {
          viewBox: '0 0 24 24',
          fill: 'none',
          'aria-hidden': 'true',
        },
        [
          h('path', {
            d: iconPaths[props.name] ?? '',
            stroke: 'currentColor',
            'stroke-width': '1.8',
            'stroke-linecap': 'round',
            'stroke-linejoin': 'round',
          }),
        ],
      )
  },
})

const mainNav: NavItem[] = [
  { id: 'workbench', label: '工作台', icon: 'dashboard', target: '#top' },
  { id: 'models', label: '模型仓库', icon: 'cube', target: '#artifacts', filter: '模型', count: '128' },
  { id: 'datasets', label: '数据集仓库', icon: 'layers', target: '#artifacts', filter: '数据集', count: '36' },
  { id: 'storage', label: '存储管理', icon: 'database', target: '#storage' },
  { id: 'tasks', label: '同步任务', icon: 'sync', target: '#tasks', count: '1' },
]

const systemNav: NavItem[] = [
  { id: 'cli', label: 'CLI 与 API', icon: 'terminal', action: 'CLI 与 API 文档正在整理中' },
  { id: 'access', label: '访问凭证', icon: 'key', action: '访问凭证模块将在后续接入' },
  { id: 'settings', label: '系统设置', icon: 'settings', action: '系统设置模块将在后续接入' },
]

const artifacts: ArtifactItem[] = [
  {
    id: 1,
    name: 'Qwen2.5-7B-Instruct',
    source: 'Qwen',
    kind: '模型',
    category: '语言模型',
    monogram: 'Q',
    size: '15.2 GB',
    updated: '2 分钟前',
    path: 'models/qwen2.5-7b',
    tone: 'border-[#d7e4db] bg-[#e8f0eb] text-[#1f6f5c]',
    stored: true,
  },
  {
    id: 2,
    name: 'DeepSeek-R1-Distill-Qwen-7B',
    source: 'deepseek-ai',
    kind: '模型',
    category: '推理模型',
    monogram: '深',
    size: '15.2 GB',
    updated: '今天 10:24',
    path: 'models/deepseek-r1-7b',
    tone: 'border-[#d9e4e9] bg-[#e7eef2] text-[#315f74]',
    stored: false,
  },
  {
    id: 3,
    name: 'Open-Orca/OpenOrca',
    source: 'Open-Orca',
    kind: '数据集',
    category: '指令数据',
    monogram: 'O',
    size: '3.4 GB',
    updated: '昨天',
    path: 'datasets/open-orca',
    tone: 'border-[#e6dfc8] bg-[#f2eddc] text-[#796526]',
    stored: true,
  },
  {
    id: 4,
    name: 'FLUX.1-dev',
    source: 'black-forest-labs',
    kind: '模型',
    category: '视觉生成',
    monogram: 'F',
    size: '23.8 GB',
    updated: '2 天前',
    path: 'models/flux.1-dev',
    tone: 'border-[#eed9cc] bg-[#f5e9e1] text-[#b35d3d]',
    stored: true,
  },
  {
    id: 5,
    name: 'Whisper-Large-v3',
    source: 'openai',
    kind: '模型',
    category: '语音识别',
    monogram: 'W',
    size: '3.1 GB',
    updated: '3 天前',
    path: 'models/whisper-large-v3',
    tone: 'border-[#d6e4e8] bg-[#e7f0f2] text-[#357181]',
    stored: true,
  },
  {
    id: 6,
    name: 'Salesforce/wikitext',
    source: 'Salesforce',
    kind: '数据集',
    category: '文本语料',
    monogram: 'W',
    size: '1.1 GB',
    updated: '1 周前',
    path: 'datasets/wikitext',
    tone: 'border-[#e3d9be] bg-[#f0ead9] text-[#80652a]',
    stored: false,
  },
]

const stats = [
  {
    id: 'models',
    label: '模型仓库',
    value: '128',
    unit: '件模型',
    detail: '本周新增 6 件',
    icon: 'cube',
    tone: 'bg-[#e7efe9] text-jade',
  },
  {
    id: 'datasets',
    label: '数据集仓库',
    value: '36',
    unit: '件数据集',
    detail: '本周新增 2 件',
    icon: 'layers',
    tone: 'bg-[#f2eddc] text-[#8a7029]',
  },
  {
    id: 'storage',
    label: '已用存储',
    value: '4.6 TB',
    unit: '/ 8 TB',
    detail: '已使用 58%',
    icon: 'database',
    tone: 'bg-[#e4eef1] text-[#3e7c8d]',
  },
  {
    id: 'tasks',
    label: '同步任务',
    value: '3',
    unit: '个任务',
    detail: '1 进行中 · 2 已完成',
    icon: 'sync',
    tone: 'bg-[#f4e6dc] text-[#b35d3d]',
  },
]

const syncTasks = [
  {
    id: 1,
    name: 'Qwen2.5-7B-Instruct',
    kind: '模型',
    action: '拉取',
    progress: 72,
    status: '同步中',
    detail: '12 个对象 · 5.2 MB/s',
    icon: 'download',
    barClass: 'bg-jade',
    statusClass: 'bg-jade-light text-jade',
  },
  {
    id: 2,
    name: 'Open-Orca/OpenOrca',
    kind: '数据集',
    action: '上传',
    progress: 100,
    status: '已完成',
    detail: '8 个分片 · 3.4 GB',
    icon: 'upload',
    barClass: 'bg-[#b89a3d]',
    statusClass: 'bg-[#f2eddc] text-[#80652a]',
  },
  {
    id: 3,
    name: 'FLUX.1-dev',
    kind: '模型',
    action: '拉取',
    progress: 100,
    status: '已完成',
    detail: '18 个对象 · 23.8 GB',
    icon: 'download',
    barClass: 'bg-[#4c8198]',
    statusClass: 'bg-[#e4eef1] text-[#357181]',
  },
]

const filters: ArtifactFilter[] = ['全部', '模型', '数据集']

const activeNav = ref('workbench')
const assetFilter = ref<ArtifactFilter>('全部')
const searchQuery = ref('')
const mobileMenuOpen = ref(false)
const archivedItems = ref<number[]>([])
const copiedTarget = ref('')
const toastMessage = ref('')
const headerSearch = ref<HTMLInputElement | null>(null)

let toastTimer: ReturnType<typeof setTimeout> | undefined
let copyTimer: ReturnType<typeof setTimeout> | undefined

const filteredArtifacts = computed(() => {
  const query = searchQuery.value.trim().toLowerCase()

  return artifacts.filter((item) => {
    const matchesType = assetFilter.value === '全部' || item.kind === assetFilter.value
    const matchesQuery =
      !query ||
      [item.name, item.source, item.kind, item.category, item.path]
        .join(' ')
        .toLowerCase()
        .includes(query)

    return matchesType && matchesQuery
  })
})

function notify(message: string) {
  toastMessage.value = message
  if (toastTimer) clearTimeout(toastTimer)
  toastTimer = setTimeout(() => {
    toastMessage.value = ''
  }, 2600)
}

function scrollTo(target: string) {
  if (target === '#top') {
    window.scrollTo({ top: 0, behavior: 'smooth' })
    return
  }

  document.querySelector(target)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

function handleNav(item: NavItem) {
  mobileMenuOpen.value = false

  if (item.action) {
    notify(item.action)
    return
  }

  activeNav.value = item.id
  if (item.filter) assetFilter.value = item.filter
  if (item.target) scrollTo(item.target)
}

function selectAssetFilter(filter: ArtifactFilter) {
  assetFilter.value = filter
}

function submitSearch() {
  scrollTo('#artifacts')
}

function isStored(item: ArtifactItem) {
  return item.stored || archivedItems.value.includes(item.id)
}

function pullOrArchive(item: ArtifactItem) {
  if (isStored(item)) {
    notify(`已生成 ${item.name} 的拉取命令`)
    return
  }

  archivedItems.value = [...archivedItems.value, item.id]
  notify(`已将 ${item.name} 归档至私有藏馆`)
}

async function copyText(text: string, target: string, message: string) {
  try {
    await navigator.clipboard.writeText(text)
  } catch {
    // 剪贴板不可用时保留界面反馈，不阻塞原型操作。
  }

  copiedTarget.value = target
  notify(message)
  if (copyTimer) clearTimeout(copyTimer)
  copyTimer = setTimeout(() => {
    copiedTarget.value = ''
  }, 1800)
}

function copyCommand() {
  void copyText(
    'yunzhai pull Qwen/Qwen2.5-7B-Instruct --type model',
    'command',
    '拉取命令已复制',
  )
}

function copyEndpoint() {
  void copyText('s3://yunzhai-vault', 'endpoint', 'S3 地址已复制')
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

onMounted(() => window.addEventListener('keydown', handleKeyboard))

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleKeyboard)
  if (toastTimer) clearTimeout(toastTimer)
  if (copyTimer) clearTimeout(copyTimer)
})
</script>

<template>
  <div id="top" class="min-h-screen bg-[#f4f4ee] text-ink">
    <!-- 移动端遮罩 -->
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

    <!-- 左侧导航 -->
    <aside
      class="fixed inset-y-0 left-0 z-50 flex w-[248px] flex-col border-r border-ink/10 bg-[#fafaf6] transition-transform duration-300 lg:translate-x-0"
      :class="mobileMenuOpen ? 'translate-x-0' : '-translate-x-full'"
      aria-label="主导航"
    >
      <div class="flex h-[68px] items-center justify-between border-b border-ink/10 px-4">
        <button type="button" class="group flex items-center gap-3 text-left" @click="handleNav(mainNav[0]!)">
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
              <path d="M11.5 23.5h10.2M13.8 18.8h6.1" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" />
            </svg>
            <span class="absolute -right-1 -top-1 h-2.5 w-2.5 rounded-full bg-seal ring-2 ring-[#fafaf6]" />
          </span>
          <span class="flex flex-col">
            <span class="font-display text-[21px] font-bold leading-none tracking-[0.08em]">云斋</span>
            <span class="mt-1 text-[9px] font-semibold uppercase leading-none tracking-[0.28em] text-ink-soft">
              YunZhai
            </span>
          </span>
        </button>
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
        <button
          type="button"
          class="flex w-full items-center gap-3 rounded-2xl border border-ink/10 bg-white px-3 py-3 text-left shadow-[0_8px_24px_-20px_rgba(23,35,29,0.4)] transition hover:border-ink/20"
          @click="notify('当前已连接到私有藏馆')"
        >
          <span class="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-jade-light text-jade">
            <AppIcon name="shield" class="h-[18px] w-[18px]" />
          </span>
          <span class="min-w-0 flex-1">
            <span class="block text-[13px] font-semibold text-ink">私有藏馆</span>
            <span class="mt-0.5 block truncate font-mono text-[9px] text-ink-soft">s3://yunzhai-vault</span>
          </span>
          <AppIcon name="chevronRight" class="h-4 w-4 shrink-0 text-ink-soft/60" />
        </button>
      </div>

      <nav class="flex-1 overflow-y-auto px-3 py-5">
        <p class="px-3 text-[10px] font-bold uppercase tracking-[0.18em] text-ink-soft/65">工作区</p>
        <div class="mt-2 space-y-1">
          <button
            v-for="item in mainNav"
            :key="item.id"
            type="button"
            class="relative flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-[13px] font-medium transition"
            :class="
              activeNav === item.id
                ? 'bg-[#e7efe9] font-semibold text-jade'
                : 'text-ink-soft hover:bg-white hover:text-ink'
            "
            @click="handleNav(item)"
          >
            <span
              v-if="activeNav === item.id"
              class="absolute -left-3 h-5 w-1 rounded-r-full bg-jade"
            />
            <AppIcon :name="item.icon" class="h-[18px] w-[18px] shrink-0" />
            <span class="flex-1">{{ item.label }}</span>
            <span
              v-if="item.count"
              class="rounded-full px-2 py-0.5 text-[10px] font-bold"
              :class="activeNav === item.id ? 'bg-white/80 text-jade' : 'bg-ink/5 text-ink-soft'"
            >
              {{ item.count }}
            </span>
          </button>
        </div>

        <p class="mt-7 px-3 text-[10px] font-bold uppercase tracking-[0.18em] text-ink-soft/65">系统</p>
        <div class="mt-2 space-y-1">
          <button
            v-for="item in systemNav"
            :key="item.id"
            type="button"
            class="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-[13px] font-medium text-ink-soft transition hover:bg-white hover:text-ink"
            @click="handleNav(item)"
          >
            <AppIcon :name="item.icon" class="h-[18px] w-[18px] shrink-0" />
            <span class="flex-1">{{ item.label }}</span>
            <AppIcon name="external" class="h-3.5 w-3.5 opacity-45" />
          </button>
        </div>
      </nav>

      <div class="border-t border-ink/10 p-3">
        <div class="rounded-2xl border border-ink/10 bg-white p-3.5">
          <div class="flex items-center justify-between">
            <span class="text-[11px] font-semibold text-ink">存储用量</span>
            <span class="font-mono text-[10px] font-semibold text-jade">58%</span>
          </div>
          <div class="mt-2.5 h-1.5 overflow-hidden rounded-full bg-ink/5">
            <div class="flex h-full w-[58%] overflow-hidden rounded-full">
              <div class="h-full w-[40%] bg-jade" />
              <div class="h-full w-[60%] bg-[#bea248]" />
            </div>
          </div>
          <div class="mt-2 flex items-center justify-between text-[10px] text-ink-soft">
            <span>4.6 TB 已用</span>
            <span>共 8 TB</span>
          </div>
        </div>

        <div class="mt-3 flex items-center gap-3 px-1 py-1">
          <span class="grid h-9 w-9 place-items-center rounded-full bg-ink font-display text-sm font-bold text-white">
            斋
          </span>
          <div class="min-w-0 flex-1">
            <p class="truncate text-xs font-semibold text-ink">藏馆管理员</p>
            <p class="mt-0.5 truncate text-[10px] text-ink-soft">admin@yunzhai.local</p>
          </div>
          <span class="h-2 w-2 rounded-full bg-[#3c9a76]" title="在线" />
        </div>
      </div>
    </aside>

    <!-- 右侧工作区 -->
    <div class="lg:pl-[248px]">
      <!-- 顶栏 -->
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
              云斋 <span class="mx-1.5 text-ink/25">/</span>
              <span class="font-semibold text-ink">工作台</span>
            </p>
            <p class="font-display text-lg font-bold sm:hidden">工作台</p>
          </div>

          <form class="ml-auto hidden min-w-0 flex-1 justify-end sm:flex" @submit.prevent="submitSearch">
            <label class="relative block w-full max-w-[360px]">
              <span class="sr-only">搜索模型、数据集或对象</span>
              <AppIcon
                name="search"
                class="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-soft"
              />
              <input
                ref="headerSearch"
                v-model="searchQuery"
                type="search"
                placeholder="搜索模型、数据集或对象..."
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
            <span
              class="hidden items-center gap-1.5 rounded-full border border-ink/10 bg-white/70 px-3 py-2 text-[10px] font-semibold text-ink-soft xl:flex"
            >
              <span class="h-1.5 w-1.5 animate-pulse-soft rounded-full bg-[#3c9a76]" />
              S3 已连接
            </span>
            <button
              type="button"
              class="grid h-10 w-10 place-items-center rounded-xl text-ink-soft transition hover:bg-white hover:text-ink"
              aria-label="帮助"
              @click="notify('帮助中心正在整理中')"
            >
              <AppIcon name="help" class="h-[19px] w-[19px]" />
            </button>
            <button
              type="button"
              class="relative grid h-10 w-10 place-items-center rounded-xl text-ink-soft transition hover:bg-white hover:text-ink"
              aria-label="通知"
              @click="notify('暂无新的系统通知')"
            >
              <AppIcon name="bell" class="h-[19px] w-[19px]" />
              <span class="absolute right-2.5 top-2.5 h-1.5 w-1.5 rounded-full bg-seal ring-2 ring-[#f4f4ee]" />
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

      <main class="mx-auto max-w-[1540px] px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
        <!-- 工作台标题 -->
        <section class="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <div class="flex items-center gap-2 text-[11px] font-medium text-ink-soft">
              <span class="h-1.5 w-1.5 rounded-full bg-[#3c9a76]" />
              私有存储运行正常
            </div>
            <h1 class="mt-2 font-display text-3xl font-bold tracking-[-0.03em] text-ink sm:text-[34px]">
              工作台
            </h1>
            <p class="mt-2 text-sm text-ink-soft">模型、数据集与存储节点，一屏尽览。</p>
          </div>

          <div class="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              class="inline-flex items-center gap-2 rounded-xl border border-ink/10 bg-white px-4 py-2.5 text-xs font-semibold text-ink transition hover:border-ink/20 hover:bg-[#fbfbf8]"
              @click="notify('工作台数据已刷新')"
            >
              <AppIcon name="refresh" class="h-4 w-4 text-ink-soft" />
              刷新数据
            </button>
            <button
              type="button"
              class="inline-flex items-center gap-2 rounded-xl bg-ink px-4 py-2.5 text-xs font-semibold text-white shadow-soft transition hover:-translate-y-0.5 hover:bg-jade-dark"
              @click="notify('上传入口将在 CLI / API 接入后开放')"
            >
              <AppIcon name="plus" class="h-4 w-4" />
              上传藏品
            </button>
          </div>
        </section>

        <!-- 指标卡 -->
        <section class="mt-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4" aria-label="数据概览">
          <article
            v-for="stat in stats"
            :key="stat.id"
            class="rounded-[20px] border border-ink/10 bg-white p-5 shadow-[0_12px_35px_-30px_rgba(23,35,29,0.35)] transition duration-300 hover:-translate-y-0.5 hover:border-ink/20"
          >
            <div class="flex items-start justify-between gap-3">
              <p class="text-xs font-medium text-ink-soft">{{ stat.label }}</p>
              <span class="grid h-9 w-9 place-items-center rounded-xl" :class="stat.tone">
                <AppIcon :name="stat.icon" class="h-[18px] w-[18px]" />
              </span>
            </div>
            <div class="mt-4 flex items-baseline gap-2">
              <p class="font-display text-[30px] font-bold leading-none tracking-[-0.035em] text-ink">
                {{ stat.value }}
              </p>
              <span class="text-[11px] font-medium text-ink-soft">{{ stat.unit }}</span>
            </div>
            <div v-if="stat.id === 'storage'" class="mt-4 h-1.5 overflow-hidden rounded-full bg-ink/5">
              <div class="h-full w-[58%] rounded-full bg-jade" />
            </div>
            <p class="mt-3 border-t border-ink/8 pt-3 text-[11px] text-ink-soft">
              {{ stat.detail }}
            </p>
          </article>
        </section>

        <!-- 主内容区 -->
        <div class="mt-5 grid gap-5 xl:grid-cols-[minmax(0,1.65fr)_minmax(330px,0.78fr)]">
          <!-- 最近藏品 -->
          <section
            id="artifacts"
            class="scroll-mt-24 overflow-hidden rounded-[22px] border border-ink/10 bg-white shadow-[0_16px_45px_-34px_rgba(23,35,29,0.35)]"
          >
            <div class="border-b border-ink/10 p-5 sm:p-6">
              <div class="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
                <div>
                  <h2 class="font-display text-xl font-bold tracking-[-0.02em] text-ink">最近藏品</h2>
                  <p class="mt-1 text-xs text-ink-soft">最近更新与归档的模型和数据集</p>
                </div>
                <button
                  type="button"
                  class="inline-flex items-center gap-1.5 text-xs font-semibold text-jade transition hover:text-jade-dark"
                  @click="notify('完整的藏品目录正在整理中')"
                >
                  查看全部
                  <AppIcon name="arrowRight" class="h-3.5 w-3.5" />
                </button>
              </div>

              <div class="mt-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <div class="flex flex-wrap items-center gap-1.5">
                  <button
                    v-for="filter in filters"
                    :key="filter"
                    type="button"
                    class="rounded-lg px-3 py-2 text-[11px] font-semibold transition"
                    :class="
                      assetFilter === filter
                        ? 'bg-ink text-white shadow-sm'
                        : 'bg-paper text-ink-soft hover:bg-paper-deep hover:text-ink'
                    "
                    @click="selectAssetFilter(filter)"
                  >
                    {{ filter }}
                  </button>
                  <span class="ml-1.5 text-[11px] text-ink-soft/65">
                    {{ filteredArtifacts.length }} 件
                  </span>
                </div>

                <label class="relative block sm:hidden">
                  <span class="sr-only">搜索藏品</span>
                  <AppIcon
                    name="search"
                    class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-soft"
                  />
                  <input
                    v-model="searchQuery"
                    type="search"
                    placeholder="搜索藏品..."
                    class="h-10 w-full rounded-xl border border-ink/10 bg-paper pl-9 pr-3 text-xs outline-none focus:border-jade/40"
                  />
                </label>
              </div>
            </div>

            <div v-if="filteredArtifacts.length">
              <div
                class="hidden grid-cols-[minmax(0,2fr)_88px_88px_86px_74px] gap-3 border-b border-ink/8 bg-[#fbfbf8] px-6 py-2.5 text-[10px] font-semibold uppercase tracking-[0.1em] text-ink-soft/70 sm:grid"
              >
                <span>藏品</span>
                <span>类型</span>
                <span>大小</span>
                <span>状态</span>
                <span class="text-right">操作</span>
              </div>

              <div class="divide-y divide-ink/8">
                <article
                  v-for="item in filteredArtifacts"
                  :key="item.id"
                  class="group grid grid-cols-[minmax(0,1fr)_auto] items-center gap-4 px-5 py-4 transition hover:bg-[#fbfbf8] sm:grid-cols-[minmax(0,2fr)_88px_88px_86px_74px] sm:px-6"
                >
                  <div class="flex min-w-0 items-center gap-3.5">
                    <span
                      class="grid h-11 w-11 shrink-0 place-items-center rounded-[14px] border font-display text-base font-bold"
                      :class="item.tone"
                    >
                      {{ item.monogram }}
                    </span>
                    <div class="min-w-0">
                      <h3 class="truncate text-[13px] font-semibold text-ink">{{ item.name }}</h3>
                      <p class="mt-1 truncate text-[10px] text-ink-soft">
                        {{ item.source }} · {{ item.category }}
                        <span class="sm:hidden"> · {{ item.size }} · {{ item.updated }}</span>
                      </p>
                    </div>
                  </div>

                  <span class="hidden sm:block">
                    <span
                      class="inline-flex rounded-md px-2 py-1 text-[10px] font-semibold"
                      :class="
                        item.kind === '模型'
                          ? 'bg-jade-light text-jade'
                          : 'bg-[#f2eddc] text-[#80652a]'
                      "
                    >
                      {{ item.kind }}
                    </span>
                  </span>

                  <span class="hidden text-[11px] font-semibold text-ink sm:block">{{ item.size }}</span>

                  <span class="hidden sm:block">
                    <span
                      class="inline-flex items-center gap-1.5 text-[10px] font-semibold"
                      :class="isStored(item) ? 'text-jade' : 'text-ink-soft'"
                    >
                      <span
                        class="h-1.5 w-1.5 rounded-full"
                        :class="isStored(item) ? 'bg-[#3c9a76]' : 'bg-ink/20'"
                      />
                      {{ isStored(item) ? '已归档' : '未归档' }}
                    </span>
                  </span>

                  <button
                    type="button"
                    class="inline-flex items-center justify-center gap-1.5 justify-self-end rounded-lg px-3 py-2 text-[10px] font-bold transition"
                    :class="
                      isStored(item)
                        ? 'bg-ink text-white hover:bg-jade-dark'
                        : 'border border-ink/12 bg-white text-ink hover:border-ink/25 hover:bg-paper'
                    "
                    @click="pullOrArchive(item)"
                  >
                    <AppIcon :name="isStored(item) ? 'download' : 'upload'" class="h-3.5 w-3.5" />
                    {{ isStored(item) ? '拉取' : '归档' }}
                  </button>
                </article>
              </div>
            </div>

            <div v-else class="flex flex-col items-center px-6 py-14 text-center">
              <span class="grid h-12 w-12 place-items-center rounded-2xl bg-paper text-ink-soft">
                <AppIcon name="search" class="h-5 w-5" />
              </span>
              <h3 class="mt-4 font-display text-lg font-bold">没有找到匹配的藏品</h3>
              <p class="mt-1.5 text-xs text-ink-soft">换一个关键词，或者回到全部类型。</p>
              <button
                type="button"
                class="mt-4 rounded-lg bg-ink px-4 py-2 text-[11px] font-semibold text-white"
                @click="
                  searchQuery = '';
                  assetFilter = '全部'
                "
              >
                查看全部
              </button>
            </div>
          </section>

          <!-- 右侧信息卡 -->
          <aside class="flex flex-col gap-5">
            <!-- 存储概览 -->
            <section
              id="storage"
              class="scroll-mt-24 rounded-[22px] border border-ink/10 bg-white p-5 shadow-[0_16px_45px_-34px_rgba(23,35,29,0.35)] sm:p-6"
            >
              <div class="flex items-start justify-between gap-3">
                <div>
                  <h2 class="font-display text-xl font-bold tracking-[-0.02em]">存储概览</h2>
                  <p class="mt-1 text-xs text-ink-soft">S3 兼容对象存储</p>
                </div>
                <span
                  class="inline-flex items-center gap-1.5 rounded-full bg-jade-light px-2.5 py-1.5 text-[10px] font-bold text-jade"
                >
                  <span class="h-1.5 w-1.5 rounded-full bg-jade" />
                  已连接
                </span>
              </div>

              <div class="mt-6 flex items-center gap-5">
                <div
                  class="relative h-[112px] w-[112px] shrink-0 rounded-full p-2.5"
                  style="background: conic-gradient(#1f6f5c 0 24%, #bea248 24% 58%, #e9ebe5 58% 100%)"
                >
                  <div class="grid h-full w-full place-items-center rounded-full bg-white text-center">
                    <div>
                      <p class="font-display text-2xl font-bold leading-none text-ink">58%</p>
                      <p class="mt-1 text-[9px] font-medium text-ink-soft">已使用</p>
                    </div>
                  </div>
                </div>

                <div class="min-w-0 flex-1 space-y-3">
                  <div class="flex items-center justify-between gap-2">
                    <span class="flex items-center gap-2 text-[11px] text-ink-soft">
                      <span class="h-2 w-2 rounded-full bg-jade" />
                      模型
                    </span>
                    <span class="text-[11px] font-semibold text-ink">1.9 TB</span>
                  </div>
                  <div class="flex items-center justify-between gap-2">
                    <span class="flex items-center gap-2 text-[11px] text-ink-soft">
                      <span class="h-2 w-2 rounded-full bg-[#bea248]" />
                      数据集
                    </span>
                    <span class="text-[11px] font-semibold text-ink">2.7 TB</span>
                  </div>
                  <div class="flex items-center justify-between gap-2">
                    <span class="flex items-center gap-2 text-[11px] text-ink-soft">
                      <span class="h-2 w-2 rounded-full bg-[#e1e3dd]" />
                      可用
                    </span>
                    <span class="text-[11px] font-semibold text-ink">3.4 TB</span>
                  </div>
                </div>
              </div>

              <div class="mt-6 rounded-xl border border-ink/10 bg-[#fbfbf8] p-3.5">
                <div class="flex items-center justify-between gap-3">
                  <div class="min-w-0">
                    <p class="text-[9px] font-bold uppercase tracking-[0.14em] text-ink-soft/65">
                      S3 Endpoint
                    </p>
                    <p class="mt-1 truncate font-mono text-[11px] text-ink">s3://yunzhai-vault</p>
                  </div>
                  <button
                    type="button"
                    class="grid h-8 w-8 shrink-0 place-items-center rounded-lg border border-ink/10 bg-white text-ink-soft transition hover:text-ink"
                    aria-label="复制 S3 地址"
                    @click="copyEndpoint"
                  >
                    <AppIcon
                      :name="copiedTarget === 'endpoint' ? 'check' : 'copy'"
                      class="h-3.5 w-3.5"
                    />
                  </button>
                </div>
              </div>

              <div class="mt-4 flex items-center justify-between border-t border-ink/8 pt-4 text-[10px] text-ink-soft">
                <span>对象存储 · 私有化部署</span>
                <span class="font-semibold text-jade">运行正常</span>
              </div>
            </section>

            <!-- CLI 卡片 -->
            <section class="overflow-hidden rounded-[22px] bg-[#15251f] p-5 text-white shadow-card sm:p-6">
              <div class="flex items-start justify-between gap-3">
                <div>
                  <div class="flex items-center gap-2 text-[10px] font-bold uppercase tracking-[0.16em] text-[#90c7b3]">
                    <AppIcon name="terminal" class="h-3.5 w-3.5" />
                    Quick CLI
                  </div>
                  <h2 class="mt-2 font-display text-lg font-bold">从命令行接入</h2>
                </div>
                <button
                  type="button"
                  class="rounded-lg border border-white/10 px-2.5 py-1.5 text-[10px] font-medium text-white/55 transition hover:bg-white/5 hover:text-white"
                  @click="notify('CLI 文档正在整理中')"
                >
                  文档
                </button>
              </div>

              <div class="mt-4 rounded-xl border border-white/10 bg-[#0c1813] p-3.5 font-mono text-[11px] leading-6">
                <p class="overflow-x-auto whitespace-nowrap">
                  <span class="text-[#e79c86]">$</span>
                  <span class="text-white/90"> yunzhai pull Qwen/Qwen2.5-7B-Instruct</span>
                </p>
                <p class="overflow-x-auto whitespace-nowrap">
                  <span class="text-[#e79c86]">$</span>
                  <span class="text-white/55"> yunzhai push ./data --type dataset</span>
                </p>
              </div>

              <div class="mt-4 flex items-center justify-between gap-3">
                <p class="text-[10px] text-white/40">兼容 S3 · 支持上传与拉取</p>
                <button
                  type="button"
                  class="inline-flex items-center gap-1.5 rounded-lg bg-white/10 px-3 py-2 text-[10px] font-semibold text-white transition hover:bg-white/15"
                  @click="copyCommand"
                >
                  <AppIcon
                    :name="copiedTarget === 'command' ? 'check' : 'copy'"
                    class="h-3.5 w-3.5"
                  />
                  {{ copiedTarget === 'command' ? '已复制' : '复制命令' }}
                </button>
              </div>
            </section>
          </aside>
        </div>

        <!-- 同步任务 -->
        <section
          id="tasks"
          class="mt-5 scroll-mt-24 rounded-[22px] border border-ink/10 bg-white p-5 shadow-[0_16px_45px_-34px_rgba(23,35,29,0.35)] sm:p-6"
        >
          <div class="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
            <div>
              <h2 class="font-display text-xl font-bold tracking-[-0.02em]">同步任务</h2>
              <p class="mt-1 text-xs text-ink-soft">最近的上传与拉取进度</p>
            </div>
            <button
              type="button"
              class="inline-flex items-center gap-1.5 self-start rounded-lg border border-ink/10 bg-white px-3 py-2 text-[11px] font-semibold text-ink transition hover:border-ink/20 hover:bg-paper"
              @click="notify('新建同步入口将在 API 接入后开放')"
            >
              <AppIcon name="plus" class="h-3.5 w-3.5" />
              新建同步
            </button>
          </div>

          <div class="mt-5 grid gap-3 lg:grid-cols-3">
            <article
              v-for="task in syncTasks"
              :key="task.id"
              class="rounded-2xl border border-ink/10 bg-[#fbfbf8] p-4"
            >
              <div class="flex items-start justify-between gap-3">
                <div class="flex min-w-0 items-center gap-3">
                  <span
                    class="grid h-9 w-9 shrink-0 place-items-center rounded-xl"
                    :class="task.action === '上传' ? 'bg-[#f2eddc] text-[#80652a]' : 'bg-jade-light text-jade'"
                  >
                    <AppIcon :name="task.icon" class="h-4 w-4" />
                  </span>
                  <div class="min-w-0">
                    <p class="truncate text-xs font-semibold text-ink">{{ task.name }}</p>
                    <p class="mt-1 text-[10px] text-ink-soft">{{ task.action }} · {{ task.kind }}</p>
                  </div>
                </div>
                <span
                  class="shrink-0 rounded-full px-2 py-1 text-[9px] font-bold"
                  :class="task.statusClass"
                >
                  {{ task.status }}
                </span>
              </div>

              <div class="mt-4 h-1.5 overflow-hidden rounded-full bg-ink/5">
                <div
                  class="h-full rounded-full transition-all duration-500"
                  :class="task.barClass"
                  :style="{ width: `${task.progress}%` }"
                />
              </div>
              <div class="mt-2.5 flex items-center justify-between gap-3 text-[10px] text-ink-soft">
                <span>{{ task.detail }}</span>
                <span class="font-mono font-semibold text-ink">{{ task.progress }}%</span>
              </div>
            </article>
          </div>
        </section>

        <footer
          class="mt-7 flex flex-col gap-2 border-t border-ink/10 py-5 text-[10px] text-ink-soft/65 sm:flex-row sm:items-center sm:justify-between"
        >
          <p>© 2026 YunZhai · 一方云斋，尽藏万象模型</p>
          <p>S3 私有存储 · 模型与数据集管理 · CLI / API</p>
        </footer>
      </main>
    </div>

    <!-- 轻提示 -->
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
        class="fixed bottom-6 left-1/2 z-[70] flex -translate-x-1/2 items-center gap-2.5 rounded-full border border-white/10 bg-ink px-5 py-3 text-xs font-medium text-white shadow-2xl"
        role="status"
        aria-live="polite"
      >
        <span class="grid h-5 w-5 place-items-center rounded-full bg-jade text-white">
          <AppIcon name="check" class="h-3 w-3" />
        </span>
        {{ toastMessage }}
      </div>
    </Transition>
  </div>
</template>
