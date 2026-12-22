<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import AppIcon from '@/components/AppIcon.vue'
import DatabaseList from '@/components/DatabaseList.vue'
import { useClipboard } from '@/composables/useClipboard'
import { useYunzhai } from '@/composables/useYunzhai'
import type { ModelStatus } from '@/types/yunzhai'
import { buildUploadCommand } from '@/utils/commands'
import { formatBytes } from '@/utils/format'

type StatusFilter = 'all' | ModelStatus

const PAGE_SIZE = 12
const statusFilters: Array<{ value: StatusFilter; label: string }> = [
  { value: 'all', label: '全部' },
  { value: 'ready', label: '已存储' },
  { value: 'uploading', label: '上传中' },
  { value: 'failed', label: '上传失败' },
]

const {
  databases,
  loading,
  databaseReadyCount,
  databaseUploadingCount,
  databaseFailedCount,
  databaseTotalBytes,
  publicEndpoint,
} = useYunzhai()
const { copiedTarget, copy } = useClipboard()

const searchQuery = ref('')
const statusFilter = ref<StatusFilter>('all')
const currentPage = ref(1)

const uploadCommandReady = computed(() => Boolean(publicEndpoint.value))
const uploadCommand = computed(() =>
  publicEndpoint.value
    ? buildUploadCommand(publicEndpoint.value, 'database')
    : '正在获取服务地址...',
)

const filteredDatabases = computed(() => {
  const query = searchQuery.value.trim().toLowerCase()
  return databases.value.filter((database) => {
    const matchesStatus =
      statusFilter.value === 'all' || database.status === statusFilter.value
    const searchable = [
      database.name,
      database.source_folder,
      database.prefix,
      database.status,
      database.id,
      database.error ?? '',
    ]
    return (
      matchesStatus &&
      (!query || searchable.join(' ').toLowerCase().includes(query))
    )
  })
})

const totalPages = computed(() =>
  Math.max(1, Math.ceil(filteredDatabases.value.length / PAGE_SIZE)),
)

const paginatedDatabases = computed(() => {
  const start = (currentPage.value - 1) * PAGE_SIZE
  return filteredDatabases.value.slice(start, start + PAGE_SIZE)
})

const pageStart = computed(() =>
  filteredDatabases.value.length ? (currentPage.value - 1) * PAGE_SIZE + 1 : 0,
)
const pageEnd = computed(() =>
  Math.min(currentPage.value * PAGE_SIZE, filteredDatabases.value.length),
)

watch([searchQuery, statusFilter], () => {
  currentPage.value = 1
})

watch(totalPages, (pages) => {
  if (currentPage.value > pages) currentPage.value = pages
})

function clearFilters() {
  searchQuery.value = ''
  statusFilter.value = 'all'
}

function copyUploadCommand() {
  if (!uploadCommandReady.value) return
  void copy(uploadCommand.value, 'database-upload-command', '上传命令已复制')
}

function goToPage(page: number) {
  currentPage.value = Math.min(Math.max(1, page), totalPages.value)
}
</script>

