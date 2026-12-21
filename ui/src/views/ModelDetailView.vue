<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { errorMessage } from '@/api/client'
import {
  deleteModel,
  fetchModelDetails,
  fetchModelFileText,
  updateModelName,
} from '@/api/models'
import AppIcon from '@/components/AppIcon.vue'
import MarkdownReader from '@/components/MarkdownReader.vue'
import { useClipboard } from '@/composables/useClipboard'
import { useToast } from '@/composables/useToast'
import { useYunzhai } from '@/composables/useYunzhai'
import type { ModelDetails, ModelFile } from '@/types/yunzhai'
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
  configMetadataItems,
  extractReadmeDocument,
  frontmatterMetadataItems,
  type MetadataItem,
  type ReadmeDocument,
} from '@/utils/markdown'

const MAX_README_BYTES = 2 * 1024 * 1024
const MAX_CONFIG_BYTES = 512 * 1024
const DELETE_WAIT_SECONDS = 5

const route = useRoute()
const router = useRouter()
const { copiedTarget, copy } = useClipboard()
const { notify } = useToast()
const { publicEndpoint, refreshAll } = useYunzhai()

const details = ref<ModelDetails | null>(null)
const loading = ref(true)
const loadError = ref('')

const readmeDocument = ref<ReadmeDocument>({ body: '', metadata: {} })
const readmeFileName = ref('README.md')
const readmeLoading = ref(false)
const readmeError = ref('')

const configSource = ref('')
const editingRepoId = ref(false)
const repoIdDraft = ref('')
const renameLoading = ref(false)
const renameError = ref('')
const deleteDialogOpen = ref(false)
const deleteCountdown = ref(DELETE_WAIT_SECONDS)
const deleteConfirmInput = ref('')
const deleting = ref(false)
const deleteError = ref('')
let contentController: AbortController | null = null
let deleteTimer: ReturnType<typeof setInterval> | null = null
let requestVersion = 0

