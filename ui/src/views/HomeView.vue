<script setup lang="ts">
import { computed, defineComponent, h, onBeforeUnmount, onMounted, reactive, ref } from 'vue'

type ModelStatus = 'uploading' | 'ready' | 'failed'
type ModelFilter = '全部' | '已存储' | '上传中' | '失败'

interface ModelRecord {
  id: string
  name: string
  source_folder: string
  bucket: string
  prefix: string
  status: ModelStatus
  file_count: number
  size_bytes: number
  error: string | null
  created_at: string
  updated_at: string
}

interface ModelsResponse {
  items: ModelRecord[]
  total: number
  total_bytes: number
}

interface HealthResponse {
  status: 'ok' | 'degraded'
  mongo: {
    ok: boolean
  }
  s3: {
    ok: boolean
    bucket: string
    endpoint: string
  }
}

interface NavItem {
  id: string
  label: string
  icon: string
  target?: string
  filter?: ModelFilter
  count?: number
  action?: string
}

interface UploadState {
  active: boolean
  modelId: string
  modelName: string
  currentFile: string
  currentIndex: number
  totalFiles: number
  completedBytes: number
  currentLoaded: number
  totalBytes: number
  error: string
}

const iconPaths: Record<string, string> = {
  dashboard: 'M4 4h6v6H4zM14 4h6v10h-6zM4 14h6v6H4zM14 18h6v2h-6z',
  cube: 'm12 2.8 8 4.4v9.6l-8 4.4-8-4.4V7.2l8-4.4Zm-8 4.4 8 4.4 8-4.4M12 11.6v9.6',
  database:
    'M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3Zm0 0v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6',
  upload: 'M12 16V4m0 0L7 9m5-5 5 5M5 20h14',
  refresh: 'M20 7v5h-5M4 17v-5h5M6.1 8a7 7 0 0 1 11.4-1L20 12M4 12l2.5 5a7 7 0 0 0 11.4-1',
  key: 'M15 7a4 4 0 1 1-3.8 5.2L4 19.4V21h3v-2h2v-2h2l1.2-1.2A4 4 0 0 1 15 7Zm0 1.5h.01',
  terminal: 'm4 6 5 5-5 5M12 17h8',
  settings: 'M4 7h10M18 7h2M4 17h2M10 17h10M8 5v4M16 15v4',
  search: 'M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14Zm5 12 5 5',
  bell: 'M18 9a6 6 0 0 0-12 0c0 7-3 7-3 7h18s-3 0-3-7ZM10 20h4',
  plus: 'M12 5v14M5 12h14',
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
  alert: 'M12 4 3 20h18L12 4Zm0 6v5m0 3h.01',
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

const systemNav: NavItem[] = [
  { id: 'access', label: '访问凭证', icon: 'key', action: '访问凭证模块将在后续接入' },
  { id: 'settings', label: '系统设置', icon: 'settings', action: '系统设置模块将在后续接入' },
]

const filters: ModelFilter[] = ['全部', '已存储', '上传中', '失败']

const models = ref<ModelRecord[]>([])
const health = ref<HealthResponse | null>(null)
const activeNav = ref('workbench')
const modelFilter = ref<ModelFilter>('全部')
const searchQuery = ref('')
const mobileMenuOpen = ref(false)
const loading = ref(true)
const loadError = ref('')
const copiedTarget = ref('')
const toastMessage = ref('')
const headerSearch = ref<HTMLInputElement | null>(null)
const folderInput = ref<HTMLInputElement | null>(null)

const uploadState = reactive<UploadState>({
  active: false,
  modelId: '',
  modelName: '',
  currentFile: '',
  currentIndex: 0,
  totalFiles: 0,
  completedBytes: 0,
  currentLoaded: 0,
  totalBytes: 0,
  error: '',
})

let toastTimer: ReturnType<typeof setTimeout> | undefined
let copyTimer: ReturnType<typeof setTimeout> | undefined

const readyCount = computed(() => models.value.filter((model) => model.status === 'ready').length)
const uploadingCount = computed(
  () => models.value.filter((model) => model.status === 'uploading').length,
)
const failedCount = computed(() => models.value.filter((model) => model.status === 'failed').length)
const totalBytes = computed(() =>
  models.value.reduce((sum, model) => sum + model.size_bytes, 0),
)
const totalFiles = computed(() =>
  models.value.reduce((sum, model) => sum + model.file_count, 0),
)
const bucketName = computed(() => health.value?.s3.bucket || models.value[0]?.bucket || 'yunzhai')
const s3Connected = computed(() => health.value?.s3.ok ?? false)
const mongoConnected = computed(() => health.value?.mongo.ok ?? false)

const mainNav = computed<NavItem[]>(() => [
  { id: 'workbench', label: '工作台', icon: 'dashboard', target: '#top' },
  {
    id: 'models',
    label: '模型仓库',
    icon: 'cube',
    target: '#artifacts',
    filter: '全部',
    count: models.value.length,
  },
  { id: 'storage', label: '存储管理', icon: 'database', target: '#storage' },
  {
    id: 'tasks',
    label: '上传任务',
    icon: 'upload',
    target: '#tasks',
    count: uploadingCount.value,
  },
])

const stats = computed(() => [
  {
    id: 'models',
    label: '模型仓库',
    value: String(models.value.length),
    unit: '件模型',
    detail: `${readyCount.value} 件已完整存储`,
    icon: 'cube',
    tone: 'bg-[#e7efe9] text-jade',
  },
  {
    id: 'files',
    label: '模型文件',
    value: String(totalFiles.value),
    unit: '个文件',
    detail: `RustFS 桶 ${bucketName.value}`,
    icon: 'folder',
    tone: 'bg-[#f2eddc] text-[#8a7029]',
  },
  {
    id: 'storage',
    label: '已存模型',
    value: formatBytes(totalBytes.value),
    unit: '',
    detail: `S3 路径 models/`,
    icon: 'database',
    tone: 'bg-[#e4eef1] text-[#3e7c8d]',
  },
  {
    id: 'tasks',
    label: '上传任务',
    value: String(uploadingCount.value),
    unit: '个进行中',
    detail: `${readyCount.value} 已完成 · ${failedCount.value} 失败`,
    icon: 'upload',
    tone: 'bg-[#f4e6dc] text-[#b35d3d]',
  },
])

const filteredModels = computed(() => {
  const query = searchQuery.value.trim().toLowerCase()
  const statusMap: Record<Exclude<ModelFilter, '全部'>, ModelStatus> = {
    已存储: 'ready',
    上传中: 'uploading',
    失败: 'failed',
  }

  return models.value.filter((model) => {
    const matchesFilter =
      modelFilter.value === '全部' || model.status === statusMap[modelFilter.value]
    const matchesQuery =
      !query ||
      [model.name, model.source_folder, model.prefix, model.status, model.id]
        .join(' ')
        .toLowerCase()
        .includes(query)
    return matchesFilter && matchesQuery
  })
})

const recentTasks = computed(() => models.value.slice(0, 3))

const uploadPercent = computed(() => {
  if (!uploadState.active) return 0
  if (uploadState.totalBytes > 0) {
    const uploaded = uploadState.completedBytes + uploadState.currentLoaded
    return Math.min(100, Math.round((uploaded / uploadState.totalBytes) * 100))
  }
  if (uploadState.totalFiles > 0) {
    return Math.round(((uploadState.currentIndex - 1) / uploadState.totalFiles) * 100)
  }
  return 0
})

function notify(message: string) {
  toastMessage.value = message
  if (toastTimer) clearTimeout(toastTimer)
  toastTimer = setTimeout(() => {
    toastMessage.value = ''
  }, 2800)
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
  if (item.filter) modelFilter.value = item.filter
  if (item.target) scrollTo(item.target)
}

function selectModelFilter(filter: ModelFilter) {
  modelFilter.value = filter
}

function submitSearch() {
  scrollTo('#artifacts')
}

function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB', 'TB']
  const exponent = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1)
  const value = bytes / 1024 ** exponent
  const digits = exponent === 0 || value >= 100 ? 0 : value >= 10 ? 1 : 2
  return `${value.toFixed(digits)} ${units[exponent]}`
}

