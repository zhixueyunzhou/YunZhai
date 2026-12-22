<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { errorMessage } from '@/api/client'
import {
  databaseFileUrl,
  deleteDatabase,
  fetchDatabaseDetails,
  fetchDatabaseFileText,
  updateDatabaseName,
} from '@/api/databases'
import AppIcon from '@/components/AppIcon.vue'
import MarkdownReader from '@/components/MarkdownReader.vue'
import { useClipboard } from '@/composables/useClipboard'
import { useToast } from '@/composables/useToast'
import { useYunzhai } from '@/composables/useYunzhai'
import type { DatabaseDetails, ModelFile } from '@/types/yunzhai'
import { buildDownloadCommand } from '@/utils/commands'
import {
  formatBytes,
  formatDateTime,
  formatTime,
  repoNameParts,
  statusClass,
  statusDotClass,
  statusLabel,
} from '@/utils/format'
import {
  extractReadmeDocument,
  frontmatterMetadataItems,
  type MetadataItem,
  type ReadmeDocument,
} from '@/utils/markdown'

const MAX_README_BYTES = 2 * 1024 * 1024
const MAX_FILE_PREVIEW_BYTES = 2 * 1024 * 1024
const DELETE_WAIT_SECONDS = 5
const INSTALL_COMMAND = 'pip install -U yunzhai'

type FilePreviewKind = 'markdown' | 'json' | 'text' | 'image' | 'pdf' | 'binary'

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

const TEXT_EXTENSIONS = new Set([
  'bat',
  'cfg',
  'conf',
  'csv',
  'env',
  'ini',
  'jsonl',
  'log',
  'ps1',
  'py',
  'sh',
  'sql',
  'toml',
  'tsv',
  'txt',
  'xml',
  'yaml',
  'yml',
])

const TEXT_MIME_TYPES = new Set([
  'application/sql',
  'application/toml',
  'application/x-yaml',
  'application/xml',
  'application/yaml',
])

const route = useRoute()
const router = useRouter()
const { copiedTarget, copy } = useClipboard()
const { notify } = useToast()
const { publicEndpoint, refreshAll } = useYunzhai()

const details = ref<DatabaseDetails | null>(null)
const loading = ref(true)
const loadError = ref('')
const activeTab = ref<'overview' | 'files'>('overview')

const readmeDocument = ref<ReadmeDocument>({ body: '', metadata: {} })
const readmeFileName = ref('README.md')
const readmeLoading = ref(false)
const readmeError = ref('')

const editingRepoId = ref(false)
const repoIdDraft = ref('')
const renameLoading = ref(false)
const renameError = ref('')
const deleteDialogOpen = ref(false)
const deleteCountdown = ref(DELETE_WAIT_SECONDS)
const deleteConfirmInput = ref('')
const deleting = ref(false)
const deleteError = ref('')
const previewFile = ref<ModelFile | null>(null)
const previewLoading = ref(false)
const previewError = ref('')
const previewText = ref('')

let contentController: AbortController | null = null
let previewController: AbortController | null = null
let deleteTimer: ReturnType<typeof setInterval> | null = null
let requestVersion = 0

const repoParts = computed(() => repoNameParts(details.value?.name ?? ''))
const repoId = computed(() => repoParts.value.full)
const previewKind = computed<FilePreviewKind | null>(() =>
  previewFile.value ? filePreviewKind(previewFile.value) : null,
)
const downloadCommandReady = computed(() =>
  Boolean(details.value && publicEndpoint.value),
)
const downloadCommand = computed(() => {
  if (!details.value) return ''
  if (!publicEndpoint.value) return '正在获取局域网地址...'
  return buildDownloadCommand(details.value, publicEndpoint.value, 'database')
})
const deleteInputMatches = computed(
  () => Boolean(details.value && deleteConfirmInput.value.trim() === repoId.value),
)
const canConfirmDelete = computed(
  () =>
    deleteCountdown.value === 0 &&
    deleteInputMatches.value &&
    !deleting.value,
)

const databaseMetadata = computed<MetadataItem[]>(() => {
  const database = details.value
  if (!database) return []
  return [
    { key: 'status', label: '存储状态', value: statusLabel(database.status) },
    { key: 'files', label: '文件数量', value: `${database.file_count} 个` },
    { key: 'size', label: '数据大小', value: formatBytes(database.size_bytes) },
    { key: 'updated', label: '更新时间', value: formatDateTime(database.updated_at) },
    { key: 'created', label: '创建时间', value: formatDateTime(database.created_at) },
    { key: 'source', label: '来源文件夹', value: database.source_folder },
  ]
})

const readmeMetadata = computed<MetadataItem[]>(() =>
  frontmatterMetadataItems(readmeDocument.value.metadata),
)

function databaseIdFromRoute(): string {
  const value = route.params.databaseId
  if (Array.isArray(value)) return value[0] ?? ''
  return value ?? ''
}

function findRootFile(files: ModelFile[], names: string[]): ModelFile | undefined {
  const expected = new Set(names.map((name) => name.toLowerCase()))
  return files.find((file) =>
    expected.has(file.relative_path.replaceAll('\\', '/').toLowerCase()),
  )
}

function fileExtension(path: string): string {
  const filename = path.replaceAll('\\', '/').split('/').pop() ?? ''
  const dotIndex = filename.lastIndexOf('.')
  return dotIndex >= 0 ? filename.slice(dotIndex + 1).toLowerCase() : ''
}

