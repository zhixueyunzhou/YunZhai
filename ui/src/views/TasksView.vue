<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

import AppIcon from '@/components/AppIcon.vue'
import TaskCards from '@/components/TaskCards.vue'
import { useYunzhai } from '@/composables/useYunzhai'

const {
  models,
  databases,
  loading,
  readyCount,
  uploadingCount,
  failedCount,
  databaseReadyCount,
  databaseUploadingCount,
  databaseFailedCount,
  refreshAll,
} = useYunzhai()
const MAX_VISIBLE_TASKS = 15
const totalReadyCount = computed(() => readyCount.value + databaseReadyCount.value)
const totalUploadingCount = computed(
  () => uploadingCount.value + databaseUploadingCount.value,
)
const totalFailedCount = computed(
  () => failedCount.value + databaseFailedCount.value,
)
const allTasks = computed(() => [
  ...models.value.map((item) => ({ ...item, kind: 'model' as const })),
  ...databases.value.map((item) => ({ ...item, kind: 'database' as const })),
])
const displayedTasks = computed(() =>
  [...allTasks.value]
    .sort(
      (left, right) =>
        new Date(right.created_at).getTime() - new Date(left.created_at).getTime(),
    )
    .slice(0, MAX_VISIBLE_TASKS),
)
</script>

<template>
  <div class="space-y-5">
    <section class="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <p class="text-xs font-semibold text-jade">CLI 上传 · 写入状态</p>
        <h1 class="mt-2 font-display text-2xl font-bold tracking-[-0.03em] text-ink sm:text-3xl">
          上传任务
        </h1>
        <p class="mt-2 text-sm text-ink-soft">查看 CLI 上传到 RustFS 的结果与最近任务状态。</p>
      </div>

      <div class="flex flex-wrap items-center gap-2.5">
        <button
          type="button"
          class="inline-flex items-center gap-2 rounded-xl border border-ink/10 bg-surface px-4 py-2.5 text-sm font-semibold text-ink transition hover:border-ink/20 hover:bg-black/[0.03] disabled:opacity-50"
          :disabled="loading"
          @click="refreshAll(true)"
        >
          <AppIcon name="refresh" class="h-4 w-4 text-ink-soft" />
          刷新任务
        </button>
        <RouterLink
          :to="{ name: 'upload' }"
          class="inline-flex items-center gap-2 rounded-xl bg-elevated px-4 py-2.5 text-sm font-semibold text-white shadow-soft transition hover:-translate-y-0.5 hover:bg-jade-dark"
        >
          <AppIcon name="upload" class="h-4 w-4" />
          上传仓库
        </RouterLink>
      </div>
    </section>

    <section class="grid gap-4 sm:grid-cols-3">
      <article class="rounded-[20px] border border-ink/10 bg-surface p-5">
        <p class="text-sm font-medium text-ink-soft">进行中</p>
        <p class="mt-3 font-display text-3xl font-bold text-ochre">{{ totalUploadingCount }}</p>
      </article>
      <article class="rounded-[20px] border border-ink/10 bg-surface p-5">
        <p class="text-sm font-medium text-ink-soft">已完成</p>
        <p class="mt-3 font-display text-3xl font-bold text-jade">{{ totalReadyCount }}</p>
      </article>
      <article class="rounded-[20px] border border-ink/10 bg-surface p-5">
        <p class="text-sm font-medium text-ink-soft">失败</p>
        <p class="mt-3 font-display text-3xl font-bold text-seal">{{ totalFailedCount }}</p>
      </article>
    </section>

    <section
      class="rounded-[22px] border border-ink/10 bg-surface p-5 shadow-[0_16px_45px_-34px_rgba(0,0,0,0.55)] sm:p-6"
    >
      <div class="flex items-start justify-between gap-4">
        <div>
          <h2 class="font-display text-lg font-bold tracking-[-0.02em]">任务记录</h2>
          <p class="mt-1 text-sm text-ink-soft">最多展示最近 {{ MAX_VISIBLE_TASKS }} 条上传结果</p>
        </div>
        <span class="rounded-full bg-paper px-2.5 py-1 text-xs font-semibold text-ink-soft">
          {{
            allTasks.length > MAX_VISIBLE_TASKS
              ? `显示 ${MAX_VISIBLE_TASKS} / 共 ${allTasks.length} 条`
              : `${allTasks.length} 条`
          }}
        </span>
      </div>

      <div v-if="displayedTasks.length" class="mt-5">
        <TaskCards :items="displayedTasks" />
      </div>

      <div v-else class="mt-5 rounded-2xl border border-dashed border-ink/15 bg-black/[0.03] px-5 py-12 text-center">
        <span class="mx-auto grid h-12 w-12 place-items-center rounded-2xl bg-surface text-ink-soft">
          <AppIcon name="upload" class="h-5 w-5" />
        </span>
        <h3 class="mt-4 font-display text-lg font-bold">还没有上传任务</h3>
        <p class="mt-1.5 text-sm text-ink-soft">在终端运行 yunzhai upload 后，任务会显示在这里。</p>
        <RouterLink
          :to="{ name: 'upload' }"
          class="mt-4 inline-flex items-center gap-2 rounded-lg bg-elevated px-4 py-2.5 text-sm font-semibold text-white"
        >
          <AppIcon name="upload" class="h-3.5 w-3.5" />
          上传仓库
        </RouterLink>
      </div>
    </section>
  </div>
</template>

