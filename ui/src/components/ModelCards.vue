<script setup lang="ts">
import { RouterLink } from 'vue-router'

import type { ModelRecord } from '@/types/yunzhai'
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
  items: ModelRecord[]
  loading?: boolean
}>()
</script>

<template>
  <div
    v-if="loading"
    class="grid gap-4 p-5 sm:grid-cols-2 sm:p-6 2xl:grid-cols-3"
    aria-label="正在加载模型仓库"
  >
    <div
      v-for="index in 6"
      :key="index"
      class="min-h-[238px] animate-pulse rounded-[20px] border border-ink/8 bg-[#fbfbf8] p-5"
    >
      <div class="flex items-center justify-between">
        <span class="h-12 w-12 rounded-2xl bg-ink/5" />
        <span class="h-6 w-16 rounded-full bg-ink/5" />
      </div>
      <span class="mt-5 block h-3 w-20 rounded bg-ink/5" />
      <span class="mt-2 block h-5 w-2/3 rounded bg-ink/5" />
      <span class="mt-8 block h-12 w-full rounded-xl bg-ink/5" />
    </div>
  </div>

  <div
    v-else-if="items.length"
    class="grid gap-4 p-5 sm:grid-cols-2 sm:p-6 2xl:grid-cols-3"
  >
    <RouterLink
      v-for="model in items"
      :key="model.id"
      :to="{ name: 'model-detail', params: { modelId: model.id } }"
      class="group relative flex min-h-[238px] flex-col overflow-hidden rounded-[20px] border border-ink/10 bg-white p-5 shadow-[0_16px_38px_-34px_rgba(23,35,29,0.42)] transition duration-200 hover:-translate-y-1 hover:border-jade/35 hover:shadow-[0_24px_48px_-32px_rgba(23,35,29,0.38)]"
      :aria-label="`打开仓库 ${model.name}`"
    >
      <span
        class="absolute inset-x-0 top-0 h-1 transition-colors"
        :class="
          model.status === 'ready'
            ? 'bg-jade'
            : model.status === 'failed'
              ? 'bg-seal'
              : 'bg-[#b89a3d]'
        "
      />

      <div class="flex items-start justify-between gap-3">
        <span
          class="grid h-12 w-12 shrink-0 place-items-center rounded-2xl border border-[#d7e4db] bg-[#e8f0eb] font-display text-lg font-bold text-jade transition group-hover:scale-105"
        >
          {{ monogram(model.name) }}
        </span>
        <span
          class="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1.5 text-[10px] font-bold"
          :class="statusClass(model.status)"
        >
          <span class="h-1.5 w-1.5 rounded-full" :class="statusDotClass(model.status)" />
          {{ statusLabel(model.status) }}
        </span>
      </div>

      <div class="mt-5 min-w-0">
        <p class="text-[9px] font-bold uppercase tracking-[0.14em] text-ink-soft/55">
          仓库 ID
        </p>
        <h3
          class="mt-1 flex min-w-0 items-baseline font-display text-xl font-bold tracking-[-0.02em] text-ink"
          :title="model.name"
        >
          <span
            v-if="repoNameParts(model.name).namespace"
            class="shrink-0 font-mono text-sm font-semibold tracking-[-0.04em] text-ink-soft/55"
          >
            {{ repoNameParts(model.name).namespace }}/
          </span>
          <span class="truncate">{{ repoNameParts(model.name).repository }}</span>
        </h3>
        <p
          v-if="model.status === 'failed' && model.error"
          class="mt-2 line-clamp-2 text-[10px] leading-4 text-[#a84e3a]"
        >
          {{ model.error }}
        </p>
        <p v-else class="mt-2 truncate text-[10px] text-ink-soft">
          来源文件夹 · {{ model.source_folder }}
        </p>
      </div>

      <div class="mt-auto grid grid-cols-3 gap-2 border-t border-ink/8 pt-4">
        <div>
          <p class="text-[9px] font-semibold uppercase tracking-[0.12em] text-ink-soft/60">
            文件
          </p>
          <p class="mt-1 text-[11px] font-semibold text-ink">{{ model.file_count }}</p>
        </div>
        <div>
          <p class="text-[9px] font-semibold uppercase tracking-[0.12em] text-ink-soft/60">
            大小
          </p>
          <p class="mt-1 text-[11px] font-semibold text-ink">
            {{ formatBytes(model.size_bytes) }}
          </p>
        </div>
        <div class="min-w-0">
          <p class="text-[9px] font-semibold uppercase tracking-[0.12em] text-ink-soft/60">
            更新
          </p>
          <p class="mt-1 truncate text-[11px] font-semibold text-ink">
            {{ formatTime(model.updated_at) }}
          </p>
        </div>
      </div>

      <div class="mt-4 flex items-center justify-between text-[10px] font-semibold text-jade">
        <span class="inline-flex items-center gap-1.5">
          <AppIcon name="cube" class="h-3.5 w-3.5" />
          查看 README 与下载命令
        </span>
        <AppIcon
          name="arrowRight"
          class="h-3.5 w-3.5 transition-transform group-hover:translate-x-1"
        />
      </div>
    </RouterLink>
  </div>

  <slot v-else name="empty" />
</template>