function formatTime(value: string): string {
  const timestamp = new Date(value).getTime()
  if (!Number.isFinite(timestamp)) return '-'

  const elapsed = Math.max(0, Date.now() - timestamp)
  const minute = 60_000
  const hour = 60 * minute
  const day = 24 * hour

  if (elapsed < minute) return '刚刚'
  if (elapsed < hour) return `${Math.floor(elapsed / minute)} 分钟前`
  if (elapsed < day) return `${Math.floor(elapsed / hour)} 小时前`
  if (elapsed < 7 * day) return `${Math.floor(elapsed / day)} 天前`

  return new Intl.DateTimeFormat('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(timestamp))
}

function statusLabel(status: ModelStatus): string {
  if (status === 'ready') return '已存储'
  if (status === 'failed') return '上传失败'
  return '上传中'
}

function statusClass(status: ModelStatus): string {
  if (status === 'ready') return 'bg-jade-light text-jade'
  if (status === 'failed') return 'bg-[#f5e3df] text-[#a84e3a]'
  return 'bg-[#f2eddc] text-[#80652a]'
}

function statusDotClass(status: ModelStatus): string {
  if (status === 'ready') return 'bg-[#3c9a76]'
  if (status === 'failed') return 'bg-[#c8563e]'
  return 'bg-[#b89a3d]'
}

function monogram(name: string): string {
  return name.trim().charAt(0).toUpperCase() || 'M'
}

async function apiFetch<T>(input: RequestInfo | URL, init?: RequestInit): Promise<T> {
  const response = await fetch(input, init)
  let payload: unknown

  try {
    payload = await response.json()
  } catch {
    payload = null
  }

  if (!response.ok) {
    const detail =
      payload &&
      typeof payload === 'object' &&
      'detail' in payload &&
      typeof payload.detail === 'string'
        ? payload.detail
        : `请求失败（${response.status}）`
    throw new Error(detail)
  }

  return payload as T
}

async function refreshModels(showLoading = false) {
  if (showLoading) loading.value = true
  try {
    const response = await apiFetch<ModelsResponse>('/api/models')
    models.value = response.items
    loadError.value = ''
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '加载模型列表失败'
  } finally {
    if (showLoading) loading.value = false
  }
}

async function refreshHealth() {
  try {
    health.value = await apiFetch<HealthResponse>('/api/health')
  } catch {
    health.value = {
      status: 'degraded',
      mongo: { ok: false },
      s3: { ok: false, bucket: bucketName.value, endpoint: '' },
    }
  }
}

async function refreshAll(showToast = false) {
  await Promise.all([refreshModels(true), refreshHealth()])
  if (showToast) {
    notify(loadError.value ? '刷新失败，请检查后端服务' : '工作台数据已刷新')
  }
}

function replaceModel(record: ModelRecord) {
  const index = models.value.findIndex((model) => model.id === record.id)
  if (index === -1) {
    models.value = [record, ...models.value]
    return
  }
  models.value.splice(index, 1, record)
}

function folderNameOf(file: File): string {
  const path = (file.webkitRelativePath || file.name).replaceAll('\\', '/')
  const segments = path.split('/').filter(Boolean)
  return segments.length > 1 ? (segments[0] ?? '未命名模型') : '未命名模型'
}

function relativePathOf(file: File): string {
  const path = (file.webkitRelativePath || file.name).replaceAll('\\', '/')
  const segments = path.split('/').filter(Boolean)
  if (segments.length > 1) segments.shift()
  return segments.join('/') || file.name
}

function openFolderPicker() {
  if (uploadState.active) return
  folderInput.value?.click()
}

function uploadSingleFile(
  modelId: string,
  file: File,
  relativePath: string,
  onProgress: (loaded: number) => void,
): Promise<void> {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest()
    request.open('POST', `/api/models/${encodeURIComponent(modelId)}/files`)

    request.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(event.loaded)
    }

    request.onerror = () => {
      reject(new Error('网络连接中断，文件未上传完成'))
    }

    request.onload = () => {
      if (request.status >= 200 && request.status < 300) {
        resolve()
        return
      }

      let message = `上传失败（${request.status}）`
      try {
        const payload = JSON.parse(request.responseText) as { detail?: unknown }
        if (typeof payload.detail === 'string') message = payload.detail
      } catch {
        // 保留状态码提示。
      }
      reject(new Error(message))
    }

    const form = new FormData()
    form.append('relative_path', relativePath)
    form.append('file', file, file.name)
    request.send(form)
  })
}