function fileBasename(path: string): string {
  return (path.replaceAll('\\', '/').split('/').pop() ?? '').toLowerCase()
}

function filePreviewKind(file: ModelFile): FilePreviewKind {
  const extension = fileExtension(file.relative_path)
  const contentType = (file.content_type ?? '').toLowerCase()
  const basename = fileBasename(file.relative_path)

  if (extension === 'pdf' || contentType === 'application/pdf') return 'pdf'
  if (extension === 'svg' || contentType === 'image/svg+xml') return 'image'
  if (IMAGE_EXTENSIONS.has(extension) || contentType.startsWith('image/')) return 'image'
  if (extension === 'md' || extension === 'markdown' || contentType === 'text/markdown') {
    return 'markdown'
  }
  if (
    extension === 'json' ||
    contentType === 'application/json' ||
    contentType.endsWith('+json')
  ) {
    return 'json'
  }
  if (
    TEXT_EXTENSIONS.has(extension) ||
    TEXT_MIME_TYPES.has(contentType) ||
    contentType.startsWith('text/') ||
    ['license', 'readme'].includes(basename)
  ) {
    return 'text'
  }
  return 'binary'
}

function formatJsonPreview(source: string): string {
  try {
    return JSON.stringify(JSON.parse(source), null, 2)
  } catch {
    return source
  }
}

function closeFilePreview() {
  previewController?.abort()
  previewController = null
  previewFile.value = null
  previewLoading.value = false
  previewError.value = ''
  previewText.value = ''
}

function openFilePreview(file: ModelFile) {
  closeFilePreview()
  previewFile.value = file
  const kind = filePreviewKind(file)

  if (kind !== 'markdown' && kind !== 'json' && kind !== 'text') return
  if (file.size_bytes > MAX_FILE_PREVIEW_BYTES) {
    previewError.value = `文件超过 ${formatBytes(MAX_FILE_PREVIEW_BYTES)}，已跳过浏览器阅读。`
    return
  }

  const databaseId = details.value?.id || databaseIdFromRoute()
  if (!databaseId) {
    previewError.value = '数据库 ID 不能为空'
    return
  }

  const controller = new AbortController()
  previewController = controller
  previewLoading.value = true
  fetchDatabaseFileText(databaseId, file.relative_path, controller.signal)
    .then((source) => {
      if (controller.signal.aborted) return
      previewText.value = kind === 'json' ? formatJsonPreview(source) : source
    })
    .catch((error) => {
      if (controller.signal.aborted) return
      previewError.value = errorMessage(error, '读取文件失败')
    })
    .finally(() => {
      if (previewController === controller) previewLoading.value = false
    })
}

function handlePreviewKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape' && previewFile.value) {
    closeFilePreview()
  }
}

function resetContent() {
  contentController?.abort()
  contentController = null
  readmeDocument.value = { body: '', metadata: {} }
  readmeFileName.value = 'README.md'
  readmeLoading.value = false
  readmeError.value = ''
}

async function loadDatabaseContent(database: DatabaseDetails, version: number) {
  resetContent()
  const controller = new AbortController()
  contentController = controller

  const readmeFile = findRootFile(database.files, [
    'readme.md',
    'readme.markdown',
    'readme.txt',
    'readme',
  ])
  if (!readmeFile) return

  readmeFileName.value = readmeFile.relative_path
  if (readmeFile.size_bytes > MAX_README_BYTES) {
    readmeError.value = `README 超过 ${formatBytes(MAX_README_BYTES)}，已跳过在线预览。`
    return
  }

  readmeLoading.value = true
  try {
    const source = await fetchDatabaseFileText(
      database.id,
      readmeFile.relative_path,
      controller.signal,
    )
    if (version !== requestVersion || controller.signal.aborted) return
    readmeDocument.value = extractReadmeDocument(source)
  } catch (error) {
    if (controller.signal.aborted) return
    readmeError.value = errorMessage(error, '读取 README 失败')
  } finally {
    if (version === requestVersion) readmeLoading.value = false
  }
}

async function loadDatabase() {
  const version = ++requestVersion
  closeFilePreview()
  editingRepoId.value = false
  renameError.value = ''
  closeDeleteDialog()
  const databaseId = databaseIdFromRoute()
  if (!databaseId) {
    resetContent()
    details.value = null
    loadError.value = '数据库 ID 不能为空'
    loading.value = false
    return
  }

  loading.value = true
  loadError.value = ''
  try {
    const database = await fetchDatabaseDetails(databaseId)
    if (version !== requestVersion) return
    details.value = database
    loading.value = false
    await loadDatabaseContent(database, version)
  } catch (error) {
    if (version !== requestVersion) return
    resetContent()
    details.value = null
    loadError.value = errorMessage(error, '加载数据库详情失败')
  } finally {
    if (version === requestVersion) loading.value = false
  }
}

function copyRepoId() {
  if (!repoId.value) return
  void copy(repoId.value, 'repo-id', '仓库 ID 已复制')
}

function startRename() {
  if (!details.value) return
  repoIdDraft.value = repoId.value
  renameError.value = ''
  editingRepoId.value = true
}

function cancelRename() {
  editingRepoId.value = false
  renameError.value = ''
}

