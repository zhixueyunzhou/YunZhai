<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { ApiError, errorMessage } from '@/api/client'
import { databaseFileUrl } from '@/api/databases'
import { modelFileUrl } from '@/api/models'
import { fetchStorageObjects } from '@/api/storage'
import AppIcon from '@/components/AppIcon.vue'
import { useClipboard } from '@/composables/useClipboard'
import { useToast } from '@/composables/useToast'
import { useYunzhai } from '@/composables/useYunzhai'
import type {
  StorageBrowseResponse,
  StorageFolder,
  StorageObject,
} from '@/types/yunzhai'
import { formatBytes, formatDateTime } from '@/utils/format'

interface PathSegment {
  label: string
  prefix: string
}

const INITIAL_PREFIX = ''
const ROOT_FOLDER_LABELS: Record<string, string> = {
  'models/': '模型仓库',
  'databases/': '数据仓库',
}
const PAGE_SIZE_OPTIONS = [15, 30, 50, 100]

const WEIGHT_EXTENSIONS = new Set([
  'bin',
  'ckpt',
  'gguf',
  'h5',
  'mlmodel',
  'onnx',
  'pt',
  'pth',
  'safetensors',
  'tflite',
])
const IMAGE_EXTENSIONS = new Set([
  'avif',
  'bmp',
  'gif',
  'jpeg',
  'jpg',
  'png',
  'svg',
  'webp',
])
const DOCUMENT_EXTENSIONS = new Set(['md', 'markdown', 'rst', 'txt'])
const VIDEO_EXTENSIONS = new Set(['avi', 'm4v', 'mkv', 'mov', 'mp4', 'webm'])
const AUDIO_EXTENSIONS = new Set(['aac', 'flac', 'm4a', 'mp3', 'ogg', 'wav'])
const ARCHIVE_EXTENSIONS = new Set([
  '7z',
  'bz2',
  'gz',
  'rar',
  'tar',
  'tgz',
  'xz',
  'zip',
])
const CODE_EXTENSIONS = new Set([
  'cfg',
  'conf',
  'css',
  'csv',
  'html',
  'ini',
  'js',
  'json',
  'py',
  'sh',
  'sql',
  'toml',
  'ts',
  'xml',
  'yaml',
  'yml',
])
const EXTENSION_LABELS: Record<string, string> = {
  bin: '二进制文件',
  ckpt: 'Checkpoint',
  gguf: 'GGUF 文件',
  json: 'JSON 文件',
  md: 'Markdown',
  onnx: 'ONNX 模型',
  safetensors: 'Safetensors 文件',
  yaml: 'YAML 文件',
  yml: 'YAML 文件',
}
const STORAGE_CLASS_LABELS: Record<string, string> = {
  ARCHIVE: '归档存储',
  COLD_ARCHIVE: '冷归档存储',
  DEEP_ARCHIVE: '深度冷归档',
  DEEP_COLD_ARCHIVE: '深度冷归档',
  GLACIER: '归档存储',
  GLACIER_IR: '归档直读',
  INTELLIGENT_TIERING: '智能分层',
  ONEZONE_IA: '单可用区低频',
  REDUCED_REDUNDANCY: '降低冗余',
  STANDARD: '标准存储',
  STANDARD_IA: '低频访问',
}

const {
  health,
  loading,
  loadError,
  bucketName,
  s3Connected,
  refreshAll,
} = useYunzhai()
const { copiedTarget, copy } = useClipboard()
const { notify } = useToast()

const currentPrefix = ref(INITIAL_PREFIX)
const listing = ref<StorageBrowseResponse | null>(null)
const browseLoading = ref(true)
const browseError = ref('')
const searchQuery = ref('')
const prefixLabels = ref<Record<string, string>>({})
const selectedObject = ref<StorageObject | null>(null)
const pageSize = ref(15)
const currentPage = ref(1)
const previousPageTokens = ref<Array<string | undefined>>([])
const continuationToken = ref<string | undefined>()

let browseController: AbortController | null = null
let browseRequestVersion = 0
let drawerLocked = false
let bodyOverflowBeforeDrawer = ''

const activeBucket = computed(
  () => listing.value?.bucket || bucketName.value,
)

const pathSegments = computed<PathSegment[]>(() => {
  const items: PathSegment[] = []
  let accumulated = ''

  for (const segment of currentPrefix.value.split('/').filter(Boolean)) {
    accumulated += `${segment}/`
    items.push({
      label: prefixLabels.value[accumulated] || segment,
      prefix: accumulated,
    })
  }

  return items
})

const filteredFolders = computed(() => {
  const folders = listing.value?.folders ?? []
  const query = searchQuery.value.trim().toLowerCase()
  if (!query) return folders

  return folders.filter((folder) =>
    [
      folder.name,
      folderDisplayName(folder),
      folder.model_name,
      folder.database_name,
      folder.prefix,
    ]
      .filter(Boolean)
      .join(' ')
      .toLowerCase()
      .includes(query),
  )
})

const filteredFiles = computed(() => {
  const files = listing.value?.files ?? []
  const query = searchQuery.value.trim().toLowerCase()
  if (!query) return files

  return files.filter((file) =>
    [
      file.name,
      file.key,
      file.content_type,
      file.model_name,
      file.database_name,
      file.relative_path,
    ]
      .filter(Boolean)
      .join(' ')
      .toLowerCase()
      .includes(query),
  )
})

