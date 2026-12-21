<script setup lang="ts">
import AppIcon from '@/components/AppIcon.vue'
import TaskCards from '@/components/TaskCards.vue'
import UploadButton from '@/components/UploadButton.vue'
import { useYunzhai } from '@/composables/useYunzhai'

const { models, loading, uploadState, readyCount, uploadingCount, failedCount, refreshAll } =
  useYunzhai()
</script>

<template>
  <div class="space-y-5">
    <section class="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <p class="text-[11px] font-medium text-ink-soft">本地上传 · 写入状态</p>
        <h1 class="mt-2 font-display text-3xl font-bold tracking-[-0.03em] text-ink sm:text-[34px]">
          上传任务
        </h1>
        <p class="mt-2 text-sm text-ink-soft">查看模型写入 RustFS 的结果与最近任务状态。</p>
      </div>

      <div class="flex flex-wrap items-center gap-2.5">
        <button
          type="button"
          class="inline-flex items-center gap-2 rounded-xl border border-ink/10 bg-white px-4 py-2.5 text-xs font-semibold text-ink transition hover:border-ink/20 hover:bg-[#fbfbf8] disabled:opacity-50"
          :disabled="loading"
          @click="refreshAll(true)"
        >
          <AppIcon name="refresh" class="h-4 w-4 text-ink-soft" />
          刷新任务
        </button>
        <UploadButton
          class="inline-flex items-center gap-2 rounded-xl bg-ink px-4 py-2.5 text-xs font-semibold text-white shadow-soft transition hover:-translate-y-0.5 hover:bg-jade-dark disabled:cursor-not-allowed disabled:opacity-60"
        >
          <AppIcon name="upload" class="h-4 w-4" />
          {{ uploadState.active ? '正在上传' : '新建上传' }}
        </UploadButton>
      </div>
    </section>

    <section class="grid gap-4 sm:grid-cols-3">
      <article class="rounded-[20px] border border-ink/10 bg-white p-5">
        <p class="text-xs font-medium text-ink-soft">进行中</p>
        <p class="mt-3 font-display text-3xl font-bold text-ink">{{ uploadingCount }}</p>
      </article>
      <article class="rounded-[20px] border border-ink/10 bg-white p-5">
        <p class="text-xs font-medium text-ink-soft">已完成</p>
        <p class="mt-3 font-display text-3xl font-bold text-jade">{{ readyCount }}</p>
      </article>
      <article class="rounded-[20px] border border-ink/10 bg-white p-5">
        <p class="text-xs font-medium text-ink-soft">失败</p>
        <p class="mt-3 font-display text-3xl font-bold text-seal">{{ failedCount }}</p>
      </article>
    </section>

    <section
      class="rounded-[22px] border border-ink/10 bg-white p-5 shadow-[0_16px_45px_-34px_rgba(23,35,29,0.35)] sm:p-6"
    >
      <div class="flex items-start justify-between gap-4">
        <div>
          <h2 class="font-display text-xl font-bold tracking-[-0.02em]">任务记录</h2>
          <p class="mt-1 text-xs text-ink-soft">每个模型的上传结果以任务卡片展示</p>
        </div>
        <span class="rounded-full bg-paper px-2.5 py-1 text-[10px] font-semibold text-ink-soft">
          {{ models.length }} 条
        </span>
      </div>

      <div v-if="models.length" class="mt-5">
        <TaskCards :items="models" />
      </div>

      <div v-else class="mt-5 rounded-2xl border border-dashed border-ink/15 bg-[#fbfbf8] px-5 py-12 text-center">
        <span class="mx-auto grid h-12 w-12 place-items-center rounded-2xl bg-white text-ink-soft">
          <AppIcon name="upload" class="h-5 w-5" />
        </span>
        <h3 class="mt-4 font-display text-lg font-bold">还没有上传任务</h3>
        <p class="mt-1.5 text-xs text-ink-soft">选择一个本地模型文件夹，任务会自动记录在这里。</p>
        <UploadButton
          class="mt-4 inline-flex items-center gap-2 rounded-lg bg-ink px-4 py-2 text-[11px] font-semibold text-white disabled:opacity-50"
        >
          <AppIcon name="upload" class="h-3.5 w-3.5" />
          新建上传
        </UploadButton>
      </div>
    </section>
  </div>
</template>