<template>
  <div class="space-y-5">
    <section
      class="overflow-hidden rounded-[24px] border border-ink/10 bg-surface p-5 shadow-[0_18px_50px_-42px_rgba(0,0,0,0.5)] sm:p-6"
    >
      <div class="flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
        <div class="min-w-0">
          <p class="text-xs font-bold uppercase tracking-[0.14em] text-jade">
            Data Warehouse · RustFS S3
          </p>
          <h1 class="mt-2 font-display text-2xl font-bold tracking-[-0.03em] text-ink sm:text-3xl">
            数据仓库
          </h1>
          <p class="mt-2 max-w-2xl text-sm leading-6 text-ink-soft">
            统一存放数据库备份、SQL 转储与结构化数据目录。上传和下载由
            <code class="rounded bg-paper px-1.5 py-0.5 font-mono text-xs text-ink">yunzhai</code>
            CLI 直连 RustFS 完成。
          </p>
        </div>

        <div class="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            class="inline-flex items-center gap-2 rounded-xl border border-ink/10 bg-surface px-4 py-2.5 text-sm font-semibold text-ink transition hover:border-ink/20 hover:bg-black/[0.03] disabled:cursor-not-allowed disabled:opacity-45"
            :disabled="!uploadCommandReady"
            @click="copyUploadCommand"
          >
            <AppIcon
              :name="copiedTarget === 'database-upload-command' ? 'check' : 'copy'"
              class="h-4 w-4 text-ink-soft"
            />
            {{ copiedTarget === 'database-upload-command' ? '已复制命令' : '复制上传命令' }}
          </button>
          <RouterLink
            :to="{ name: 'upload', query: { type: 'database' } }"
            class="inline-flex items-center gap-2 rounded-xl bg-elevated px-4 py-2.5 text-sm font-semibold text-white shadow-soft transition hover:-translate-y-0.5 hover:bg-jade-dark"
          >
            <AppIcon name="upload" class="h-4 w-4" />
            上传数据库
          </RouterLink>
        </div>
      </div>

      <div
        class="mt-5 overflow-x-auto rounded-xl border border-ink/8 bg-paper px-4 py-3 font-mono text-sm leading-6 text-ink"
      >
        <code class="whitespace-pre-wrap break-all">{{ uploadCommand }}</code>
      </div>

      <div class="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div class="rounded-xl bg-paper px-3.5 py-3">
          <p class="text-xs text-ink-soft">仓库总数</p>
          <p class="mt-1 font-display text-2xl font-bold text-ink">{{ databases.length }}</p>
        </div>
        <div class="rounded-xl bg-paper px-3.5 py-3">
          <p class="text-xs text-ink-soft">已存储</p>
          <p class="mt-1 font-display text-2xl font-bold text-jade">{{ databaseReadyCount }}</p>
        </div>
        <div class="rounded-xl bg-paper px-3.5 py-3">
          <p class="text-xs text-ink-soft">上传中 / 失败</p>
          <p class="mt-1 font-display text-2xl font-bold text-ochre">
            {{ databaseUploadingCount }} / {{ databaseFailedCount }}
          </p>
        </div>
        <div class="rounded-xl bg-paper px-3.5 py-3">
          <p class="text-xs text-ink-soft">占用空间</p>
          <p class="mt-1 font-display text-2xl font-bold text-ink">
            {{ formatBytes(databaseTotalBytes) }}
          </p>
        </div>
      </div>
    </section>

    <section aria-label="数据仓库列表" class="min-w-0">
      <div class="mb-3 flex flex-col gap-3 sm:flex-row sm:items-center">
        <label class="relative block min-w-0 flex-1 sm:max-w-[360px]">
          <span class="sr-only">搜索数据仓库</span>
          <AppIcon
            name="search"
            class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-soft"
          />
          <input
            v-model="searchQuery"
            type="search"
            placeholder="搜索数据库、来源文件夹或 S3 路径..."
            class="h-10 w-full rounded-xl border border-ink/10 bg-surface pl-9 pr-3 text-sm outline-none transition placeholder:text-ink-soft focus:border-jade/40 focus:ring-4 focus:ring-jade/10"
          />
        </label>

        <div class="flex flex-wrap items-center gap-1.5">
          <button
            v-for="item in statusFilters"
            :key="item.value"
            type="button"
            class="rounded-lg border px-3 py-2 text-xs font-semibold transition"
            :class="
              statusFilter === item.value
                ? 'border-jade bg-jade text-white'
                : 'border-ink/10 bg-surface text-ink-soft hover:border-jade/30 hover:text-jade'
            "
            @click="statusFilter = item.value"
          >
            {{ item.label }}
          </button>
        </div>

        <span class="text-sm text-ink-soft sm:ml-auto">
          {{ filteredDatabases.length }} / {{ databases.length }}
        </span>
      </div>

      <DatabaseList :items="paginatedDatabases" :loading="loading">
        <template #empty>
          <div
            class="flex flex-col items-center rounded-2xl border border-dashed border-ink/15 bg-surface px-6 py-16 text-center"
          >
            <span class="grid h-12 w-12 place-items-center rounded-2xl bg-paper text-ink-soft">
              <AppIcon :name="databases.length ? 'search' : 'database'" class="h-5 w-5" />
            </span>
            <template v-if="databases.length">
              <h3 class="mt-4 font-display text-lg font-bold">没有符合条件的数据库</h3>
              <p class="mt-1.5 text-sm text-ink-soft">调整搜索关键词或状态筛选后再试。</p>
              <button
                type="button"
                class="mt-4 rounded-lg bg-elevated px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-jade-dark"
                @click="clearFilters"
              >
                清除筛选
              </button>
            </template>
            <template v-else>
              <h3 class="mt-4 font-display text-lg font-bold">暂无数据仓库</h3>
              <p class="mt-1.5 max-w-md text-sm leading-6 text-ink-soft">
                运行上方命令上传数据库目录，完成后备份会显示在这里。
              </p>
              <RouterLink
                :to="{ name: 'upload', query: { type: 'database' } }"
                class="mt-4 inline-flex items-center gap-2 rounded-lg bg-elevated px-4 py-2.5 text-sm font-semibold text-white"
              >
                <AppIcon name="upload" class="h-3.5 w-3.5" />
                查看上传说明
              </RouterLink>
            </template>
          </div>
        </template>
      </DatabaseList>

      <nav
        v-if="!loading && filteredDatabases.length"
        class="mt-4 flex flex-col gap-3 border-t border-ink/10 pt-4 sm:flex-row sm:items-center sm:justify-between"
        aria-label="数据仓库分页"
      >
        <p class="text-sm text-ink-soft">
          第 {{ pageStart }}–{{ pageEnd }} 个，共 {{ filteredDatabases.length }} 个数据库
        </p>

        <div v-if="totalPages > 1" class="flex items-center gap-1.5">
          <button
            type="button"
            class="inline-flex h-9 items-center gap-1 rounded-lg border border-ink/10 bg-white px-3 text-sm font-semibold text-ink-soft transition hover:border-ink/20 hover:text-ink disabled:cursor-not-allowed disabled:opacity-45"
            :disabled="currentPage === 1"
            @click="goToPage(currentPage - 1)"
          >
            <AppIcon name="chevronRight" class="h-3.5 w-3.5 rotate-180" />
            上一页
          </button>
          <span class="px-2 text-sm font-semibold text-ink-soft">
            {{ currentPage }} / {{ totalPages }}
          </span>
          <button
            type="button"
            class="inline-flex h-9 items-center gap-1 rounded-lg border border-ink/10 bg-white px-3 text-sm font-semibold text-ink-soft transition hover:border-ink/20 hover:text-ink disabled:cursor-not-allowed disabled:opacity-45"
            :disabled="currentPage === totalPages"
            @click="goToPage(currentPage + 1)"
          >
            下一页
            <AppIcon name="chevronRight" class="h-3.5 w-3.5" />
          </button>
        </div>
      </nav>
    </section>
  </div>
</template>