async function saveRename() {
  if (!details.value || !repoIdDraft.value.trim()) return
  renameLoading.value = true
  renameError.value = ''
  try {
    const updated = await updateDatabaseName(details.value.id, repoIdDraft.value)
    details.value = { ...details.value, ...updated }
    editingRepoId.value = false
    await refreshAll()
  } catch (error) {
    renameError.value = errorMessage(error, '修改仓库 ID 失败')
  } finally {
    renameLoading.value = false
  }
}

function clearDeleteTimer() {
  if (deleteTimer) {
    clearInterval(deleteTimer)
    deleteTimer = null
  }
}

function openDeleteDialog() {
  if (!details.value) return
  clearDeleteTimer()
  deleteConfirmInput.value = ''
  deleteError.value = ''
  deleteCountdown.value = DELETE_WAIT_SECONDS
  deleteDialogOpen.value = true
  deleteTimer = setInterval(() => {
    if (deleteCountdown.value <= 1) {
      deleteCountdown.value = 0
      clearDeleteTimer()
      return
    }
    deleteCountdown.value -= 1
  }, 1000)
}

function closeDeleteDialog() {
  if (deleting.value) return
  clearDeleteTimer()
  deleteDialogOpen.value = false
  deleteError.value = ''
}

async function confirmDelete() {
  if (!details.value || !canConfirmDelete.value) return
  deleting.value = true
  deleteError.value = ''
  try {
    const result = await deleteDatabase(
      details.value.id,
      deleteConfirmInput.value.trim(),
    )
    clearDeleteTimer()
    deleteDialogOpen.value = false
    details.value = null
    notify(`数据库已删除：${result.name}（清理 ${result.deleted_objects} 个 RustFS 对象）`)
    await refreshAll()
    await router.push({ name: 'databases' })
  } catch (error) {
    deleteError.value = errorMessage(error, '删除数据库失败')
  } finally {
    deleting.value = false
  }
}

function copyS3Path() {
  if (!details.value) return
  void copy(
    `s3://${details.value.bucket}/${details.value.prefix}/`,
    's3-path',
    '数据库 S3 路径已复制',
  )
}

function copyInstallCommand() {
  void copy(INSTALL_COMMAND, 'install-command', '安装命令已复制')
}

function copyDownloadCommand() {
  if (!downloadCommandReady.value) return
  void copy(downloadCommand.value, 'download-command', '下载命令已复制')
}

watch(
  () => route.params.databaseId,
  () => {
    activeTab.value = 'overview'
    void loadDatabase()
  },
)

onMounted(() => {
  void loadDatabase()
  window.addEventListener('keydown', handlePreviewKeydown)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handlePreviewKeydown)
  requestVersion += 1
  contentController?.abort()
  previewController?.abort()
  clearDeleteTimer()
})
</script>