async function handleFolderSelected(event: Event) {
  const input = event.target as HTMLInputElement
  const files = Array.from(input.files ?? [])
  input.value = ''

  if (!files.length || uploadState.active) return

  const firstFile = files[0]
  if (!firstFile) return

  const modelName = folderNameOf(firstFile)
  let modelId = ''

  Object.assign(uploadState, {
    active: true,
    modelId: '',
    modelName,
    currentFile: '',
    currentIndex: 0,
    totalFiles: files.length,
    completedBytes: 0,
    currentLoaded: 0,
    totalBytes: files.reduce((sum, file) => sum + file.size, 0),
    error: '',
  })

  try {
    const created = await apiFetch<ModelRecord>('/api/models', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name: modelName, source_folder: modelName }),
    })
    modelId = created.id
    uploadState.modelId = created.id
    replaceModel(created)

    let completedBytes = 0
    for (const [index, file] of files.entries()) {
      const relativePath = relativePathOf(file)
      uploadState.currentIndex = index + 1
      uploadState.currentFile = relativePath
      uploadState.currentLoaded = 0

      await uploadSingleFile(created.id, file, relativePath, (loaded) => {
        uploadState.currentLoaded = loaded
      })

      completedBytes += file.size
      uploadState.completedBytes = completedBytes
      uploadState.currentLoaded = 0

      const currentModel = models.value.find((model) => model.id === created.id)
      if (currentModel) {
        currentModel.file_count += 1
        currentModel.size_bytes += file.size
        currentModel.updated_at = new Date().toISOString()
      }
    }

    const completed = await apiFetch<ModelRecord>(
      `/api/models/${encodeURIComponent(created.id)}/complete`,
      { method: 'POST' },
    )
    replaceModel(completed)
    notify(`模型“${modelName}”已上传到 ${bucketName.value} 存储桶`)
  } catch (error) {
    const message = error instanceof Error ? error.message : '上传失败'
    uploadState.error = message

    if (modelId) {
      try {
        const failed = await apiFetch<ModelRecord>(
          `/api/models/${encodeURIComponent(modelId)}/fail?reason=${encodeURIComponent(message)}`,
          { method: 'POST' },
        )
        replaceModel(failed)
      } catch {
        // 后端故障时保留原始错误。
      }
    }
    notify(`上传失败：${message}`)
  } finally {
    uploadState.active = false
    uploadState.currentFile = ''
    uploadState.currentIndex = 0
    uploadState.currentLoaded = 0
    if (modelId) await refreshModels()
  }
}

