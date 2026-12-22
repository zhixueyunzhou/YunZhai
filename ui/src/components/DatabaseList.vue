<script setup lang="ts">
import { RouterLink } from 'vue-router'

import type { DatabaseRecord } from '@/types/yunzhai'
import {
  formatBytes,
  formatTime,
  monogram,
  repoNameParts,
  statusClass,
  statusDotClass,
  statusLabel,
} from '@/utils/format'

import AppIcon from './AppIcon.vue'

defineProps<{
  items: DatabaseRecord[]
  loading?: boolean
}>()
</script>

<template>
  <div v-if="loading" class="grid gap-3 md:grid-cols-2" aria-label="正在加载数据仓库">
    <div
      v-for="index in 6"
      :key="index"
      class="min-h-[172px] animate-pulse rounded-2xl border border-ink/8 bg-surface p-4"
    >
      <div class="flex items-start gap-3">
        <span class="h-10 w-10 shrink-0 rounded-xl bg-ink/5" />
        <div class="min-w-0 flex-1 space-y-2">
          <span class="block h-4 w-2/3 rounded bg-ink/5" />
          <span class="block h-3 w-4/5 rounded bg-ink/5" />
        </div>
      </div>
      <div class="mt-5 h-3 w-full rounded bg-ink/5" />
      <div class="mt-8 h-3 w-1/2 rounded bg-ink/5" />
    </div>
  </div>

  <div v-else-if="items.length" class="grid gap-3 md:grid-cols-2">
    <RouterLink
      v-for="database in items"
      :key="database.id"
      :to="{ name: 'database-detail', params: { databaseId: database.id } }"
      class="group flex h-full min-h-[172px] min-w-0 flex-col rounded-2xl border border-ink/10 bg-surface p-4 transition duration-200 hover:border-jade/35 hover:shadow-[0_18px_38px_-32px_rgba(0,0,0,0.55)]"
      :aria-label="`打开数据库 ${database.name}`"
    >
      <div class="flex min-w-0 items-start gap-3.5">
        <span
          class="grid h-10 w-10 shrink-0 place-items-center rounded-xl border border-jade/20 bg-jade-light font-display text-base font-bold text-jade transition group-hover:scale-105"
        >
          {{ monogram(database.name) }}
        </span>

        <div class="min-w-0 flex-1">
          <div class="flex min-w-0 items-center gap-2">
            <h2
              class="min-w-0 flex-1 truncate text-sm font-semibold tracking-[-0.01em] text-ink"
              :title="database.name"
            >
              <span v-if="repoNameParts(database.name).namespace" class="text-ink-soft">
                {{ repoNameParts(database.name).namespace }}/
              </span>
              <span>{{ repoNameParts(database.name).repository }}</span>
            </h2>
            <span
              v-if="database.status !== 'ready'"
              class="inline-flex shrink-0 items-center gap-1 rounded-full px-2 py-1 text-xs font-bold"
              :class="statusClass(database.status)"
            >
              <span class="h-1 w-1 rounded-full" :class="statusDotClass(database.status)" />
              {{ statusLabel(database.status) }}
            </span>
          </div>

          <p
            v-if="database.status === 'failed' && database.error"
            class="mt-2 line-clamp-2 text-xs leading-5 text-red-700"
          >
            {{ database.error }}
          </p>
          <p
            v-else
            class="mt-1.5 truncate text-xs text-ink-soft"
            :title="database.source_folder"
          >
            {{ database.source_folder }}
          </p>
        </div>
      </div>

      <div class="mt-4 flex flex-wrap items-center gap-1.5">
        <span
          class="inline-flex items-center gap-1.5 rounded-md border border-ink/8 bg-black/[0.04] px-2 py-1 text-xs font-medium text-ink-soft"
        >
          <AppIcon name="database" class="h-3 w-3" />
          数据仓库
        </span>
      </div>

      <div class="mt-auto flex items-center justify-between gap-3 border-t border-ink/8 pt-3">
        <span class="min-w-0 truncate text-xs text-ink-soft">
          {{ database.file_count }} 个文件 · {{ formatBytes(database.size_bytes) }} · 更新于
          {{ formatTime(database.updated_at) }}
        </span>
        <AppIcon
          name="arrowRight"
          class="h-3.5 w-3.5 shrink-0 text-ink-soft transition group-hover:translate-x-0.5 group-hover:text-jade"
        />
      </div>
    </RouterLink>
  </div>

  <slot v-else name="empty" />
</template>