<template>
  <div class="space-y-5">
    <section
      class="overflow-hidden rounded-[22px] border border-ink/10 bg-surface shadow-[0_16px_45px_-34px_rgba(0,0,0,0.55)]"
    >
      <div class="flex flex-col gap-4 p-5 sm:p-6 lg:flex-row lg:items-start lg:justify-between">
        <div class="min-w-0">
          <RouterLink
            :to="{ name: 'databases' }"
            class="inline-flex items-center gap-1.5 text-sm font-semibold text-jade transition hover:text-jade-dark"
          >
            <AppIcon name="arrowRight" class="h-3.5 w-3.5 rotate-180" />
            返回数据仓库
          </RouterLink>

          <div v-if="details" class="mt-3 flex min-w-0 items-start gap-3">
            <span
              class="grid h-12 w-12 shrink-0 place-items-center rounded-2xl border border-jade/20 bg-jade-light text-jade"
            >
              <AppIcon name="database" class="h-5 w-5" />
            </span>
            <div class="min-w-0">
              <h1
                class="break-all text-2xl font-bold tracking-[-0.02em] text-ink sm:text-3xl"
              >
                <span v-if="repoParts.namespace" class="text-ink-soft">
                  {{ repoParts.namespace }}/
                </span>
                <span>{{ repoParts.repository }}</span>
              </h1>
              <div class="mt-2 flex flex-wrap items-center gap-1.5">
                <span
                  class="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-bold"
                  :class="statusClass(details.status)"
                >
                  <span class="h-1.5 w-1.5 rounded-full" :class="statusDotClass(details.status)" />
                  {{ statusLabel(details.status) }}
                </span>
                <span
                  class="rounded-full bg-elevated px-2.5 py-1 text-xs font-bold text-white"
                >
                  数据库
                </span>
                <span
                  class="rounded-full border border-ink/8 bg-black/[0.04] px-2.5 py-1 text-xs font-medium text-ink-soft"
                >
                  {{ details.file_count }} 个文件
                </span>
                <span
                  class="rounded-full border border-ink/8 bg-black/[0.04] px-2.5 py-1 text-xs font-medium text-ink-soft"
                >
                  {{ formatBytes(details.size_bytes) }}
                </span>
                <span
                  class="rounded-full border border-ink/8 bg-black/[0.04] px-2.5 py-1 text-xs font-medium text-ink-soft"
                >
                  更新于 {{ formatTime(details.updated_at) }}
                </span>
              </div>
            </div>
          </div>

          <h1 v-else class="mt-3 text-2xl font-bold tracking-[-0.02em] text-ink sm:text-3xl">
            数据库详情
          </h1>
        </div>

        <div class="flex flex-wrap items-center gap-2">
          <button
            type="button"
            class="inline-flex items-center gap-2 rounded-xl bg-elevated px-3.5 py-2.5 text-sm font-semibold text-white shadow-soft transition hover:bg-jade-dark disabled:cursor-not-allowed disabled:opacity-50"
            :disabled="!details"
            @click="copyRepoId"
          >
            <AppIcon
              :name="copiedTarget === 'repo-id' ? 'check' : 'copy'"
              class="h-3.5 w-3.5"
            />
            {{ copiedTarget === 'repo-id' ? '已复制' : '复制仓库 ID' }}
          </button>
          <button
            type="button"
            class="inline-flex items-center gap-2 rounded-xl border border-ink/10 bg-surface px-3.5 py-2.5 text-sm font-semibold text-ink transition hover:border-ink/20 hover:bg-black/[0.03] disabled:opacity-50"
            :disabled="!details"
            @click="startRename"
          >
            <AppIcon name="settings" class="h-3.5 w-3.5 text-ink-soft" />
            修改仓库 ID
          </button>
          <button
            type="button"
            class="inline-flex items-center gap-2 rounded-xl border border-ink/10 bg-surface px-3.5 py-2.5 text-sm font-semibold text-ink transition hover:border-ink/20 hover:bg-black/[0.03] disabled:opacity-50"
            :disabled="loading"
            @click="loadDatabase"
          >
            <AppIcon name="refresh" class="h-3.5 w-3.5 text-ink-soft" />
            刷新
          </button>
          <button
            type="button"
            class="inline-flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm font-semibold text-red-700 transition hover:border-red-300 hover:bg-red-100 disabled:cursor-not-allowed disabled:opacity-50"
            :disabled="!details"
            @click="openDeleteDialog"
          >
            <AppIcon name="alert" class="h-3.5 w-3.5" />
            删除数据库
          </button>
        </div>
      </div>

      <div
        v-if="details"
        class="border-t border-ink/8 px-5 py-4 sm:px-6 sm:py-5"
      >
        <div
          class="flex items-center gap-1.5 text-xs font-bold uppercase tracking-[0.12em] text-jade"
        >
          <AppIcon name="terminal" class="h-3.5 w-3.5" />
          使用数据库
        </div>

        <div class="mt-4 space-y-2">
          <div
            class="flex flex-col gap-2 rounded-xl border border-ink/8 bg-black/[0.04] p-3 sm:grid sm:grid-cols-[64px_minmax(0,1fr)_auto] sm:items-center sm:gap-3"
          >
            <span class="text-xs font-bold text-ink-soft">安装 CLI</span>
            <code class="min-w-0 whitespace-pre-wrap break-all font-mono text-sm leading-6 text-ink-soft">{{ INSTALL_COMMAND }}</code>
            <button
              type="button"
              class="inline-flex shrink-0 items-center justify-center gap-1.5 self-start rounded-lg border border-ink/10 bg-surface px-2.5 py-1.5 text-sm font-semibold text-ink-soft transition hover:border-ink/20 hover:text-ink sm:self-center"
              aria-label="复制安装命令"
              @click="copyInstallCommand"
            >
              <AppIcon
                :name="copiedTarget === 'install-command' ? 'check' : 'copy'"
                class="h-3.5 w-3.5"
              />
              {{ copiedTarget === 'install-command' ? '已复制' : '复制' }}
            </button>
          </div>

          <div
            class="flex flex-col gap-2 rounded-xl border border-ink/8 bg-black/[0.04] p-3 sm:grid sm:grid-cols-[64px_minmax(0,1fr)_auto] sm:items-center sm:gap-3"
          >
            <span class="text-xs font-bold text-ink-soft">下载数据库</span>
            <code class="min-w-0 whitespace-pre-wrap break-all font-mono text-sm leading-6 text-ink-soft">{{ downloadCommand }}</code>
            <button
              type="button"
              class="inline-flex shrink-0 items-center justify-center gap-1.5 self-start rounded-lg border border-ink/10 bg-surface px-2.5 py-1.5 text-sm font-semibold text-ink-soft transition hover:border-ink/20 hover:text-ink disabled:cursor-not-allowed disabled:opacity-45 sm:self-center"
              :disabled="!downloadCommandReady"
              aria-label="复制下载命令"
              @click="copyDownloadCommand"
            >
              <AppIcon
                :name="copiedTarget === 'download-command' ? 'check' : 'copy'"
                class="h-3.5 w-3.5"
              />
              {{ copiedTarget === 'download-command' ? '已复制' : '复制' }}
            </button>
          </div>
        </div>
      </div>

      <nav
        v-if="details"
        class="flex gap-6 border-t border-ink/8 px-5 sm:px-6"
        aria-label="数据库详情导航"
      >
        <button
          type="button"
          class="relative border-b-2 px-0 py-3.5 text-sm font-semibold transition"
          :class="
            activeTab === 'overview'
              ? 'border-jade text-jade'
              : 'border-transparent text-ink-soft hover:text-ink'
          "
          @click="activeTab = 'overview'"
        >
          数据库说明
        </button>
        <button
          type="button"
          class="relative inline-flex items-center gap-1.5 border-b-2 px-0 py-3.5 text-sm font-semibold transition"
          :class="
            activeTab === 'files'
              ? 'border-jade text-jade'
              : 'border-transparent text-ink-soft hover:text-ink'
          "
          @click="activeTab = 'files'"
        >
          文件和备份
          <span
            class="rounded-full px-1.5 py-0.5 text-xs font-bold"
            :class="activeTab === 'files' ? 'bg-jade-light text-jade' : 'bg-ink/5 text-ink-soft'"
          >
            {{ details.file_count }}
          </span>
        </button>
      </nav>
    </section>

    <section
      v-if="editingRepoId && details"
      class="rounded-[22px] border border-jade/20 bg-surface p-5 shadow-[0_16px_45px_-34px_rgba(0,0,0,0.55)]"
    >
      <form class="flex flex-col gap-4" @submit.prevent="saveRename">
        <div>
          <label for="database-repo-id-input" class="text-sm font-semibold text-ink">
            新的仓库 ID
          </label>
          <p class="mt-1 text-sm leading-6 text-ink-soft">
            使用“命名空间/仓库名”格式，例如 mysql/prod-backup。
          </p>
        </div>

        <div class="flex flex-col gap-2.5 sm:flex-row">
          <input
            id="database-repo-id-input"
            v-model="repoIdDraft"
            type="text"
            autocomplete="off"
            placeholder="mysql/prod-backup"
            class="h-11 min-w-0 flex-1 rounded-xl border border-ink/12 bg-black/[0.03] px-3.5 font-mono text-sm text-ink outline-none transition placeholder:text-ink-soft focus:border-jade/45 focus:ring-4 focus:ring-jade/10"
          />
          <div class="flex items-center gap-2">
            <button
              type="button"
              class="h-11 rounded-xl border border-ink/10 bg-surface px-4 text-sm font-semibold text-ink transition hover:border-ink/20"
              :disabled="renameLoading"
              @click="cancelRename"
            >
              取消
            </button>
            <button
              type="submit"
              class="h-11 rounded-xl bg-elevated px-4 text-sm font-semibold text-white transition hover:bg-jade-dark disabled:cursor-not-allowed disabled:opacity-50"
              :disabled="renameLoading || !repoIdDraft.trim()"
            >
              {{ renameLoading ? '保存中...' : '保存修改' }}
            </button>
          </div>
        </div>

        <p
          v-if="renameError"
          class="rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700"
        >
          {{ renameError }}
        </p>
      </form>
    </section>

    <div
      v-if="loadError"
      class="flex flex-col gap-3 rounded-2xl border border-red-200 bg-red-50 px-4 py-3.5 text-sm text-red-700 sm:flex-row sm:items-center sm:justify-between"
    >
      <span class="flex items-center gap-2">
        <AppIcon name="alert" class="h-4 w-4 shrink-0" />
        {{ loadError }}
      </span>
      <RouterLink
        :to="{ name: 'databases' }"
        class="self-start rounded-lg border border-red-200 bg-surface px-3 py-1.5 font-semibold sm:self-auto"
      >
        返回数据仓库
      </RouterLink>
    </div>

    <section
      v-else-if="loading"
      class="flex items-center justify-center gap-2 rounded-[22px] border border-ink/10 bg-surface px-6 py-20 text-sm text-ink-soft"
    >
      <span class="h-2 w-2 animate-pulse-soft rounded-full bg-jade" />
      正在读取数据库信息...
    </section>

    <div
      v-else-if="details"
      class="grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_340px]"
    >
      <main class="min-w-0 space-y-5">
        <section
          v-if="activeTab === 'overview'"
          class="overflow-hidden rounded-[22px] border border-ink/10 bg-surface shadow-[0_16px_45px_-34px_rgba(0,0,0,0.55)]"
        >
          <header class="flex items-center justify-between gap-4 border-b border-ink/10 px-5 py-4 sm:px-6">
            <div class="flex min-w-0 items-center gap-3">
              <span class="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-jade-light text-jade">
                <AppIcon name="database" class="h-4 w-4" />
              </span>
              <div class="min-w-0">
                <h2 class="truncate font-display text-lg font-bold tracking-[-0.02em]">
                  数据库说明
                </h2>
                <p class="mt-0.5 truncate text-xs text-ink-soft">{{ readmeFileName }}</p>
              </div>
            </div>
            <span class="rounded-full bg-paper px-2.5 py-1 font-mono text-xs text-ink-soft">
              MARKDOWN
            </span>
          </header>

          <div v-if="readmeLoading" class="space-y-3 px-5 py-8 sm:px-7">
            <div class="h-8 w-2/3 animate-pulse rounded-lg bg-ink/5" />
            <div class="h-3 w-full animate-pulse rounded bg-ink/5" />
            <div class="h-3 w-11/12 animate-pulse rounded bg-ink/5" />
            <div class="h-3 w-4/5 animate-pulse rounded bg-ink/5" />
          </div>

          <div v-else-if="readmeError" class="px-5 py-8 sm:px-7">
            <div
              class="flex items-start gap-3 rounded-2xl border border-black/10 bg-black/[0.04] px-4 py-4 text-sm text-ink-soft"
            >
              <AppIcon name="alert" class="mt-0.5 h-4 w-4 shrink-0" />
              <div>
                <p class="font-semibold">README 暂时无法展示</p>
                <p class="mt-1 leading-5">{{ readmeError }}</p>
              </div>
            </div>
          </div>

          <div
            v-else-if="readmeDocument.body.trim()"
            class="px-5 py-6 sm:px-7 sm:py-8"
          >
            <MarkdownReader
              :source="readmeDocument.body"
              :model-id="details.id"
              resource-type="database"
            />
          </div>

          <div v-else class="flex flex-col items-center px-6 py-14 text-center">
            <span class="grid h-12 w-12 place-items-center rounded-2xl bg-paper text-ink-soft">
              <AppIcon name="database" class="h-5 w-5" />
            </span>
            <h3 class="mt-4 font-display text-lg font-bold">暂无数据库说明</h3>
            <p class="mt-1.5 max-w-md text-sm leading-6 text-ink-soft">
              在数据库目录根路径放入 README.md 后重新上传，即可在这里展示备份说明、版本与恢复方法。
            </p>
          </div>
        </section>

        <section v-else class="overflow-hidden rounded-[22px] border border-ink/10 bg-surface">
          <div class="flex flex-col gap-3 border-b border-ink/10 px-5 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
            <div>
              <h2 class="font-display text-lg font-bold tracking-[-0.02em]">文件和备份</h2>
              <p class="mt-1 text-sm text-ink-soft">数据库仓库内文件与相对路径</p>
            </div>
            <button
              type="button"
              class="inline-flex items-center gap-2 self-start rounded-lg border border-ink/10 bg-black/[0.03] px-3 py-2 font-mono text-sm text-ink-soft transition hover:border-ink/20 hover:text-ink sm:self-auto"
              :title="`s3://${details.bucket}/${details.prefix}/`"
              @click="copyS3Path"
            >
              <AppIcon
                :name="copiedTarget === 's3-path' ? 'check' : 'copy'"
                class="h-3.5 w-3.5"
              />
              {{ copiedTarget === 's3-path' ? '已复制 S3 路径' : '复制 S3 路径' }}
            </button>
          </div>

          <div class="overflow-hidden">
            <div
              class="hidden grid-cols-[minmax(0,1fr)_110px_170px_24px] gap-3 border-b border-ink/8 bg-black/[0.03] px-5 py-2.5 text-xs font-semibold uppercase tracking-[0.08em] text-ink-soft sm:grid sm:px-6"
            >
              <span>文件相对路径</span>
              <span>大小</span>
              <span>类型</span>
              <span />
            </div>

            <div class="max-h-[520px] divide-y divide-ink/8 overflow-y-auto">
              <button
                v-for="file in details.files"
                :key="file.relative_path"
                type="button"
                class="group grid w-full grid-cols-[minmax(0,1fr)_auto_24px] items-center gap-3 px-5 py-3.5 text-left transition hover:bg-black/[0.03] sm:grid-cols-[minmax(0,1fr)_110px_170px_24px] sm:px-6"
                :title="`以只读方式打开 ${file.relative_path}`"
                @click="openFilePreview(file)"
              >
                <div class="flex min-w-0 items-center gap-3">
                  <span class="grid h-8 w-8 shrink-0 place-items-center rounded-xl bg-paper text-ink-soft">
                    <AppIcon name="file" class="h-3.5 w-3.5" />
                  </span>
                  <p
                    class="truncate font-mono text-sm font-semibold text-ink transition group-hover:text-jade"
                  >
                    {{ file.relative_path }}
                  </p>
                </div>

                <span class="text-sm font-semibold text-ink">
                  {{ formatBytes(file.size_bytes) }}
                </span>

                <span class="hidden truncate font-mono text-xs text-ink-soft sm:block">
                  {{ file.content_type || 'application/octet-stream' }}
                </span>

                <AppIcon
                  name="arrowRight"
                  class="h-3.5 w-3.5 text-ink-soft transition group-hover:text-jade"
                />
              </button>
            </div>

            <div
              v-if="!details.files.length"
              class="px-5 py-12 text-center text-sm text-ink-soft"
            >
              该数据库没有登记文件。
            </div>
          </div>
        </section>
      </main>

      <aside class="space-y-5 xl:sticky xl:top-[92px]">
        <section class="rounded-[22px] border border-ink/10 bg-surface p-5">
          <div class="flex items-center justify-between gap-3">
            <h2 class="font-display text-lg font-bold tracking-[-0.02em]">数据库信息</h2>
            <span
              class="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1.5 text-xs font-bold"
              :class="statusClass(details.status)"
            >
              <span class="h-1.5 w-1.5 rounded-full" :class="statusDotClass(details.status)" />
              {{ statusLabel(details.status) }}
            </span>
          </div>

          <dl class="mt-5 divide-y divide-ink/8">
            <div
              v-for="item in databaseMetadata"
              :key="item.key"
              class="grid grid-cols-[88px_minmax(0,1fr)] gap-3 py-2.5"
            >
              <dt class="text-xs font-medium text-ink-soft">{{ item.label }}</dt>
              <dd class="break-all text-right text-sm font-semibold text-ink">
                {{ item.value }}
              </dd>
            </div>
          </dl>

          <div class="mt-3 border-t border-ink/8 pt-3">
            <p class="text-xs font-bold uppercase tracking-[0.12em] text-ink-soft">
              S3 路径
            </p>
            <p class="mt-1.5 break-all font-mono text-xs leading-5 text-ink-soft">
              s3://{{ details.bucket }}/{{ details.prefix }}/
            </p>
          </div>

          <p v-if="details.error" class="mt-3 rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700">
            {{ details.error }}
          </p>
        </section>

        <section
          v-if="readmeMetadata.length"
          class="rounded-[22px] border border-ink/10 bg-surface p-5"
        >
          <div>
            <h2 class="font-display text-lg font-bold tracking-[-0.02em]">备份元信息</h2>
            <p class="mt-1 text-sm text-ink-soft">来自 README 元数据</p>
          </div>

          <dl class="mt-5 divide-y divide-ink/8">
            <div
              v-for="item in readmeMetadata"
              :key="item.key"
              class="grid grid-cols-[88px_minmax(0,1fr)] gap-3 py-2.5"
            >
              <dt class="text-xs font-medium text-ink-soft">{{ item.label }}</dt>
              <dd class="break-words text-right text-sm font-semibold leading-5 text-ink">
                {{ item.value }}
              </dd>
            </div>
          </dl>
        </section>
      </aside>
    </div>

    <Teleport to="body">
      <Transition
        enter-active-class="transition duration-200"
        enter-from-class="opacity-0"
        enter-to-class="opacity-100"
        leave-active-class="transition duration-150"
        leave-from-class="opacity-100"
        leave-to-class="opacity-0"
      >
        <div
          v-if="previewFile"
          class="fixed inset-0 z-[75] flex items-center justify-center overflow-y-auto bg-black/70 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-labelledby="database-file-preview-title"
          @click.self="closeFilePreview"
        >
          <section
            class="my-auto flex max-h-[88vh] w-full max-w-5xl flex-col overflow-hidden rounded-[24px] border border-black/15 bg-surface shadow-2xl"
          >
            <header
              class="flex shrink-0 items-start justify-between gap-4 border-b border-ink/10 px-5 py-4 sm:px-6"
            >
              <div class="min-w-0">
                <p class="text-xs font-bold uppercase tracking-[0.12em] text-jade">
                  只读文件预览
                </p>
                <h2
                  id="database-file-preview-title"
                  class="mt-1 truncate font-mono text-sm font-bold text-ink"
                  :title="previewFile.relative_path"
                >
                  {{ previewFile.relative_path }}
                </h2>
                <p class="mt-1 text-xs text-ink-soft">
                  {{ formatBytes(previewFile.size_bytes) }} ·
                  {{ previewFile.content_type || 'application/octet-stream' }}
                </p>
              </div>
              <button
                type="button"
                class="grid h-9 w-9 shrink-0 place-items-center rounded-xl text-ink-soft transition hover:bg-paper hover:text-ink"
                aria-label="关闭文件预览"
                @click="closeFilePreview"
              >
                <AppIcon name="close" class="h-4 w-4" />
              </button>
            </header>

            <div class="min-h-0 flex-1 overflow-auto bg-black/[0.03] p-5 sm:p-6">
              <div v-if="previewLoading" class="space-y-3 rounded-xl border border-ink/10 bg-surface p-5">
                <div class="h-4 w-2/5 animate-pulse rounded bg-ink/5" />
                <div class="h-3 w-full animate-pulse rounded bg-ink/5" />
                <div class="h-3 w-11/12 animate-pulse rounded bg-ink/5" />
                <div class="h-3 w-4/5 animate-pulse rounded bg-ink/5" />
              </div>

              <div
                v-else-if="previewError"
                class="flex items-start gap-3 rounded-xl border border-red-200 bg-red-50 px-4 py-4 text-sm text-red-700"
              >
                <AppIcon name="alert" class="mt-0.5 h-4 w-4 shrink-0" />
                <p class="leading-5">{{ previewError }}</p>
              </div>

              <div
                v-else-if="previewKind === 'image' && details"
                class="flex min-h-[300px] items-center justify-center rounded-xl border border-ink/10 bg-surface p-4"
              >
                <img
                  :src="databaseFileUrl(details.id, previewFile.relative_path)"
                  :alt="previewFile.relative_path"
                  class="max-h-[70vh] max-w-full object-contain"
                />
              </div>

              <iframe
                v-else-if="previewKind === 'pdf' && details"
                :src="databaseFileUrl(details.id, previewFile.relative_path)"
                :title="previewFile.relative_path"
                class="h-[72vh] min-h-[480px] w-full rounded-xl border border-ink/10 bg-surface"
              />

              <div
                v-else-if="previewKind === 'markdown' && details"
                class="rounded-xl border border-ink/10 bg-surface px-5 py-6 sm:px-7"
              >
                <MarkdownReader
                  :source="previewText"
                  :model-id="details.id"
                  resource-type="database"
                />
              </div>

              <pre
                v-else-if="previewKind === 'json' || previewKind === 'text'"
                class="min-h-[240px] overflow-auto rounded-xl border border-ink/10 bg-surface p-4 text-left font-mono text-sm leading-6 text-ink"
              ><code class="block whitespace-pre-wrap break-words text-left">{{ previewText }}</code></pre>

              <div
                v-else
                class="flex flex-col items-center rounded-xl border border-ink/10 bg-surface px-6 py-14 text-center"
              >
                <span class="grid h-12 w-12 place-items-center rounded-2xl bg-paper text-ink-soft">
                  <AppIcon name="database" class="h-5 w-5" />
                </span>
                <h3 class="mt-4 font-display text-lg font-bold text-ink">
                  此文件无法在浏览器中阅读
                </h3>
                <p class="mt-1.5 max-w-md text-sm leading-6 text-ink-soft">
                  这是二进制数据库备份或压缩文件，请使用 yunzhai CLI 下载到本地。
                </p>
              </div>
            </div>
          </section>
        </div>
      </Transition>
    </Teleport>

    <Teleport to="body">
      <Transition
        enter-active-class="transition duration-200"
        enter-from-class="opacity-0"
        enter-to-class="opacity-100"
        leave-active-class="transition duration-150"
        leave-from-class="opacity-100"
        leave-to-class="opacity-0"
      >
        <div
          v-if="deleteDialogOpen && details"
          class="fixed inset-0 z-[80] flex items-center justify-center overflow-y-auto bg-black/70 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-labelledby="delete-database-title"
          @click.self="closeDeleteDialog"
        >
          <section class="my-auto w-full max-w-lg rounded-[24px] border border-black/15 bg-surface p-5 shadow-2xl sm:p-6">
            <div class="flex items-start justify-between gap-4">
              <div class="flex min-w-0 items-center gap-3">
                <span class="grid h-11 w-11 shrink-0 place-items-center rounded-2xl bg-red-50 text-red-700">
                  <AppIcon name="alert" class="h-5 w-5" />
                </span>
                <div class="min-w-0">
                  <h2 id="delete-database-title" class="font-display text-xl font-bold text-ink">
                    删除数据库
                  </h2>
                  <p class="mt-1 text-xs text-ink-soft">不可恢复操作</p>
                </div>
              </div>
              <button
                type="button"
                class="grid h-9 w-9 shrink-0 place-items-center rounded-xl text-ink-soft transition hover:bg-paper hover:text-ink disabled:opacity-40"
                :disabled="deleting"
                aria-label="关闭删除确认"
                @click="closeDeleteDialog"
              >
                <AppIcon name="close" class="h-4 w-4" />
              </button>
            </div>

            <div class="mt-5 rounded-2xl border border-red-200 bg-red-50 p-4">
              <p class="text-sm font-semibold text-red-700">
                将永久删除这个数据库仓库及其 RustFS 文件
              </p>
              <p class="mt-2 break-all font-mono text-sm font-semibold text-ink">
                {{ repoId }}
              </p>
              <p class="mt-2 text-sm leading-6 text-ink-soft">
                MongoDB 元数据、{{ details.file_count }} 条文件记录以及约
                {{ formatBytes(details.size_bytes) }} 的 RustFS 对象都会被清理，无法撤销。
              </p>
            </div>

            <div class="mt-5 flex items-center justify-between gap-3 rounded-xl bg-paper px-3.5 py-3">
              <div>
                <p class="text-sm font-semibold text-ink">安全等待</p>
                <p class="mt-0.5 text-xs text-ink-soft">
                  {{
                    deleteCountdown > 0
                      ? `请等待 ${deleteCountdown} 秒后再确认`
                      : '等待已完成，请完成二次确认'
                  }}
                </p>
              </div>
              <span
                class="grid h-9 min-w-9 place-items-center rounded-full px-2 font-mono text-xs font-bold"
                :class="
                  deleteCountdown > 0
                    ? 'bg-black/[0.05] text-ink-soft'
                    : 'bg-jade-light text-jade'
                "
              >
                {{ deleteCountdown > 0 ? deleteCountdown : '✓' }}
              </span>
            </div>

            <div class="mt-5">
              <label for="database-delete-confirm-input" class="text-sm font-semibold text-ink">
                二次输入完整仓库 ID
              </label>
              <p class="mt-1 text-sm leading-6 text-ink-soft">
                请输入 <code class="rounded bg-paper px-1.5 py-0.5 font-mono text-ink">{{ repoId }}</code>
                以确认删除。
              </p>
              <input
                id="database-delete-confirm-input"
                v-model="deleteConfirmInput"
                type="text"
                autocomplete="off"
                :placeholder="repoId"
                class="mt-2 h-11 w-full rounded-xl border border-ink/12 bg-black/[0.03] px-3.5 font-mono text-sm text-ink outline-none transition placeholder:text-ink-soft focus:border-red-300 focus:ring-4 focus:ring-red-100"
              />
            </div>

            <p
              v-if="deleteError"
              class="mt-3 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700"
            >
              {{ deleteError }}
            </p>

            <div class="mt-5 flex items-center justify-end gap-2">
              <button
                type="button"
                class="h-10 rounded-xl border border-ink/10 bg-surface px-4 text-sm font-semibold text-ink transition hover:border-ink/20"
                :disabled="deleting"
                @click="closeDeleteDialog"
              >
                取消
              </button>
              <button
                type="button"
                class="h-10 rounded-xl bg-seal px-4 text-sm font-semibold text-white transition hover:bg-red-800 disabled:cursor-not-allowed disabled:opacity-45"
                :disabled="!canConfirmDelete"
                @click="confirmDelete"
              >
                {{ deleting ? '删除中...' : '永久删除' }}
              </button>
            </div>
          </section>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>