const repoParts = computed(() => repoNameParts(details.value?.name ?? ''))
const repoId = computed(() => repoParts.value.full)
const downloadCommandReady = computed(() =>
  Boolean(details.value && publicEndpoint.value),
)
const downloadCommand = computed(() => {
  if (!details.value) return ''
  if (!publicEndpoint.value) return '正在获取局域网地址...'
  return buildDownloadCommand(details.value, publicEndpoint.value)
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

const warehouseMetadata = computed<MetadataItem[]>(() => {
  const model = details.value
  if (!model) return []
  return [
    { key: 'status', label: '存储状态', value: statusLabel(model.status) },
    { key: 'files', label: '文件数量', value: `${model.file_count} 个` },
    { key: 'size', label: '模型大小', value: formatBytes(model.size_bytes) },
    { key: 'updated', label: '更新时间', value: formatDateTime(model.updated_at) },
    { key: 'created', label: '创建时间', value: formatDateTime(model.created_at) },
    { key: 'source', label: '来源文件夹', value: model.source_folder },
  ]
})

const modelCardMetadata = computed<MetadataItem[]>(() => {
  const frontmatter = frontmatterMetadataItems(readmeDocument.value.metadata)
  const config = configMetadataItems(configSource.value)
  const seen = new Set<string>()
  return [...frontmatter, ...config].filter((item) => {
    if (seen.has(item.label)) return false
    seen.add(item.label)
    return true
  })
})

function modelIdFromRoute(): string {
  const value = route.params.modelId
  if (Array.isArray(value)) return value[0] ?? ''
  return value ?? ''
}

function findRootFile(files: ModelFile[], names: string[]): ModelFile | undefined {
  const expected = new Set(names.map((name) => name.toLowerCase()))
  return files.find((file) =>
    expected.has(file.relative_path.replaceAll('\\', '/').toLowerCase()),
  )
}

function resetContent() {
  contentController?.abort()
  contentController = null
  readmeDocument.value = { body: '', metadata: {} }
  readmeFileName.value = 'README.md'
  readmeLoading.value = false
  readmeError.value = ''
  configSource.value = ''
}

async function loadModelContent(model: ModelDetails, version: number) {
  resetContent()
  const controller = new AbortController()
  contentController = controller

  const readmeFile = findRootFile(model.files, [
    'readme.md',
    'readme.markdown',
    'readme.txt',
    'readme',
  ])
  const configFile = findRootFile(model.files, ['config.json'])

  const tasks: Promise<void>[] = []

  if (readmeFile) {
    readmeFileName.value = readmeFile.relative_path
    if (readmeFile.size_bytes > MAX_README_BYTES) {
      readmeError.value = `README 超过 ${formatBytes(MAX_README_BYTES)}，已跳过在线预览。`
    } else {
      readmeLoading.value = true
      tasks.push(
        fetchModelFileText(model.id, readmeFile.relative_path, controller.signal)
          .then((source) => {
            if (version !== requestVersion || controller.signal.aborted) return
            readmeDocument.value = extractReadmeDocument(source)
          })
          .catch((error) => {
            if (controller.signal.aborted) return
            readmeError.value = errorMessage(error, '读取 README 失败')
          })
          .finally(() => {
            if (version === requestVersion) readmeLoading.value = false
          }),
      )
    }
  }

  if (configFile && configFile.size_bytes <= MAX_CONFIG_BYTES) {
    tasks.push(
      fetchModelFileText(model.id, configFile.relative_path, controller.signal)
        .then((source) => {
          if (version === requestVersion && !controller.signal.aborted) {
            configSource.value = source
          }
        })
        .catch(() => {
          // config.json missing or invalid should not block the model page.
        }),
    )
  }

  await Promise.all(tasks)
}

async function loadModel() {
  const version = ++requestVersion
  editingRepoId.value = false
  renameError.value = ''
  closeDeleteDialog()
  const modelId = modelIdFromRoute()
  if (!modelId) {
    resetContent()
    details.value = null
    loadError.value = '模型 ID 不能为空'
    loading.value = false
    return
  }

  loading.value = true
  loadError.value = ''
  try {
    const model = await fetchModelDetails(modelId)
    if (version !== requestVersion) return
    details.value = model
    loading.value = false
    await loadModelContent(model, version)
  } catch (error) {
    if (version !== requestVersion) return
    resetContent()
    details.value = null
    loadError.value = errorMessage(error, '加载模型详情失败')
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
    const updated = await updateModelName(details.value.id, repoIdDraft.value)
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
    const result = await deleteModel(
      details.value.id,
      deleteConfirmInput.value.trim(),
    )
    clearDeleteTimer()
    deleteDialogOpen.value = false
    details.value = null
    notify(`模型已删除：${result.name}（清理 ${result.deleted_objects} 个 RustFS 对象）`)
    await refreshAll()
    await router.push({ name: 'models' })
  } catch (error) {
    deleteError.value = errorMessage(error, '删除模型失败')
  } finally {
    deleting.value = false
  }
}

function copyS3Path() {
  if (!details.value) return
  void copy(
    `s3://${details.value.bucket}/${details.value.prefix}/`,
    's3-path',
    '模型 S3 路径已复制',
  )
}

function copyDownloadCommand() {
  if (!downloadCommandReady.value) return
  void copy(downloadCommand.value, 'download-command', '下载命令已复制')
}

watch(
  () => route.params.modelId,
  () => {
    void loadModel()
  },
)

onMounted(() => {
  void loadModel()
})

onBeforeUnmount(() => {
  requestVersion += 1
  contentController?.abort()
  clearDeleteTimer()
})
</script>

<template>
  <div class="space-y-5">
    <section class="flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
      <div class="min-w-0">
        <RouterLink
          :to="{ name: 'models' }"
          class="inline-flex items-center gap-1.5 text-[11px] font-semibold text-jade transition hover:text-jade-dark"
        >
          <AppIcon name="arrowRight" class="h-3.5 w-3.5 rotate-180" />
          返回模型仓库
        </RouterLink>

        <div v-if="details" class="mt-3 flex flex-wrap items-center gap-2">
          <span class="rounded-full bg-white px-2.5 py-1 text-[10px] font-semibold text-ink-soft">
            仓库 ID
          </span>
          <span
            class="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[10px] font-bold"
            :class="statusClass(details.status)"
          >
            <span class="h-1.5 w-1.5 rounded-full" :class="statusDotClass(details.status)" />
            {{ statusLabel(details.status) }}
          </span>
          <span class="text-[10px] text-ink-soft">
            {{ details.file_count }} 个文件 · {{ formatBytes(details.size_bytes) }}
          </span>
        </div>

        <h1
          class="mt-3 break-all font-display text-3xl font-bold tracking-[-0.03em] text-ink sm:text-[34px]"
        >
          <template v-if="details">
            <span
              v-if="repoParts.namespace"
              class="font-mono text-2xl font-semibold tracking-[-0.04em] text-ink-soft/55 sm:text-[28px]"
            >
              {{ repoParts.namespace }}/
            </span>
            {{ repoParts.repository }}
          </template>
          <template v-else>模型详情</template>
        </h1>
        <p class="mt-2 text-sm text-ink-soft">
          README 展示、仓库元信息与 CLI 下载命令集中在这一页。
        </p>
      </div>

      <div class="flex flex-wrap items-center gap-2.5">
        <button
          type="button"
          class="inline-flex items-center gap-2 rounded-xl border border-[#d9aaa0] bg-[#fff8f6] px-4 py-2.5 text-xs font-semibold text-[#a84e3a] transition hover:border-[#c98578] hover:bg-[#fff1ed] disabled:cursor-not-allowed disabled:opacity-50"
          :disabled="!details"
          @click="openDeleteDialog"
        >
          <AppIcon name="alert" class="h-4 w-4" />
          删除模型
        </button>
        <button
          type="button"
          class="inline-flex items-center gap-2 rounded-xl border border-ink/10 bg-white px-4 py-2.5 text-xs font-semibold text-ink transition hover:border-ink/20 hover:bg-[#fbfbf8] disabled:opacity-50"
          :disabled="!details"
          @click="startRename"
        >
          <AppIcon name="settings" class="h-4 w-4 text-ink-soft" />
          修改仓库 ID
        </button>
        <button
          type="button"
          class="inline-flex items-center gap-2 rounded-xl border border-ink/10 bg-white px-4 py-2.5 text-xs font-semibold text-ink transition hover:border-ink/20 hover:bg-[#fbfbf8] disabled:opacity-50"
          :disabled="loading"
          @click="loadModel"
        >
          <AppIcon name="refresh" class="h-4 w-4 text-ink-soft" />
          刷新信息
        </button>
        <button
          type="button"
          class="inline-flex items-center gap-2 rounded-xl bg-ink px-4 py-2.5 text-xs font-semibold text-white shadow-soft transition hover:-translate-y-0.5 hover:bg-jade-dark disabled:cursor-not-allowed disabled:opacity-50 disabled:hover:translate-y-0"
          :disabled="!details"
          @click="copyRepoId"
        >
          <AppIcon
            :name="copiedTarget === 'repo-id' ? 'check' : 'copy'"
            class="h-4 w-4"
          />
          {{ copiedTarget === 'repo-id' ? '已复制' : '复制仓库 ID' }}
        </button>
      </div>
    </section>

    <section
      v-if="editingRepoId && details"
      class="rounded-[22px] border border-jade/20 bg-white p-5 shadow-[0_16px_45px_-34px_rgba(23,35,29,0.35)]"
    >
      <form class="flex flex-col gap-4" @submit.prevent="saveRename">
        <div>
          <label for="repo-id-input" class="text-xs font-semibold text-ink">
            新的仓库 ID
          </label>
          <p class="mt-1 text-[10px] leading-5 text-ink-soft">
            使用“命名空间/仓库名”格式，例如 Qwen/Qwen3.5-0.8B。保存后右侧下载命令会立即更新。
          </p>
        </div>

        <div class="flex flex-col gap-2.5 sm:flex-row">
          <input
            id="repo-id-input"
            v-model="repoIdDraft"
            type="text"
            autocomplete="off"
            placeholder="Qwen/Qwen3.5-0.8B"
            class="h-11 min-w-0 flex-1 rounded-xl border border-ink/12 bg-[#fbfbf8] px-3.5 font-mono text-xs text-ink outline-none transition focus:border-jade/45 focus:ring-4 focus:ring-jade/10"
          />
          <div class="flex items-center gap-2">
            <button
              type="button"
              class="h-11 rounded-xl border border-ink/10 bg-white px-4 text-xs font-semibold text-ink transition hover:border-ink/20"
              :disabled="renameLoading"
              @click="cancelRename"
            >
              取消
            </button>
            <button
              type="submit"
              class="h-11 rounded-xl bg-ink px-4 text-xs font-semibold text-white transition hover:bg-jade-dark disabled:cursor-not-allowed disabled:opacity-50"
              :disabled="renameLoading || !repoIdDraft.trim()"
            >
              {{ renameLoading ? '保存中...' : '保存并更新命令' }}
            </button>
          </div>
        </div>

        <p
          v-if="renameError"
          class="rounded-xl border border-[#d9aaa0] bg-[#fff8f6] px-3.5 py-2.5 text-[11px] text-[#8f3d2e]"
        >
          {{ renameError }}
        </p>
      </form>
    </section>

    <div
      v-if="loadError"
      class="flex flex-col gap-3 rounded-2xl border border-[#d9aaa0] bg-[#fff8f6] px-4 py-3.5 text-xs text-[#8f3d2e] sm:flex-row sm:items-center sm:justify-between"
    >
      <span class="flex items-center gap-2">
        <AppIcon name="alert" class="h-4 w-4 shrink-0" />
        {{ loadError }}
      </span>
      <RouterLink
        :to="{ name: 'models' }"
        class="self-start rounded-lg border border-[#d9aaa0] bg-white px-3 py-1.5 font-semibold sm:self-auto"
      >
        返回模型仓库
      </RouterLink>
    </div>

    <section
      v-else-if="loading"
      class="flex items-center justify-center gap-2 rounded-[22px] border border-ink/10 bg-white px-6 py-20 text-xs text-ink-soft"
    >
      <span class="h-2 w-2 animate-pulse-soft rounded-full bg-jade" />
      正在读取模型信息...
    </section>

    <div
      v-else-if="details"
      class="grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_360px]"
    >
      <main class="min-w-0 space-y-5">
        <section
          class="overflow-hidden rounded-[22px] border border-ink/10 bg-white shadow-[0_16px_45px_-34px_rgba(23,35,29,0.35)]"
        >
          <header class="flex items-center justify-between gap-4 border-b border-ink/10 px-5 py-4 sm:px-6">
            <div class="flex min-w-0 items-center gap-3">
              <span class="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-jade-light text-jade">
                <AppIcon name="cube" class="h-4 w-4" />
              </span>
              <div class="min-w-0">
                <h2 class="truncate font-display text-lg font-bold tracking-[-0.02em]">
                  {{ readmeFileName }}
                </h2>
                <p class="mt-0.5 text-[10px] text-ink-soft">仓库说明文档</p>
              </div>
            </div>
            <span class="rounded-full bg-paper px-2.5 py-1 font-mono text-[9px] text-ink-soft">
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
              class="flex items-start gap-3 rounded-2xl border border-[#e3c9a2] bg-[#fffaf1] px-4 py-4 text-xs text-[#7d5b21]"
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
            />
          </div>

          <div v-else class="flex flex-col items-center px-6 py-14 text-center">
            <span class="grid h-12 w-12 place-items-center rounded-2xl bg-paper text-ink-soft">
              <AppIcon name="folder" class="h-5 w-5" />
            </span>
            <h3 class="mt-4 font-display text-lg font-bold">这个仓库暂时没有 README</h3>
            <p class="mt-1.5 max-w-md text-xs leading-5 text-ink-soft">
              在模型目录根路径放入 README.md 后重新上传，即可在这里直接预览 Markdown 内容。
            </p>
          </div>
        </section>

        <section class="overflow-hidden rounded-[22px] border border-ink/10 bg-white">
          <div class="flex flex-col gap-3 border-b border-ink/10 px-5 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
            <div>
              <h2 class="font-display text-xl font-bold tracking-[-0.02em]">模型文件</h2>
              <p class="mt-1 text-xs text-ink-soft">CLI 会按以下相对路径写入下载目录</p>
            </div>
            <button
              type="button"
              class="inline-flex items-center gap-2 self-start rounded-lg border border-ink/10 bg-[#fbfbf8] px-3 py-2 font-mono text-[10px] text-ink-soft transition hover:border-ink/20 hover:text-ink sm:self-auto"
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
              class="hidden grid-cols-[minmax(0,1fr)_110px_170px] gap-3 border-b border-ink/8 bg-[#fbfbf8] px-5 py-2.5 text-[10px] font-semibold uppercase tracking-[0.1em] text-ink-soft/70 sm:grid sm:px-6"
            >
              <span>文件相对路径</span>
              <span>大小</span>
              <span>类型</span>
            </div>

            <div class="max-h-[520px] divide-y divide-ink/8 overflow-y-auto">
              <article
                v-for="file in details.files"
                :key="file.relative_path"
                class="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-3 px-5 py-3.5 sm:grid-cols-[minmax(0,1fr)_110px_170px] sm:px-6"
              >
                <div class="flex min-w-0 items-center gap-3">
                  <span class="grid h-8 w-8 shrink-0 place-items-center rounded-xl bg-paper text-ink-soft">
                    <AppIcon name="folder" class="h-3.5 w-3.5" />
                  </span>
                  <p
                    class="truncate font-mono text-[11px] font-semibold text-ink"
                    :title="file.relative_path"
                  >
                    {{ file.relative_path }}
                  </p>
                </div>

                <span class="text-[11px] font-semibold text-ink">
                  {{ formatBytes(file.size_bytes) }}
                </span>

                <span class="hidden truncate font-mono text-[10px] text-ink-soft sm:block">
                  {{ file.content_type || 'application/octet-stream' }}
                </span>
              </article>
            </div>

            <div
              v-if="!details.files.length"
              class="px-5 py-12 text-center text-xs text-ink-soft"
            >
              该模型没有登记可下载的文件。
            </div>
          </div>
        </section>
      </main>

      <aside class="space-y-5 xl:sticky xl:top-[92px]">
        <section class="overflow-hidden rounded-[22px] bg-[#15251f] p-5 text-white shadow-card">
          <div class="flex items-start justify-between gap-4">
            <div class="min-w-0">
              <div
                class="flex items-center gap-2 text-[10px] font-bold uppercase tracking-[0.16em] text-[#90c7b3]"
              >
                <AppIcon name="terminal" class="h-3.5 w-3.5" />
                CLI Download
              </div>
              <h2 class="mt-2 font-display text-lg font-bold">下载模型</h2>
            </div>
            <button
              type="button"
              class="shrink-0 rounded-lg border border-white/10 px-3 py-2 text-[10px] font-semibold text-white/70 transition hover:bg-white/5 hover:text-white disabled:cursor-not-allowed disabled:opacity-40"
              :disabled="!downloadCommandReady"
              @click="copyDownloadCommand"
            >
              {{ copiedTarget === 'download-command' ? '已复制' : '复制命令' }}
            </button>
          </div>

          <div class="mt-4 rounded-xl border border-white/10 bg-white/5 px-3.5 py-3">
            <p class="text-[9px] font-bold uppercase tracking-[0.14em] text-white/40">
              仓库 ID
            </p>
            <p class="mt-1 break-all font-mono text-[11px] font-semibold text-white/90">
              {{ repoId }}
            </p>
          </div>

          <div
            class="mt-3 overflow-x-auto rounded-xl border border-white/10 bg-[#0c1813] p-3.5 font-mono text-[11px] leading-6 text-white/85"
          >
            <code class="whitespace-pre-wrap break-all">{{ downloadCommand }}</code>
          </div>
          <p class="mt-3 text-[10px] leading-5 text-white/45">
            命令直接使用唯一的仓库 ID，不再传内部随机 ID。下载中断后再次执行同一命令会从
            .part 文件继续传输。
          </p>
        </section>

        <section class="rounded-[22px] border border-ink/10 bg-white p-5">
          <div class="flex items-center justify-between gap-3">
            <div>
              <h2 class="font-display text-lg font-bold tracking-[-0.02em]">仓库元信息</h2>
              <p class="mt-1 text-[10px] text-ink-soft">由云斋服务实时读取</p>
            </div>
            <span
              class="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1.5 text-[10px] font-bold"
              :class="statusClass(details.status)"
            >
              <span class="h-1.5 w-1.5 rounded-full" :class="statusDotClass(details.status)" />
              {{ statusLabel(details.status) }}
            </span>
          </div>

          <dl class="mt-5 divide-y divide-ink/8">
            <div
              v-for="item in warehouseMetadata"
              :key="item.key"
              class="grid grid-cols-[88px_minmax(0,1fr)] gap-3 py-2.5"
            >
              <dt class="text-[10px] font-medium text-ink-soft">{{ item.label }}</dt>
              <dd class="break-all text-right text-[11px] font-semibold text-ink">
                {{ item.value }}
              </dd>
            </div>
          </dl>

          <div class="mt-3 border-t border-ink/8 pt-3">
            <p class="text-[9px] font-bold uppercase tracking-[0.14em] text-ink-soft/60">
              S3 路径
            </p>
            <p class="mt-1.5 break-all font-mono text-[10px] leading-5 text-ink-soft">
              s3://{{ details.bucket }}/{{ details.prefix }}/
            </p>
          </div>

          <p v-if="details.error" class="mt-3 rounded-xl bg-[#fff8f6] px-3 py-2 text-[10px] text-[#a84e3a]">
            {{ details.error }}
          </p>
        </section>

        <section
          v-if="modelCardMetadata.length"
          class="rounded-[22px] border border-ink/10 bg-white p-5"
        >
          <div>
            <h2 class="font-display text-lg font-bold tracking-[-0.02em]">模型卡片元信息</h2>
            <p class="mt-1 text-[10px] text-ink-soft">来自 README 元数据与 config.json</p>
          </div>

          <dl class="mt-5 divide-y divide-ink/8">
            <div
              v-for="item in modelCardMetadata"
              :key="item.key"
              class="grid grid-cols-[88px_minmax(0,1fr)] gap-3 py-2.5"
            >
              <dt class="text-[10px] font-medium text-ink-soft">{{ item.label }}</dt>
              <dd class="break-words text-right text-[11px] font-semibold leading-5 text-ink">
                {{ item.value }}
              </dd>
            </div>
          </dl>
        </section>

        <section class="rounded-[22px] border border-ink/10 bg-[#fbfbf8] p-4">
          <div class="flex items-start gap-3">
            <span class="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-white text-jade">
              <AppIcon name="shield" class="h-4 w-4" />
            </span>
            <div>
              <p class="text-[11px] font-semibold text-ink">当前更新时间</p>
              <p class="mt-1 text-[10px] text-ink-soft">{{ formatTime(details.updated_at) }}</p>
            </div>
          </div>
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
          v-if="deleteDialogOpen && details"
          class="fixed inset-0 z-[80] flex items-center justify-center overflow-y-auto bg-ink/45 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-labelledby="delete-model-title"
          @click.self="closeDeleteDialog"
        >
          <section class="my-auto w-full max-w-lg rounded-[24px] border border-white/20 bg-white p-5 shadow-2xl sm:p-6">
            <div class="flex items-start justify-between gap-4">
              <div class="flex min-w-0 items-center gap-3">
                <span class="grid h-11 w-11 shrink-0 place-items-center rounded-2xl bg-[#f5e3df] text-[#a84e3a]">
                  <AppIcon name="alert" class="h-5 w-5" />
                </span>
                <div class="min-w-0">
                  <h2 id="delete-model-title" class="font-display text-xl font-bold text-ink">
                    删除模型
                  </h2>
                  <p class="mt-1 text-[10px] text-ink-soft">不可恢复操作</p>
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

            <div class="mt-5 rounded-2xl border border-[#e5c5bd] bg-[#fff8f6] p-4">
              <p class="text-xs font-semibold text-[#8f3d2e]">
                将永久删除这个模型及其 RustFS 文件
              </p>
              <p class="mt-2 break-all font-mono text-[11px] font-semibold text-ink">
                {{ repoId }}
              </p>
              <p class="mt-2 text-[10px] leading-5 text-ink-soft">
                MongoDB 元数据、{{ details.file_count }} 条文件记录以及约
                {{ formatBytes(details.size_bytes) }} 的 RustFS 对象都会被清理，无法撤销。
              </p>
            </div>

            <div class="mt-5 flex items-center justify-between gap-3 rounded-xl bg-paper px-3.5 py-3">
              <div>
                <p class="text-[11px] font-semibold text-ink">安全等待</p>
                <p class="mt-0.5 text-[10px] text-ink-soft">
                  {{
                    deleteCountdown > 0
                      ? `请等待 ${deleteCountdown} 秒后再确认`
                      : '等待已完成，请完成二次确认'
                  }}
                </p>
              </div>
              <span
                class="grid h-9 min-w-9 place-items-center rounded-full px-2 font-mono text-[11px] font-bold"
                :class="
                  deleteCountdown > 0
                    ? 'bg-[#f2eddc] text-[#80652a]'
                    : 'bg-jade-light text-jade'
                "
              >
                {{ deleteCountdown > 0 ? deleteCountdown : '✓' }}
              </span>
            </div>

            <div class="mt-5">
              <label for="delete-confirm-input" class="text-xs font-semibold text-ink">
                二次输入完整仓库 ID
              </label>
              <p class="mt-1 text-[10px] leading-5 text-ink-soft">
                请输入 <code class="rounded bg-paper px-1.5 py-0.5 font-mono text-ink">{{ repoId }}</code>
                以确认删除。
              </p>
              <input
                id="delete-confirm-input"
                v-model="deleteConfirmInput"
                type="text"
                autocomplete="off"
                spellcheck="false"
                :placeholder="repoId"
                :disabled="deleting"
                class="mt-3 h-11 w-full rounded-xl border border-ink/12 bg-[#fbfbf8] px-3.5 font-mono text-xs text-ink outline-none transition placeholder:text-ink-soft/45 focus:border-[#c98578] focus:ring-4 focus:ring-[#c8563e]/10 disabled:opacity-60"
              />
              <p
                class="mt-2 text-[10px]"
                :class="deleteInputMatches ? 'text-jade' : 'text-ink-soft'"
              >
                {{ deleteInputMatches ? '仓库 ID 匹配' : '需要与上方仓库 ID 完全一致' }}
              </p>
            </div>

            <p
              v-if="deleteError"
              class="mt-4 rounded-xl border border-[#d9aaa0] bg-[#fff8f6] px-3.5 py-2.5 text-[11px] text-[#8f3d2e]"
            >
              {{ deleteError }}
            </p>

            <div class="mt-6 flex flex-col-reverse gap-2.5 sm:flex-row sm:justify-end">
              <button
                type="button"
                class="h-11 rounded-xl border border-ink/10 bg-white px-4 text-xs font-semibold text-ink transition hover:border-ink/20 disabled:opacity-50"
                :disabled="deleting"
                @click="closeDeleteDialog"
              >
                取消
              </button>
              <button
                type="button"
                class="h-11 rounded-xl bg-seal px-4 text-xs font-semibold text-white shadow-sm transition hover:bg-[#a83f2c] disabled:cursor-not-allowed disabled:opacity-45"
                :disabled="!canConfirmDelete"
                @click="confirmDelete"
              >
                {{ deleting ? '正在删除模型与 S3 文件...' : '确认永久删除' }}
              </button>
            </div>
          </section>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>