async function copyText(text: string, target: string, message: string) {
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text)
    } else {
      const textarea = document.createElement('textarea')
      textarea.value = text
      textarea.style.position = 'fixed'
      textarea.style.opacity = '0'
      document.body.appendChild(textarea)
      textarea.select()
      document.execCommand('copy')
      textarea.remove()
    }
  } catch {
    // 剪贴板不可用时仍给出界面反馈。
  }

  copiedTarget.value = target
  notify(message)
  if (copyTimer) clearTimeout(copyTimer)
  copyTimer = setTimeout(() => {
    copiedTarget.value = ''
  }, 1800)
}

function copyBucketEndpoint() {
  void copyText(`s3://${bucketName.value}`, 'endpoint', 'S3 桶地址已复制')
}

function copyModelPrefix(model: ModelRecord) {
  void copyText(
    `s3://${model.bucket}/${model.prefix}/`,
    `model-${model.id}`,
    '模型 S3 路径已复制',
  )
}

function copyRootPrefix() {
  void copyText(`s3://${bucketName.value}/models/`, 'root-prefix', '模型存储根路径已复制')
}

function taskProgress(model: ModelRecord): number {
  if (model.status === 'ready' || model.status === 'failed') return 100
  if (model.id === uploadState.modelId && uploadState.active) return uploadPercent.value
  return 0
}

function taskDetail(model: ModelRecord): string {
  if (model.status === 'failed') return model.error || '文件上传未完成'
  if (model.status === 'uploading' && model.id === uploadState.modelId && uploadState.active) {
    return `${uploadState.currentIndex}/${uploadState.totalFiles} 个文件 · ${formatBytes(uploadState.completedBytes + uploadState.currentLoaded)}`
  }
  return `${model.file_count} 个文件 · ${formatBytes(model.size_bytes)}`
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

onMounted(() => {
  void refreshAll()
  window.addEventListener('keydown', handleKeyboard)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleKeyboard)
  if (toastTimer) clearTimeout(toastTimer)
  if (copyTimer) clearTimeout(copyTimer)
})
</script>

