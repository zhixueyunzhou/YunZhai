<script setup lang="ts">
import { useYunzhai } from '@/composables/useYunzhai'
import type { ModelRecord } from '@/types/yunzhai'
import { formatBytes, formatTime, statusClass, statusLabel } from '@/utils/format'

import AppIcon from './AppIcon.vue'

defineProps<{
  items: ModelRecord[]
}>()

const { uploadState, uploadPercent } = useYunzhai()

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
</script>

<template>
  <div class="grid gap-3 lg:grid-cols-3">
    <article
      v-for="model in items"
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
</template>