const visibleCount = computed(
  () => filteredFolders.value.length + filteredFiles.value.length,
)

const pageEntryCount = computed(
  () =>
    (listing.value?.folders.length ?? 0) +
    (listing.value?.files.length ?? 0),
)

const hasNextPage = computed(
  () => Boolean(listing.value?.next_continuation_token),
)

const currentS3Path = computed(
  () => `s3://${activeBucket.value}/${currentPrefix.value}`,
)

const selectedObjectS3Uri = computed(() =>
  selectedObject.value
    ? `s3://${activeBucket.value}/${selectedObject.value.key}`
    : '',
)

const selectedObjectDownloadUrl = computed(() =>
  selectedObject.value ? objectDownloadUrl(selectedObject.value) : '',
)

type FileCategory =
  | 'model'
  | 'image'
  | 'video'
  | 'audio'
  | 'pdf'
  | 'archive'
  | 'code'
  | 'document'
  | 'file'

function extensionForPath(path: string): string {
  const filename = path.replaceAll('\\', '/').split('/').pop() ?? ''
  const dotIndex = filename.lastIndexOf('.')
  if (dotIndex <= 0 || dotIndex === filename.length - 1) return ''
  return filename.slice(dotIndex + 1).toLowerCase()
}

function fileCategory(file: StorageObject): FileCategory {
  const extension = extensionForPath(file.name)
  const contentType = (file.content_type ?? '').toLowerCase()

  if (WEIGHT_EXTENSIONS.has(extension)) return 'model'
  if (
    IMAGE_EXTENSIONS.has(extension) ||
    contentType.startsWith('image/')
  ) {
    return 'image'
  }
  if (
    VIDEO_EXTENSIONS.has(extension) ||
    contentType.startsWith('video/')
  ) {
    return 'video'
  }
  if (
    AUDIO_EXTENSIONS.has(extension) ||
    contentType.startsWith('audio/')
  ) {
    return 'audio'
  }
  if (extension === 'pdf' || contentType === 'application/pdf') return 'pdf'
  if (ARCHIVE_EXTENSIONS.has(extension)) return 'archive'
  if (
    CODE_EXTENSIONS.has(extension) ||
    contentType === 'application/json' ||
    contentType.endsWith('+json') ||
    contentType.includes('yaml') ||
    contentType.includes('xml')
  ) {
    return 'code'
  }
  if (
    DOCUMENT_EXTENSIONS.has(extension) ||
    contentType.startsWith('text/')
  ) {
    return 'document'
  }
  return 'file'
}

function objectIconName(file: StorageObject): string {
  switch (fileCategory(file)) {
    case 'model':
      return 'cube'
    case 'image':
      return 'image'
    case 'video':
      return 'video'
    case 'audio':
      return 'audio'
    case 'pdf':
      return 'fileText'
    case 'archive':
      return 'archive'
    case 'code':
      return 'code'
    case 'document':
      return 'fileText'
    default:
      return 'file'
  }
}

function objectIconTone(file: StorageObject): string {
  switch (fileCategory(file)) {
    case 'model':
      return 'bg-jade-light text-jade'
    case 'image':
    case 'archive':
      return 'bg-gold/15 text-ochre'
    case 'video':
    case 'audio':
    case 'pdf':
      return 'bg-seal/10 text-seal'
    case 'code':
      return 'bg-jade/10 text-jade-dark'
    case 'document':
      return 'bg-paper-deep text-ink-soft'
    default:
      return 'bg-black/[0.05] text-ink-soft'
  }
}

function fileTypeLabel(file: StorageObject): string {
  const extension = extensionForPath(file.name)
  const contentType = (file.content_type ?? '').toLowerCase()

  if (extension && EXTENSION_LABELS[extension]) {
    return EXTENSION_LABELS[extension]
  }
  if (contentType === 'application/json' || contentType.endsWith('+json')) {
    return 'JSON 文件'
  }
  if (contentType.startsWith('image/')) return '图片'
  if (contentType === 'application/pdf') return 'PDF 文件'
  if (extension) return `${extension.toUpperCase()} 文件`
  if (contentType) return contentType
  return '未知类型'
}

function storageClassLabel(value: string | null): string {
  const normalized = (value || 'STANDARD').toUpperCase()
  return STORAGE_CLASS_LABELS[normalized] || normalized
}

function folderTitle(folder: StorageFolder): string {
  const details = [folderDisplayName(folder), folder.prefix]
  if (folder.file_count != null) details.push(`${folder.file_count} 个文件`)
  if (folder.size_bytes != null) details.push(formatBytes(folder.size_bytes))
  return details.join(' · ')
}

function objectDownloadUrl(file: StorageObject): string {
  if (!file.relative_path) return ''
  if (file.model_id) {
    return `${modelFileUrl(file.model_id, file.relative_path)}?download=true`
  }
  if (file.database_id) {
    return `${databaseFileUrl(file.database_id, file.relative_path)}?download=true`
  }
  return ''
}

function storageErrorMessage(error: unknown): string {
  if (error instanceof ApiError && error.status === 404) {
    return '对象列表接口不存在，请重启后端服务以加载 /api/storage/objects。'
  }
  return errorMessage(error, '读取存储桶目录失败')
}