<template>
  <div id="top" class="min-h-screen bg-[#f4f4ee] text-ink">
    <input
      ref="folderInput"
      type="file"
      webkitdirectory
      multiple
      class="hidden"
      aria-hidden="true"
      @change="handleFolderSelected"
    />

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
        <div class="flex w-full items-center gap-3 rounded-2xl border border-ink/10 bg-white px-3 py-3 shadow-[0_8px_24px_-20px_rgba(23,35,29,0.4)]">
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
            :title="s3Connected ? 'S3 已连接' : 'S3 未连接'"
          />
        </div>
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
              v-if="item.count !== undefined"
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
            <span class="text-[11px] font-semibold text-ink">模型占用空间</span>
            <span class="font-mono text-[10px] font-semibold text-jade">{{ formatBytes(totalBytes) }}</span>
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
          <span class="grid h-9 w-9 place-items-center rounded-full bg-ink font-display text-sm font-bold text-white">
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

    <div class="lg:pl-[248px]">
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
              <span class="sr-only">搜索模型</span>
              <AppIcon
                name="search"
                class="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-soft"
              />
              <input
                ref="headerSearch"
                v-model="searchQuery"
                type="search"
                placeholder="搜索已上传的模型..."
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
              <span
                class="h-1.5 w-1.5 rounded-full"
                :class="s3Connected ? 'animate-pulse-soft bg-[#3c9a76]' : 'bg-seal'"
              />
              {{ s3Connected ? 'S3 已连接' : 'S3 未连接' }}
            </span>
            <button
              type="button"
              class="grid h-10 w-10 place-items-center rounded-xl text-ink-soft transition hover:bg-white hover:text-ink"
              aria-label="健康状态"
              @click="
                notify(
                  mongoConnected && s3Connected
                    ? 'MongoDB 与 RustFS 均运行正常'
                    : '服务连接异常，请检查后端配置',
                )
              "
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
        <section class="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <div class="flex items-center gap-2 text-[11px] font-medium text-ink-soft">
              <span
                class="h-1.5 w-1.5 rounded-full"
                :class="s3Connected && mongoConnected ? 'bg-[#3c9a76]' : 'bg-seal'"
              />
              {{ s3Connected && mongoConnected ? '私有模型仓运行正常' : '部分服务连接异常' }}
            </div>
            <h1 class="mt-2 font-display text-3xl font-bold tracking-[-0.03em] text-ink sm:text-[34px]">
              工作台
            </h1>
            <p class="mt-2 text-sm text-ink-soft">选择本地模型文件夹，直接存入你的 S3 私有仓。</p>
          </div>

          <div class="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              class="inline-flex items-center gap-2 rounded-xl border border-ink/10 bg-white px-4 py-2.5 text-xs font-semibold text-ink transition hover:border-ink/20 hover:bg-[#fbfbf8]"
              :disabled="loading"
              @click="refreshAll(true)"
            >
              <AppIcon name="refresh" class="h-4 w-4 text-ink-soft" />
              刷新数据
            </button>
            <button
              type="button"
              class="inline-flex items-center gap-2 rounded-xl bg-ink px-4 py-2.5 text-xs font-semibold text-white shadow-soft transition hover:-translate-y-0.5 hover:bg-jade-dark disabled:cursor-not-allowed disabled:opacity-60 disabled:hover:translate-y-0"
              :disabled="uploadState.active"
              @click="openFolderPicker"
            >
              <AppIcon name="upload" class="h-4 w-4" />
              {{ uploadState.active ? '正在上传' : '上传模型' }}
            </button>
          </div>
        </section>

        <Transition
          enter-active-class="transition duration-200"
          enter-from-class="translate-y-2 opacity-0"
          enter-to-class="translate-y-0 opacity-100"
          leave-active-class="transition duration-150"
          leave-from-class="translate-y-0 opacity-100"
          leave-to-class="translate-y-2 opacity-0"
        >
          <section
            v-if="uploadState.active || uploadState.error"
            class="mt-5 rounded-[20px] border p-4 shadow-[0_12px_35px_-30px_rgba(23,35,29,0.35)] sm:p-5"
            :class="
              uploadState.error
                ? 'border-[#d9aaa0] bg-[#fff8f6]'
                : 'border-jade/20 bg-white'
            "
            aria-live="polite"
          >
            <div class="flex items-start gap-3">
              <span
                class="grid h-10 w-10 shrink-0 place-items-center rounded-xl"
                :class="uploadState.error ? 'bg-[#f5e3df] text-[#a84e3a]' : 'bg-jade-light text-jade'"
              >
                <AppIcon :name="uploadState.error ? 'alert' : 'upload'" class="h-5 w-5" />
              </span>
              <div class="min-w-0 flex-1">
                <div class="flex flex-wrap items-center justify-between gap-2">
                  <div class="min-w-0">
                    <p class="truncate text-sm font-semibold text-ink">
                      {{
                        uploadState.error
                          ? `“${uploadState.modelName}”上传失败`
                          : `正在上传“${uploadState.modelName}”`
                      }}
                    </p>
                    <p class="mt-1 truncate text-[11px] text-ink-soft">
                      {{
                        uploadState.error
                          ? uploadState.error
                          : `${uploadState.currentIndex}/${uploadState.totalFiles} · ${uploadState.currentFile || '准备文件'}`
                      }}
                    </p>
                  </div>
                  <span
                    v-if="!uploadState.error"
                    class="font-mono text-xs font-bold text-jade"
                  >
                    {{ uploadPercent }}%
                  </span>
                  <button
                    v-else
                    type="button"
                    class="rounded-lg border border-ink/10 bg-white px-3 py-1.5 text-[10px] font-semibold text-ink"
                    @click="uploadState.error = ''"
                  >
                    关闭提示
                  </button>
                </div>
                <div v-if="!uploadState.error" class="mt-3 h-2 overflow-hidden rounded-full bg-ink/5">
                  <div
                    class="h-full rounded-full bg-jade transition-all duration-200"
                    :style="{ width: `${uploadPercent}%` }"
                  />
                </div>
              </div>
            </div>
          </section>
        </Transition>

        <div
          v-if="loadError"
          class="mt-5 flex flex-col gap-3 rounded-2xl border border-[#d9aaa0] bg-[#fff8f6] px-4 py-3.5 text-xs text-[#8f3d2e] sm:flex-row sm:items-center sm:justify-between"
        >
          <span class="flex items-center gap-2">
            <AppIcon name="alert" class="h-4 w-4 shrink-0" />
            {{ loadError }}
          </span>
          <button
            type="button"
            class="self-start rounded-lg border border-[#d9aaa0] bg-white px-3 py-1.5 font-semibold sm:self-auto"
            @click="refreshAll()"
          >
            重新连接
          </button>
        </div>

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
              <span v-if="stat.unit" class="text-[11px] font-medium text-ink-soft">{{ stat.unit }}</span>
            </div>
            <p class="mt-4 border-t border-ink/8 pt-3 text-[11px] text-ink-soft">
              {{ stat.detail }}
            </p>
          </article>
        </section>

        <div class="mt-5 grid gap-5 xl:grid-cols-[minmax(0,1.65fr)_minmax(330px,0.78fr)]">
          <section
            id="artifacts"
            class="scroll-mt-24 overflow-hidden rounded-[22px] border border-ink/10 bg-white shadow-[0_16px_45px_-34px_rgba(23,35,29,0.35)]"
          >
            <div class="border-b border-ink/10 p-5 sm:p-6">
              <div class="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
                <div>
                  <h2 class="font-display text-xl font-bold tracking-[-0.02em] text-ink">模型仓库</h2>
                  <p class="mt-1 text-xs text-ink-soft">本地上传并存储到 S3 的模型</p>
                </div>
                <button
                  type="button"
                  class="inline-flex items-center gap-1.5 self-start text-xs font-semibold text-jade transition hover:text-jade-dark disabled:opacity-50"
                  :disabled="uploadState.active"
                  @click="openFolderPicker"
                >
                  上传新模型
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
                      modelFilter === filter
                        ? 'bg-ink text-white shadow-sm'
                        : 'bg-paper text-ink-soft hover:bg-paper-deep hover:text-ink'
                    "
                    @click="selectModelFilter(filter)"
                  >
                    {{ filter }}
                  </button>
                  <span class="ml-1.5 text-[11px] text-ink-soft/65">
                    {{ filteredModels.length }} 件
                  </span>
                </div>

                <label class="relative block sm:hidden">
                  <span class="sr-only">搜索模型</span>
                  <AppIcon
                    name="search"
                    class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-soft"
                  />
                  <input
                    v-model="searchQuery"
                    type="search"
                    placeholder="搜索模型..."
                    class="h-10 w-full rounded-xl border border-ink/10 bg-paper pl-9 pr-3 text-xs outline-none focus:border-jade/40"
                  />
                </label>
              </div>
            </div>

            <div v-if="loading" class="flex items-center justify-center gap-2 px-6 py-16 text-xs text-ink-soft">
              <span class="h-2 w-2 animate-pulse-soft rounded-full bg-jade" />
              正在读取模型仓库...
            </div>

            <div v-else-if="filteredModels.length">
              <div
                class="hidden grid-cols-[minmax(0,2fr)_74px_94px_94px_78px] gap-3 border-b border-ink/8 bg-[#fbfbf8] px-6 py-2.5 text-[10px] font-semibold uppercase tracking-[0.1em] text-ink-soft/70 sm:grid"
              >
                <span>模型</span>
                <span>文件</span>
                <span>大小</span>
                <span>状态</span>
                <span class="text-right">操作</span>
              </div>

              <div class="divide-y divide-ink/8">
                <article
                  v-for="model in filteredModels"
                  :key="model.id"
                  class="group grid grid-cols-[minmax(0,1fr)_auto] items-center gap-4 px-5 py-4 transition hover:bg-[#fbfbf8] sm:grid-cols-[minmax(0,2fr)_74px_94px_94px_78px] sm:px-6"
                >
                  <div class="flex min-w-0 items-center gap-3.5">
                    <span
                      class="grid h-11 w-11 shrink-0 place-items-center rounded-[14px] border border-[#d7e4db] bg-[#e8f0eb] font-display text-base font-bold text-[#1f6f5c]"
                    >
                      {{ monogram(model.name) }}
                    </span>
                    <div class="min-w-0">
                      <h3 class="truncate text-[13px] font-semibold text-ink">{{ model.name }}</h3>
                      <p class="mt-1 truncate text-[10px] text-ink-soft">
                        {{ formatTime(model.updated_at) }}
                        <span class="sm:hidden">
                          · {{ model.file_count }} 个文件 · {{ formatBytes(model.size_bytes) }}
                        </span>
                      </p>
                    </div>
                  </div>

                  <span class="hidden text-[11px] font-semibold text-ink sm:block">
                    {{ model.file_count }}
                  </span>

                  <span class="hidden text-[11px] font-semibold text-ink sm:block">
                    {{ formatBytes(model.size_bytes) }}
                  </span>

                  <span class="hidden sm:block">
                    <span
                      class="inline-flex items-center gap-1.5 rounded-full px-2 py-1 text-[10px] font-semibold"
                      :class="statusClass(model.status)"
                    >
                      <span
                        class="h-1.5 w-1.5 rounded-full"
                        :class="statusDotClass(model.status)"
                      />
                      {{ statusLabel(model.status) }}
                    </span>
                  </span>

                  <button
                    type="button"
                    class="inline-flex items-center justify-center gap-1.5 justify-self-end rounded-lg border border-ink/12 bg-white px-2.5 py-2 text-[10px] font-bold text-ink transition hover:border-ink/25 hover:bg-paper"
                    :title="`s3://${model.bucket}/${model.prefix}/`"
                    @click="copyModelPrefix(model)"
                  >
                    <AppIcon
                      :name="copiedTarget === `model-${model.id}` ? 'check' : 'copy'"
                      class="h-3.5 w-3.5"
                    />
                    路径
                  </button>
                </article>
              </div>
            </div>

            <div v-else class="flex flex-col items-center px-6 py-14 text-center">
              <span class="grid h-12 w-12 place-items-center rounded-2xl bg-paper text-ink-soft">
                <AppIcon :name="models.length ? 'search' : 'upload'" class="h-5 w-5" />
              </span>
              <template v-if="models.length">
                <h3 class="mt-4 font-display text-lg font-bold">没有找到匹配的模型</h3>
                <p class="mt-1.5 text-xs text-ink-soft">换一个关键词，或者回到全部状态。</p>
                <button
                  type="button"
                  class="mt-4 rounded-lg bg-ink px-4 py-2 text-[11px] font-semibold text-white"
                  @click="
                    searchQuery = '';
                    modelFilter = '全部'
                  "
                >
                  查看全部
                </button>
              </template>
              <template v-else>
                <h3 class="mt-4 font-display text-lg font-bold">还没有上传模型</h3>
                <p class="mt-1.5 text-xs text-ink-soft">点击下方按钮，选择包含模型文件的本地文件夹。</p>
                <button
                  type="button"
                  class="mt-4 inline-flex items-center gap-2 rounded-lg bg-ink px-4 py-2 text-[11px] font-semibold text-white"
                  :disabled="uploadState.active"
                  @click="openFolderPicker"
                >
                  <AppIcon name="upload" class="h-3.5 w-3.5" />
                  选择模型文件夹
                </button>
              </template>
            </div>
          </section>

          <aside class="flex flex-col gap-5">
            <section
              id="storage"
              class="scroll-mt-24 rounded-[22px] border border-ink/10 bg-white p-5 shadow-[0_16px_45px_-34px_rgba(23,35,29,0.35)] sm:p-6"
            >
              <div class="flex items-start justify-between gap-3">
                <div>
                  <h2 class="font-display text-xl font-bold tracking-[-0.02em]">存储仓</h2>
                  <p class="mt-1 text-xs text-ink-soft">RustFS · S3 兼容对象存储</p>
                </div>
                <span
                  class="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1.5 text-[10px] font-bold"
                  :class="
                    s3Connected
                      ? 'bg-jade-light text-jade'
                      : 'bg-[#f5e3df] text-[#a84e3a]'
                  "
                >
                  <span
                    class="h-1.5 w-1.5 rounded-full"
                    :class="s3Connected ? 'bg-jade' : 'bg-seal'"
                  />
                  {{ s3Connected ? '已连接' : '未连接' }}
                </span>
              </div>

              <div class="mt-6 flex items-center gap-5">
                <div
                  class="grid h-[112px] w-[112px] shrink-0 place-items-center rounded-full border-[10px] border-jade-light bg-white text-center"
                >
                  <div>
                    <p class="font-display text-2xl font-bold leading-none text-ink">S3</p>
                    <p class="mt-1 text-[9px] font-medium text-ink-soft">私有模型仓</p>
                  </div>
                </div>

                <div class="min-w-0 flex-1 space-y-3">
                  <div class="flex items-center justify-between gap-2">
                    <span class="flex items-center gap-2 text-[11px] text-ink-soft">
                      <span class="h-2 w-2 rounded-full bg-jade" />
                      已存储模型
                    </span>
                    <span class="text-[11px] font-semibold text-ink">{{ readyCount }} 个</span>
                  </div>
                  <div class="flex items-center justify-between gap-2">
                    <span class="flex items-center gap-2 text-[11px] text-ink-soft">
                      <span class="h-2 w-2 rounded-full bg-[#bea248]" />
                      模型文件
                    </span>
                    <span class="text-[11px] font-semibold text-ink">{{ totalFiles }} 个</span>
                  </div>
                  <div class="flex items-center justify-between gap-2">
                    <span class="flex items-center gap-2 text-[11px] text-ink-soft">
                      <span class="h-2 w-2 rounded-full bg-[#4c8198]" />
                      占用空间
                    </span>
                    <span class="text-[11px] font-semibold text-ink">{{ formatBytes(totalBytes) }}</span>
                  </div>
                </div>
              </div>

              <div class="mt-6 rounded-xl border border-ink/10 bg-[#fbfbf8] p-3.5">
                <div class="flex items-center justify-between gap-3">
                  <div class="min-w-0">
                    <p class="text-[9px] font-bold uppercase tracking-[0.14em] text-ink-soft/65">
                      S3 Bucket
                    </p>
                    <p class="mt-1 truncate font-mono text-[11px] text-ink">s3://{{ bucketName }}</p>
                  </div>
                  <button
                    type="button"
                    class="grid h-8 w-8 shrink-0 place-items-center rounded-lg border border-ink/10 bg-white text-ink-soft transition hover:text-ink"
                    aria-label="复制 S3 桶地址"
                    @click="copyBucketEndpoint"
                  >
                    <AppIcon
                      :name="copiedTarget === 'endpoint' ? 'check' : 'copy'"
                      class="h-3.5 w-3.5"
                    />
                  </button>
                </div>
              </div>

              <div class="mt-4 flex items-center justify-between border-t border-ink/8 pt-4 text-[10px] text-ink-soft">
                <span>
                  MongoDB
                  <span :class="mongoConnected ? 'text-jade' : 'text-seal'">
                    {{ mongoConnected ? '已连接' : '未连接' }}
                  </span>
                </span>
                <span class="font-semibold" :class="s3Connected ? 'text-jade' : 'text-seal'">
                  {{ s3Connected ? '运行正常' : '连接异常' }}
                </span>
              </div>
            </section>

            <section class="overflow-hidden rounded-[22px] bg-[#15251f] p-5 text-white shadow-card sm:p-6">
              <div class="flex items-start justify-between gap-3">
                <div>
                  <div class="flex items-center gap-2 text-[10px] font-bold uppercase tracking-[0.16em] text-[#90c7b3]">
                    <AppIcon name="folder" class="h-3.5 w-3.5" />
                    S3 Layout
                  </div>
                  <h2 class="mt-2 font-display text-lg font-bold">对象存储结构</h2>
                </div>
                <button
                  type="button"
                  class="rounded-lg border border-white/10 px-2.5 py-1.5 text-[10px] font-medium text-white/55 transition hover:bg-white/5 hover:text-white"
                  @click="copyRootPrefix"
                >
                  复制根路径
                </button>
              </div>

              <div class="mt-4 rounded-xl border border-white/10 bg-[#0c1813] p-3.5 font-mono text-[11px] leading-6">
                <p class="text-[#90c7b3]">s3://{{ bucketName }}/</p>
                <p class="pl-3 text-white/90">└── models/</p>
                <p class="pl-6 text-white/55">├── &lt;model-id&gt;/</p>
                <p class="pl-9 text-white/40">├── config.json</p>
                <p class="pl-9 text-white/40">└── weights.safetensors</p>
              </div>

              <div class="mt-4 flex items-center justify-between gap-3">
                <p class="text-[10px] text-white/40">保留模型文件夹内的相对目录结构</p>
                <span class="rounded-full bg-white/10 px-2 py-1 font-mono text-[9px] text-white/70">
                  v1
                </span>
              </div>
            </section>
          </aside>
        </div>

        <section
          id="tasks"
          class="mt-5 scroll-mt-24 rounded-[22px] border border-ink/10 bg-white p-5 shadow-[0_16px_45px_-34px_rgba(23,35,29,0.35)] sm:p-6"
        >
          <div class="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
            <div>
              <h2 class="font-display text-xl font-bold tracking-[-0.02em]">上传任务</h2>
              <p class="mt-1 text-xs text-ink-soft">最近的上传结果与写入进度</p>
            </div>
            <button
              type="button"
              class="inline-flex items-center gap-1.5 self-start rounded-lg border border-ink/10 bg-white px-3 py-2 text-[11px] font-semibold text-ink transition hover:border-ink/20 hover:bg-paper disabled:opacity-50"
              :disabled="uploadState.active"
              @click="openFolderPicker"
            >
              <AppIcon name="upload" class="h-3.5 w-3.5" />
              新建上传
            </button>
          </div>

          <div v-if="recentTasks.length" class="mt-5 grid gap-3 lg:grid-cols-3">
            <article
              v-for="model in recentTasks"
              :key="`task-${model.id}`"
              class="rounded-2xl border border-ink/10 bg-[#fbfbf8] p-4"
            >
              <div class="flex items-start justify-between gap-3">
                <div class="flex min-w-0 items-center gap-3">
                  <span
                    class="grid h-9 w-9 shrink-0 place-items-center rounded-xl"
                    :class="statusClass(model.status)"
                  >
                    <AppIcon :name="model.status === 'failed' ? 'alert' : 'upload'" class="h-4 w-4" />
                  </span>
                  <div class="min-w-0">
                    <p class="truncate text-xs font-semibold text-ink">{{ model.name }}</p>
                    <p class="mt-1 text-[10px] text-ink-soft">
                      本地文件夹 · {{ formatTime(model.created_at) }}
                    </p>
                  </div>
                </div>
                <span
                  class="shrink-0 rounded-full px-2 py-1 text-[9px] font-bold"
                  :class="statusClass(model.status)"
                >
                  {{ statusLabel(model.status) }}
                </span>
              </div>

              <div class="mt-4 h-1.5 overflow-hidden rounded-full bg-ink/5">
                <div
                  class="h-full rounded-full transition-all duration-300"
                  :class="
                    model.status === 'failed'
                      ? 'bg-seal'
                      : model.status === 'ready'
                        ? 'bg-jade'
                        : 'bg-[#b89a3d]'
                  "
                  :style="{ width: `${taskProgress(model)}%` }"
                />
              </div>
              <div class="mt-2.5 flex items-center justify-between gap-3 text-[10px] text-ink-soft">
                <span class="truncate">{{ taskDetail(model) }}</span>
                <span class="shrink-0 font-mono font-semibold text-ink">
                  {{ taskProgress(model) }}%
                </span>
              </div>
            </article>
          </div>

          <div
            v-else
            class="mt-5 rounded-2xl border border-dashed border-ink/15 bg-[#fbfbf8] px-5 py-8 text-center text-xs text-ink-soft"
          >
            上传模型后，这里会显示最近的写入结果。
          </div>
        </section>

        <footer
          class="mt-7 flex flex-col gap-2 border-t border-ink/10 py-5 text-[10px] text-ink-soft/65 sm:flex-row sm:items-center sm:justify-between"
        >
          <p>© 2026 YunZhai · 一方云斋，尽藏万象模型</p>
          <p>RustFS 私有存储 · 本地模型上传 · MongoDB 元数据</p>
        </footer>
      </main>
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
