<script setup lang="ts">
import { RouterLink } from 'vue-router'

import { useClipboard } from '@/composables/useClipboard'
import type { ModelRecord } from '@/types/yunzhai'
import {
  formatBytes,
  formatTime,
  monogram,
  statusClass,
  statusDotClass,
  statusLabel,
} from '@/utils/format'

import AppIcon from './AppIcon.vue'

defineProps<{
  items: ModelRecord[]
  loading?: boolean
}>()

const { copiedTarget, copy } = useClipboard()

function copyModelPrefix(model: ModelRecord) {
  void copy(
    `s3://${model.bucket}/${model.prefix}/`,
    `model-${model.id}`,
    '模型 S3 路径已复制',
  )
}
</script>

<template>
  <div v-if="loading" class="flex items-center justify-center gap-2 px-6 py-16 text-xs text-ink-soft">
    <span class="h-2 w-2 animate-pulse-soft rounded-full bg-jade" />
    正在读取模型仓库...
  </div>

  <div v-else-if="items.length">
    <div
      class="hidden grid-cols-[minmax(0,2fr)_74px_94px_94px_112px] gap-3 border-b border-ink/8 bg-black/[0.03] px-6 py-2.5 text-[10px] font-semibold uppercase tracking-[0.1em] text-ink-soft/70 sm:grid"
    >
      <span>模型</span>
      <span>文件</span>
      <span>大小</span>
      <span>状态</span>
      <span class="text-right">操作</span>
    </div>

    <div class="divide-y divide-ink/8">
      <article
        v-for="model in items"
        :key="model.id"
        class="group grid grid-cols-[minmax(0,1fr)_auto] items-center gap-4 px-5 py-4 transition hover:bg-black/[0.03] sm:grid-cols-[minmax(0,2fr)_74px_94px_94px_112px] sm:px-6"
      >
        <div class="flex min-w-0 items-center gap-3.5">
          <span
            class="grid h-11 w-11 shrink-0 place-items-center rounded-[14px] border border-jade/20 bg-jade-light font-display text-base font-bold text-jade"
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
            <span class="h-1.5 w-1.5 rounded-full" :class="statusDotClass(model.status)" />
            {{ statusLabel(model.status) }}
          </span>
        </span>

        <div class="flex items-center justify-end gap-1.5">
          <RouterLink
            :to="{ name: 'model-detail', params: { modelId: model.id } }"
            class="inline-flex items-center gap-1.5 rounded-lg bg-elevated px-2.5 py-2 text-[10px] font-bold text-white transition hover:bg-jade-dark"
          >
            <AppIcon name="terminal" class="h-3.5 w-3.5" />
            命令
          </RouterLink>
          <button
            type="button"
            class="grid h-8 w-8 place-items-center rounded-lg border border-ink/12 bg-surface text-ink transition hover:border-ink/25 hover:bg-paper"
            :title="`s3://${model.bucket}/${model.prefix}/`"
            aria-label="复制模型 S3 路径"
            @click="copyModelPrefix(model)"
          >
            <AppIcon
              :name="copiedTarget === `model-${model.id}` ? 'check' : 'copy'"
              class="h-3.5 w-3.5"
            />
          </button>
        </div>
      </article>
    </div>
  </div>

  <slot v-else name="empty">
    <div class="flex flex-col items-center px-6 py-14 text-center">
      <span class="grid h-12 w-12 place-items-center rounded-2xl bg-paper text-ink-soft">
        <AppIcon name="cube" class="h-5 w-5" />
      </span>
      <h3 class="mt-4 font-display text-lg font-bold">还没有上传模型</h3>
      <p class="mt-1.5 text-xs text-ink-soft">选择包含模型文件的本地文件夹即可开始。</p>
    </div>
  </slot>
</template>