function rememberFolderLabels(folders: StorageFolder[]) {
  if (!folders.length) return
  const next = { ...prefixLabels.value }
  for (const folder of folders) {
    if (folder.name) {
      next[folder.prefix] =
        ROOT_FOLDER_LABELS[folder.prefix] ?? folder.name
    }
  }
  prefixLabels.value = next
}

function folderDisplayName(folder: StorageFolder): string {
  return (
    prefixLabels.value[folder.prefix] ??
    ROOT_FOLDER_LABELS[folder.prefix] ??
    folder.name
  )
}

function normalizePrefix(prefix: string): string {
  const trimmed = prefix.replace(/^\/+|\/+$/g, '')
  return trimmed ? `${trimmed}/` : ''
}

function navigateTo(prefix: string) {
  const normalized = normalizePrefix(prefix)
  if (normalized === currentPrefix.value && listing.value) return
  currentPrefix.value = normalized
  resetPagination()
  searchQuery.value = ''
  selectedObject.value = null
}

function openFolder(folder: StorageFolder) {
  prefixLabels.value = {
    ...prefixLabels.value,
    [folder.prefix]: folderDisplayName(folder),
  }
  navigateTo(folder.prefix)
}

function openObjectDetails(file: StorageObject) {
  selectedObject.value = file
}

function closeObjectDetails() {
  selectedObject.value = null
}

function resetPagination() {
  currentPage.value = 1
  previousPageTokens.value = []
  continuationToken.value = undefined
}

interface LoadDirectoryOptions {
  token?: string
  preserveEntries?: boolean
  onSuccess?: () => void
}

async function loadDirectory(
  prefix: string,
  options: LoadDirectoryOptions = {},
) {
  browseController?.abort()
  const controller = new AbortController()
  browseController = controller
  const version = ++browseRequestVersion

  if (!options.preserveEntries && listing.value?.prefix !== prefix) {
    listing.value = null
  }
  browseLoading.value = true
  browseError.value = ''

  try {
    const response = await fetchStorageObjects({
      prefix,
      pageSize: pageSize.value,
      continuationToken: options.token,
      signal: controller.signal,
    })
    if (controller.signal.aborted || version !== browseRequestVersion) return
    listing.value = response
    rememberFolderLabels(response.folders)
    options.onSuccess?.()
  } catch (error) {
    if (controller.signal.aborted || version !== browseRequestVersion) return
    browseError.value = storageErrorMessage(error)
  } finally {
    if (version === browseRequestVersion) {
      browseLoading.value = false
    }
  }
}

function reloadDirectory() {
  void loadDirectory(currentPrefix.value, {
    token: continuationToken.value,
    preserveEntries: true,
  })
}

async function refreshStorage() {
  await refreshAll()
  await loadDirectory(currentPrefix.value, {
    token: continuationToken.value,
    preserveEntries: true,
  })
  notify(
    loadError.value || browseError.value
      ? '刷新失败，请检查后端服务'
      : '存储桶列表已刷新',
  )
}

function changePageSize() {
  if (browseLoading.value) return
  listing.value = null
  searchQuery.value = ''
  selectedObject.value = null
  resetPagination()
  void loadDirectory(currentPrefix.value)
}

function goToNextPage() {
  const token = listing.value?.next_continuation_token
  if (!token || browseLoading.value) return

  const previousToken = continuationToken.value
  searchQuery.value = ''
  selectedObject.value = null
  void loadDirectory(currentPrefix.value, {
    token,
    preserveEntries: true,
    onSuccess: () => {
      previousPageTokens.value = [
        ...previousPageTokens.value,
        previousToken,
      ]
      continuationToken.value = token
      currentPage.value += 1
    },
  })
}

function goToPreviousPage() {
  if (
    currentPage.value <= 1 ||
    browseLoading.value ||
    previousPageTokens.value.length === 0
  ) {
    return
  }

  const previousTokens = [...previousPageTokens.value]
  const targetToken = previousTokens[previousTokens.length - 1]
  searchQuery.value = ''
  selectedObject.value = null
  void loadDirectory(currentPrefix.value, {
    token: targetToken,
    preserveEntries: true,
    onSuccess: () => {
      previousPageTokens.value = previousTokens.slice(0, -1)
      continuationToken.value = targetToken
      currentPage.value -= 1
    },
  })
}

function copyCurrentPath() {
  const path = currentPrefix.value
    ? `${activeBucket.value}/${currentPrefix.value}`
    : activeBucket.value
  void copy(path, 'current-prefix', '路径已复制')
}

function copySelectedObjectUri() {
  if (!selectedObjectS3Uri.value) return
  void copy(
    selectedObjectS3Uri.value,
    'selected-object',
    '对象 S3 地址已复制',
  )
}

function lockBodyScroll() {
  if (drawerLocked) return
  bodyOverflowBeforeDrawer = document.body.style.overflow
  document.body.style.overflow = 'hidden'
  drawerLocked = true
}

function unlockBodyScroll() {
  if (!drawerLocked) return
  document.body.style.overflow = bodyOverflowBeforeDrawer
  drawerLocked = false
}

function handleKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape' && selectedObject.value) {
    closeObjectDetails()
  }
}

watch(
  currentPrefix,
  (prefix) => {
    void loadDirectory(prefix)
  },
  { immediate: true },
)

watch(selectedObject, (file) => {
  if (file) {
    lockBodyScroll()
  } else {
    unlockBodyScroll()
  }
})

onMounted(() => {
  window.addEventListener('keydown', handleKeydown)
})

onBeforeUnmount(() => {
  browseController?.abort()
  browseRequestVersion += 1
  unlockBodyScroll()
  window.removeEventListener('keydown', handleKeydown)
})
</script>

<template>
  <div class="flex h-full min-h-0 w-full min-w-0 flex-1 flex-col gap-3 p-4 lg:px-6 lg:py-4">
    <header
      class="flex shrink-0 min-w-0 flex-col justify-between gap-3 lg:flex-row lg:items-end"
    >
      <div class="min-w-0 space-y-2">
        <div class="flex min-w-0 flex-wrap items-baseline gap-3">
          <h1 class="min-w-0 text-2xl font-bold tracking-[-0.03em] text-ink">
            <button
              type="button"
              class="block max-w-full truncate text-start hover:underline"
              :title="`返回 ${activeBucket} 根目录`"
              @click="navigateTo('')"
            >
              {{ activeBucket }}
            </button>
          </h1>
          <span class="font-mono text-sm tabular-nums text-ink-soft">
            {{ visibleCount }} 项
          </span>
          <span
            class="inline-flex items-center gap-1.5 rounded-full px-2 py-1 text-xs font-semibold"
            :class="s3Connected ? 'bg-jade-light text-jade' : 'bg-red-50 text-red-700'"
            :title="health?.s3.endpoint || 'RustFS 连接状态'"
          >
            <span
              class="h-1.5 w-1.5 rounded-full"
              :class="s3Connected ? 'bg-jade' : 'bg-seal'"
            />
            RustFS {{ s3Connected ? '连接正常' : '连接异常' }}
          </span>
        </div>

        <div class="flex min-w-0 items-center gap-2">
          <nav
            class="flex min-w-0 flex-1 items-center gap-1 overflow-x-auto whitespace-nowrap py-0.5"
            aria-label="当前路径"
            tabindex="0"
          >
            <template v-if="pathSegments.length">
              <template
                v-for="segment in pathSegments"
                :key="segment.prefix"
              >
                <span class="shrink-0 text-ink-soft">/</span>
                <button
                  type="button"
                  class="shrink-0 text-start text-jade hover:underline"
                  :title="segment.prefix"
                  @click="navigateTo(segment.prefix)"
                >
                  {{ segment.label }}
                </button>
              </template>
            </template>
            <span v-else class="text-ink-soft">/</span>
          </nav>

          <button
            v-if="currentPrefix"
            type="button"
            class="grid h-8 w-8 shrink-0 place-items-center rounded-md text-ink-soft transition hover:bg-black/[0.05] hover:text-ink"
            aria-label="复制当前路径"
            title="复制当前路径"
            @click="copyCurrentPath"
          >
            <AppIcon
              :name="copiedTarget === 'current-prefix' ? 'check' : 'copy'"
              class="h-4 w-4"
            />
          </button>
        </div>
      </div>

      <div class="flex shrink-0 flex-wrap items-center gap-2">
        <button
          type="button"
          class="inline-flex h-8 items-center gap-2 rounded-lg border border-ink/10 bg-surface px-3 text-sm font-medium text-ink transition hover:bg-black/[0.03] disabled:opacity-50"
          :disabled="loading || browseLoading"
          @click="refreshStorage"
        >
          <AppIcon name="refresh" class="h-4 w-4 text-ink-soft" />
          刷新
        </button>
        <RouterLink
          :to="{ name: 'upload' }"
          class="inline-flex h-8 items-center gap-2 rounded-lg bg-elevated px-3 text-sm font-semibold text-white transition hover:bg-jade-dark"
        >
          <AppIcon name="upload" class="h-4 w-4" />
          上传仓库
        </RouterLink>
      </div>
    </header>

    <nav
      class="shrink-0 min-w-0 overflow-x-auto border-b border-ink/10"
      aria-label="Bucket 导航"
    >
      <ul class="flex min-w-max gap-1">
        <li>
          <button
            type="button"
            class="inline-flex min-h-8 items-center border-b-2 border-jade px-3 py-1.5 text-sm font-medium text-jade"
            aria-current="page"
          >
            文件列表
          </button>
        </li>
      </ul>
    </nav>

    <div class="flex min-h-0 min-w-0 flex-1 flex-col">
      <div
        v-if="browseError && listing"
        class="mb-3 flex shrink-0 flex-wrap items-center justify-between gap-3 rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700"
        role="alert"
      >
        <span class="flex items-center gap-2">
          <AppIcon name="alert" class="h-4 w-4 shrink-0" />
          {{ browseError }}
        </span>
        <button
          type="button"
          class="font-semibold underline"
          @click="reloadDirectory"
        >
          重试
        </button>
      </div>

      <section
        class="flex min-h-0 flex-1 flex-col overflow-hidden rounded-xl border border-ink/10 bg-surface"
      >
        <div
          class="flex shrink-0 min-w-0 flex-wrap items-center justify-between gap-3 border-b border-ink/8 p-2"
        >
          <div class="flex min-w-0 flex-1 items-center gap-2">
            <div class="relative w-full max-w-sm">
              <AppIcon
                name="search"
                class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-soft"
              />
              <input
                v-model="searchQuery"
                type="search"
                aria-label="筛选当前页"
                placeholder="筛选当前页"
                class="h-8 w-full rounded-lg border border-ink/10 bg-surface pl-9 pr-8 text-sm text-ink outline-none transition placeholder:text-ink-soft focus:border-jade/40 focus:ring-4 focus:ring-jade/10"
              />
              <button
                v-if="searchQuery"
                type="button"
                class="absolute right-2 top-1/2 grid h-6 w-6 -translate-y-1/2 place-items-center rounded-md text-ink-soft transition hover:bg-black/[0.05] hover:text-ink"
                aria-label="清除搜索"
                @click="searchQuery = ''"
              >
                <AppIcon name="close" class="h-3.5 w-3.5" />
              </button>
            </div>
          </div>

          <div class="flex shrink-0 items-center gap-1">
            <span class="mr-2 text-xs tabular-nums text-ink-soft">
              {{ visibleCount }} 个对象
            </span>
            <button
              type="button"
              class="grid h-8 w-8 place-items-center rounded-lg text-ink-soft transition hover:bg-black/[0.05] hover:text-ink disabled:opacity-45"
              :disabled="browseLoading"
              aria-label="刷新目录"
              title="刷新目录"
              @click="reloadDirectory"
            >
              <AppIcon name="refresh" class="h-4 w-4" />
            </button>
          </div>
        </div>

        <div class="min-h-0 flex-1 overflow-auto">
          <table class="h-full w-full min-w-[640px] table-fixed text-sm [&_td]:align-middle">
            <colgroup>
              <col />
              <col class="w-[110px]" />
              <col class="w-[190px]" />
              <col class="w-[104px]" />
            </colgroup>
            <thead class="bg-paper">
              <tr class="h-8 border-b border-ink/8">
                <th
                  scope="col"
                  class="px-4 py-1.5 text-left font-mono text-[11px] font-medium uppercase tracking-wider text-ink-soft"
                >
                  对象
                </th>
                <th
                  scope="col"
                  class="px-4 py-1.5 text-right font-mono text-[11px] font-medium uppercase tracking-wider text-ink-soft"
                >
                  大小
                </th>
                <th
                  scope="col"
                  class="px-4 py-1.5 text-left font-mono text-[11px] font-medium uppercase tracking-wider text-ink-soft"
                >
                  最后修改时间
                </th>
                <th
                  scope="col"
                  class="px-4 py-1.5 text-right font-mono text-[11px] font-medium uppercase tracking-wider text-ink-soft"
                >
                  操作
                </th>
              </tr>
            </thead>
            <tbody class="divide-y divide-ink/8">
              <tr v-if="browseLoading && !listing">
                <td colspan="4" class="px-4 py-12 text-center">
                  <span
                    class="mx-auto block h-5 w-5 animate-spin rounded-full border-2 border-ink/15 border-t-jade"
                  />
                  <span class="mt-3 block text-sm text-ink-soft">正在加载对象...</span>
                </td>
              </tr>

              <tr v-else-if="browseError && !listing">
                <td colspan="4" class="px-4 py-12 text-center" role="alert">
                  <span
                    class="mx-auto grid h-10 w-10 place-items-center rounded-lg bg-red-50 text-red-700"
                  >
                    <AppIcon name="alert" class="h-4 w-4" />
                  </span>
                  <p class="mt-3 text-sm font-semibold text-ink">
                    文件列表读取失败
                  </p>
                  <p class="mt-1 text-xs text-ink-soft">{{ browseError }}</p>
                  <button
                    type="button"
                    class="mt-3 rounded-lg border border-ink/10 bg-surface px-3 py-1.5 text-xs font-semibold text-ink transition hover:bg-black/[0.03]"
                    @click="reloadDirectory"
                  >
                    重试
                  </button>
                </td>
              </tr>

              <tr v-else-if="listing && visibleCount === 0">
                <td colspan="4" class="px-4 py-12 text-center">
                  <span
                    class="mx-auto grid h-10 w-10 place-items-center rounded-lg bg-paper text-ink-soft"
                  >
                    <AppIcon
                      :name="searchQuery.trim() ? 'search' : 'folder'"
                      class="h-4 w-4"
                    />
                  </span>
                  <p class="mt-3 text-sm font-semibold text-ink">
                    {{ searchQuery.trim() ? '没有匹配的对象' : '当前目录为空' }}
                  </p>
                  <p class="mt-1 text-xs text-ink-soft">
                    {{
                      searchQuery.trim()
                        ? `没有找到包含“${searchQuery.trim()}”的文件或文件夹。`
                        : '该路径下还没有文件。'
                    }}
                  </p>
                  <button
                    v-if="searchQuery.trim()"
                    type="button"
                    class="mt-3 text-xs font-semibold text-jade hover:underline"
                    @click="searchQuery = ''"
                  >
                    清除搜索
                  </button>
                </td>
              </tr>

              <template v-else-if="listing">
                <tr
                  v-for="folder in filteredFolders"
                  :key="folder.prefix"
                  class="transition-colors hover:bg-paper/80"
                >
                  <td class="min-w-0 px-4 py-0.5">
                    <button
                      type="button"
                      class="flex min-w-0 max-w-full items-center gap-2 text-start text-jade hover:underline"
                      :title="folderTitle(folder)"
                      @click="openFolder(folder)"
                    >
                      <span
                        class="grid h-6 w-6 shrink-0 place-items-center rounded-md"
                        :class="
                          folder.resource_type === 'database' || folder.prefix === 'databases/'
                            ? 'bg-jade-light text-jade'
                            : 'bg-gold/15 text-ochre'
                        "
                      >
                        <AppIcon
                          :name="
                            folder.resource_type === 'database' || folder.prefix === 'databases/'
                              ? 'database'
                              : 'folder'
                          "
                          class="h-3.5 w-3.5"
                        />
                      </span>
                      <span class="min-w-0 truncate">{{ folderDisplayName(folder) }}</span>
                    </button>
                  </td>
                  <td
                    class="px-4 py-0.5 text-right tabular-nums text-ink-soft"
                    :title="folderTitle(folder)"
                  >
                    -
                  </td>
                  <td
                    class="px-4 py-0.5 whitespace-nowrap text-ink-soft"
                    :title="folder.updated_at || undefined"
                  >
                    -
                  </td>
                  <td class="px-4 py-0.5 text-right">
                    <button
                      type="button"
                      class="inline-grid h-6 w-6 place-items-center rounded-md text-ink-soft transition hover:bg-black/[0.05] hover:text-ink"
                      :aria-label="`进入 ${folderDisplayName(folder)}`"
                      :title="`进入 ${folderDisplayName(folder)}`"
                      @click="openFolder(folder)"
                    >
                      <AppIcon name="arrowRight" class="h-4 w-4" />
                    </button>
                  </td>
                </tr>

                <tr
                  v-for="file in filteredFiles"
                  :key="file.key"
                  class="transition-colors hover:bg-paper/80"
                >
                  <td class="min-w-0 px-4 py-0.5">
                    <button
                      type="button"
                      class="flex min-w-0 max-w-full items-center gap-2 text-start text-jade hover:underline"
                      :title="file.key"
                      @click="openObjectDetails(file)"
                    >
                      <span
                        class="grid h-6 w-6 shrink-0 place-items-center rounded-md"
                        :class="objectIconTone(file)"
                      >
                        <AppIcon
                          :name="objectIconName(file)"
                          class="h-3.5 w-3.5"
                        />
                      </span>
                      <span class="min-w-0 truncate">{{ file.name }}</span>
                    </button>
                  </td>
                  <td class="px-4 py-0.5 text-right tabular-nums text-ink-soft">
                    {{ formatBytes(file.size_bytes) }}
                  </td>
                  <td class="px-4 py-0.5 whitespace-nowrap tabular-nums text-ink-soft">
                    {{ formatDateTime(file.last_modified) }}
                  </td>
                  <td class="px-4 py-0.5">
                    <div class="flex items-center justify-end gap-0.5">
                      <button
                        type="button"
                        class="grid h-6 w-6 place-items-center rounded-md text-ink-soft transition hover:bg-black/[0.05] hover:text-ink"
                        :aria-label="`查看 ${file.name} 详情`"
                        :title="`查看 ${file.name} 详情`"
                        @click="openObjectDetails(file)"
                      >
                        <AppIcon name="fileText" class="h-4 w-4" />
                      </button>
                      <a
                        v-if="objectDownloadUrl(file)"
                        :href="objectDownloadUrl(file)"
                        :download="file.name"
                        class="grid h-6 w-6 place-items-center rounded-md text-ink-soft transition hover:bg-black/[0.05] hover:text-ink"
                        :aria-label="`下载 ${file.name}`"
                        :title="`下载 ${file.name}`"
                        @click.stop
                      >
                        <AppIcon name="download" class="h-4 w-4" />
                      </a>
                    </div>
                  </td>
                </tr>
              </template>
            </tbody>
          </table>
        </div>

        <footer
          v-if="listing"
          class="flex shrink-0 flex-col gap-2 border-t border-ink/8 px-3 py-1.5 text-xs text-ink-soft sm:flex-row sm:items-center sm:justify-between"
        >
          <p class="min-w-0 truncate font-mono">{{ currentS3Path }}</p>

          <div class="flex flex-wrap items-center gap-2">
            <label class="inline-flex items-center gap-1.5">
              <span>每页</span>
              <select
                v-model.number="pageSize"
                class="h-7 rounded-lg border border-ink/10 bg-surface px-2 text-xs text-ink outline-none transition focus:border-jade/40 focus:ring-2 focus:ring-jade/10 disabled:opacity-50"
                :disabled="browseLoading"
                aria-label="每页显示数量"
                @change="changePageSize"
              >
                <option
                  v-for="size in PAGE_SIZE_OPTIONS"
                  :key="size"
                  :value="size"
                >
                  {{ size }} 条
                </option>
              </select>
            </label>

            <span class="tabular-nums">本页 {{ pageEntryCount }} 项</span>

            <button
              type="button"
              class="inline-flex h-7 items-center gap-1 rounded-lg border border-ink/10 bg-surface px-2.5 font-semibold text-ink transition hover:bg-black/[0.03] disabled:cursor-not-allowed disabled:opacity-40"
              :disabled="currentPage <= 1 || browseLoading"
              @click="goToPreviousPage"
            >
              <AppIcon name="chevronRight" class="h-3.5 w-3.5 rotate-180" />
              上一页
            </button>

            <span class="inline-flex h-7 min-w-14 items-center justify-center rounded-lg bg-paper px-2 font-semibold text-ink">
              第 {{ currentPage }} 页
            </span>

            <button
              type="button"
              class="inline-flex h-7 items-center gap-1 rounded-lg border border-ink/10 bg-surface px-2.5 font-semibold text-ink transition hover:bg-black/[0.03] disabled:cursor-not-allowed disabled:opacity-40"
              :disabled="!hasNextPage || browseLoading"
              @click="goToNextPage"
            >
              下一页
              <AppIcon name="chevronRight" class="h-3.5 w-3.5" />
            </button>

            <span
              v-if="browseLoading"
              class="h-4 w-4 animate-spin rounded-full border-2 border-ink/15 border-t-jade"
              aria-label="正在翻页"
            />
          </div>
        </footer>
      </section>
    </div>

    <Teleport to="body">
      <Transition
        enter-active-class="transition duration-200 ease-out"
        enter-from-class="opacity-0"
        enter-to-class="opacity-100"
        leave-active-class="transition duration-150 ease-in"
        leave-from-class="opacity-100"
        leave-to-class="opacity-0"
      >
        <div v-if="selectedObject" class="fixed inset-0 z-[80]">
          <button
            type="button"
            class="absolute inset-0 bg-black/25 backdrop-blur-[2px]"
            aria-label="关闭文件详情"
            @click="closeObjectDetails"
          />

          <aside
            role="dialog"
            aria-modal="true"
            aria-labelledby="object-details-title"
            class="absolute bottom-3 right-3 flex max-h-[min(720px,calc(100dvh-1.5rem))] w-[calc(100%-1.5rem)] max-w-[420px] flex-col overflow-hidden rounded-2xl border border-ink/10 bg-surface shadow-2xl sm:bottom-4 sm:right-4 sm:max-h-[min(760px,calc(100dvh-2rem))] sm:w-[calc(100%-2rem)]"
          >
            <header
              class="flex items-center justify-between gap-4 border-b border-ink/10 px-5 py-4"
            >
              <div>
                <p class="text-xs font-bold uppercase tracking-[0.14em] text-jade">
                  Object Details
                </p>
                <h2
                  id="object-details-title"
                  class="mt-1 font-display text-lg font-bold tracking-[-0.02em] text-ink"
                >
                  文件详情
                </h2>
              </div>
              <button
                type="button"
                class="grid h-9 w-9 place-items-center rounded-lg text-ink-soft transition hover:bg-black/[0.05] hover:text-ink"
                aria-label="关闭文件详情"
                @click="closeObjectDetails"
              >
                <AppIcon name="close" class="h-4 w-4" />
              </button>
            </header>

            <div class="flex-1 overflow-y-auto px-5 py-5">
              <div class="flex items-start gap-3.5 rounded-xl border border-ink/8 bg-paper p-4">
                <span
                  class="grid h-10 w-10 shrink-0 place-items-center rounded-lg"
                  :class="objectIconTone(selectedObject)"
                >
                  <AppIcon :name="objectIconName(selectedObject)" class="h-5 w-5" />
                </span>
                <div class="min-w-0">
                  <h3 class="break-all font-mono text-base font-bold text-ink">
                    {{ selectedObject.name }}
                  </h3>
                  <p class="mt-1 text-sm text-ink-soft">
                    {{ fileTypeLabel(selectedObject) }} ·
                    {{ formatBytes(selectedObject.size_bytes) }}
                  </p>
                </div>
              </div>

              <section class="mt-5">
                <h3 class="text-xs font-bold uppercase tracking-[0.12em] text-ink-soft">
                  基本信息
                </h3>
                <dl class="mt-2 divide-y divide-ink/8 border-y border-ink/8">
                  <div class="grid grid-cols-[96px_minmax(0,1fr)] gap-3 py-3">
                    <dt class="text-xs font-medium text-ink-soft">Object Key</dt>
                    <dd class="break-all text-right font-mono text-xs font-semibold text-ink">
                      {{ selectedObject.key }}
                    </dd>
                  </div>
                  <div class="grid grid-cols-[96px_minmax(0,1fr)] gap-3 py-3">
                    <dt class="text-xs font-medium text-ink-soft">文件大小</dt>
                    <dd class="text-right text-sm font-semibold text-ink">
                      {{ formatBytes(selectedObject.size_bytes) }}
                    </dd>
                  </div>
                  <div class="grid grid-cols-[96px_minmax(0,1fr)] gap-3 py-3">
                    <dt class="text-xs font-medium text-ink-soft">内容类型</dt>
                    <dd class="break-all text-right font-mono text-xs text-ink">
                      {{ selectedObject.content_type || 'application/octet-stream' }}
                    </dd>
                  </div>
                  <div class="grid grid-cols-[96px_minmax(0,1fr)] gap-3 py-3">
                    <dt class="text-xs font-medium text-ink-soft">存储类型</dt>
                    <dd class="text-right text-sm font-semibold text-ink">
                      {{ storageClassLabel(selectedObject.storage_class) }}
                    </dd>
                  </div>
                  <div class="grid grid-cols-[96px_minmax(0,1fr)] gap-3 py-3">
                    <dt class="text-xs font-medium text-ink-soft">最后修改</dt>
                    <dd class="text-right text-sm font-semibold text-ink">
                      {{ formatDateTime(selectedObject.last_modified) }}
                    </dd>
                  </div>
                  <div class="grid grid-cols-[96px_minmax(0,1fr)] gap-3 py-3">
                    <dt class="text-xs font-medium text-ink-soft">ETag</dt>
                    <dd class="break-all text-right font-mono text-xs text-ink">
                      {{ selectedObject.etag || '-' }}
                    </dd>
                  </div>
                </dl>
              </section>

              <section class="mt-5">
                <h3 class="text-xs font-bold uppercase tracking-[0.12em] text-ink-soft">
                  所属仓库
                </h3>
                <div class="mt-2 rounded-xl border border-ink/8 bg-paper p-4">
                  <template v-if="selectedObject.model_id">
                    <p class="break-all text-sm font-semibold text-ink">
                      {{ selectedObject.model_name }}
                    </p>
                    <p class="mt-1 break-all font-mono text-xs text-ink-soft">
                      仓库内路径：{{ selectedObject.relative_path || selectedObject.name }}
                    </p>
                    <p class="mt-1 font-mono text-xs text-ink-soft">
                      Model ID：{{ selectedObject.model_id }}
                    </p>
                    <RouterLink
                      :to="{
                        name: 'model-detail',
                        params: { modelId: selectedObject.model_id },
                      }"
                      class="mt-3 inline-flex items-center gap-1.5 text-sm font-semibold text-jade hover:underline"
                      @click="closeObjectDetails"
                    >
                      打开模型详情
                      <AppIcon name="arrowRight" class="h-3.5 w-3.5" />
                    </RouterLink>
                  </template>
                  <template v-else-if="selectedObject.database_id">
                    <p class="break-all text-sm font-semibold text-ink">
                      {{ selectedObject.database_name }}
                    </p>
                    <p class="mt-1 break-all font-mono text-xs text-ink-soft">
                      仓库内路径：{{ selectedObject.relative_path || selectedObject.name }}
                    </p>
                    <p class="mt-1 font-mono text-xs text-ink-soft">
                      Database ID：{{ selectedObject.database_id }}
                    </p>
                    <RouterLink
                      :to="{
                        name: 'database-detail',
                        params: { databaseId: selectedObject.database_id },
                      }"
                      class="mt-3 inline-flex items-center gap-1.5 text-sm font-semibold text-jade hover:underline"
                      @click="closeObjectDetails"
                    >
                      打开数据库详情
                      <AppIcon name="arrowRight" class="h-3.5 w-3.5" />
                    </RouterLink>
                  </template>
                  <template v-else>
                    <p class="text-sm font-semibold text-ink">未登记对象</p>
                    <p class="mt-1 text-xs leading-5 text-ink-soft">
                      该对象存在于 RustFS Bucket 中，但未关联到 YunZhai 的模型或数据仓库记录。
                    </p>
                  </template>
                </div>
              </section>

              <section class="mt-5">
                <div class="flex items-center justify-between gap-3">
                  <h3 class="text-xs font-bold uppercase tracking-[0.12em] text-ink-soft">
                    S3 地址
                  </h3>
                  <button
                    type="button"
                    class="inline-flex items-center gap-1.5 text-xs font-semibold text-jade hover:underline"
                    @click="copySelectedObjectUri"
                  >
                    <AppIcon
                      :name="copiedTarget === 'selected-object' ? 'check' : 'copy'"
                      class="h-3.5 w-3.5"
                    />
                    {{ copiedTarget === 'selected-object' ? '已复制' : '复制' }}
                  </button>
                </div>
                <p
                  class="mt-2 break-all rounded-lg border border-ink/8 bg-paper px-3.5 py-3 font-mono text-xs leading-5 text-ink-soft"
                >
                  {{ selectedObjectS3Uri }}
                </p>
              </section>
            </div>

            <footer class="flex flex-wrap gap-2 border-t border-ink/10 px-5 py-4">
              <a
                v-if="selectedObjectDownloadUrl"
                :href="selectedObjectDownloadUrl"
                :download="selectedObject.name"
                class="inline-flex flex-1 items-center justify-center gap-2 rounded-lg bg-elevated px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-jade-dark"
              >
                <AppIcon name="download" class="h-4 w-4" />
                下载文件
              </a>
              <button
                type="button"
                class="inline-flex items-center justify-center gap-2 rounded-lg border border-ink/10 bg-surface px-4 py-2.5 text-sm font-semibold text-ink transition hover:bg-black/[0.03]"
                @click="copySelectedObjectUri"
              >
                <AppIcon
                  :name="copiedTarget === 'selected-object' ? 'check' : 'copy'"
                  class="h-4 w-4"
                />
                复制 S3 地址
              </button>
            </footer>
          </aside>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>
