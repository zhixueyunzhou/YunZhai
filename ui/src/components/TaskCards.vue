<script setup lang="ts">
import type { ModelStatus, RepositoryKind } from '@/types/yunzhai'
import { formatBytes, formatTime, statusClass, statusLabel } from '@/utils/format'

import AppIcon from './AppIcon.vue'

interface TaskRecord {
  id: string
  name: string
  status: ModelStatus
  file_count: number
  size_bytes: number
  error: string | null
  created_at: string
  kind?: RepositoryKind
}

defineProps<{
  items: TaskRecord[]
}>()

function taskDetail(model: TaskRecord): string {
  if (model.status === 'failed') return model.error || 'CLI 上传未完成'
  if (model.status === 'uploading') {
    return `CLI 正在上传或任务已中断 · ${model.file_count} 个文件 · ${formatBytes(model.size_bytes)}`
  }
  return `CLI 上传完成 · ${model.file_count} 个文件 · ${formatBytes(model.size_bytes)}`
}
</script>

<template>
  <div class="grid gap-3 lg:grid-cols-3">
    <article
      v-for="model in items"
      :key="`task-${model.id}`"
      class="rounded-2xl border border-ink/10 bg-black/[0.03] p-4"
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
            <p class="truncate text-sm font-semibold text-ink">{{ model.name }}</p>
            <p class="mt-1 text-xs text-ink-soft">
              {{ model.kind === 'database' ? '数据仓库' : '模型仓库' }} ·
              {{ formatTime(model.created_at) }}
            </p>
          </div>
        </div>
        <span
          class="shrink-0 rounded-full px-2 py-1 text-xs font-bold"
          :class="statusClass(model.status)"
        >
          {{ statusLabel(model.status) }}
        </span>
      </div>

      <div class="mt-4 flex items-center justify-between gap-3 border-t border-ink/8 pt-3 text-xs leading-5 text-ink-soft">
        <span class="truncate">{{ taskDetail(model) }}</span>
        <span
          v-if="model.status === 'uploading'"
          class="h-1.5 w-1.5 shrink-0 animate-pulse-soft rounded-full bg-gold"
        />
      </div>
    </article>
  </div>
</template>

