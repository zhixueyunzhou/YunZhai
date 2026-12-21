<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import { errorMessage } from '@/api/client'
import { fetchModelDetails } from '@/api/models'
import AppIcon from '@/components/AppIcon.vue'
import { useClipboard } from '@/composables/useClipboard'
import { useYunzhai } from '@/composables/useYunzhai'
import type { ModelDetails } from '@/types/yunzhai'
import { buildDownloadCommand } from '@/utils/commands'
import {
  formatBytes,
  formatTime,
  statusClass,
  statusDotClass,
  statusLabel,
} from '@/utils/format'

const route = useRoute()
const { copiedTarget, copy } = useClipboard()
const { publicEndpoint } = useYunzhai()

const details = ref<ModelDetails | null>(null)
const loading = ref(true)
const loadError = ref('')

const downloadCommandReady = computed(() =>
  Boolean(details.value && publicEndpoint.value),
)
const downloadCommand = computed(() => {
  if (!details.value) return ''
  if (!publicEndpoint.value) return '正在获取局域网地址...'
  return buildDownloadCommand(details.value, publicEndpoint.value)
})

function modelIdFromRoute(): string {
  const value = route.params.modelId
  if (Array.isArray(value)) return value[0] ?? ''
  return value ?? ''
}

async function loadModel() {
  const modelId = modelIdFromRoute()
  if (!modelId) {
    loadError.value = '模型 ID 不能为空'
    loading.value = false
    return
  }

  loading.value = true
  loadError.value = ''
  try {
    details.value = await fetchModelDetails(modelId)
  } catch (error) {
    details.value = null
    loadError.value = errorMessage(error, '加载模型详情失败')
  } finally {
    loading.value = false
  }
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
</script>

<template>
  <div class="space-y-5">
    <section class="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <RouterLink
          :to="{ name: 'models' }"
          class="inline-flex items-center gap-1.5 text-[11px] font-semibold text-jade transition hover:text-jade-dark"
        >
          <AppIcon name="arrowRight" class="h-3.5 w-3.5 rotate-180" />
          返回模型仓库
        </RouterLink>
        <h1 class="mt-3 font-display text-3xl font-bold tracking-[-0.03em] text-ink sm:text-[34px]">
          {{ details?.name || '模型详情' }}
        </h1>
        <p class="mt-2 text-sm text-ink-soft">
          浏览器只读模型信息与下载命令，实际下载由 yunzhai CLI 完成。
        </p>
      </div>

      <div class="flex flex-wrap items-center gap-2.5">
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
          :disabled="!downloadCommandReady"
          @click="copyDownloadCommand"
        >
          <AppIcon
            :name="copiedTarget === 'download-command' ? 'check' : 'copy'"
            class="h-4 w-4"
          />
          {{ copiedTarget === 'download-command' ? '已复制' : '复制下载命令' }}
        </button>
      </div>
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

    <template v-else-if="loading">
      <section
        class="flex items-center justify-center gap-2 rounded-[22px] border border-ink/10 bg-white px-6 py-20 text-xs text-ink-soft"
      >
        <span class="h-2 w-2 animate-pulse-soft rounded-full bg-jade" />
        正在读取模型文件...
      </section>
    </template>

    <template v-else-if="details">
      <section class="overflow-hidden rounded-[22px] bg-[#15251f] p-5 text-white shadow-card sm:p-6">
        <div class="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <div
              class="flex items-center gap-2 text-[10px] font-bold uppercase tracking-[0.16em] text-[#90c7b3]"
            >
              <AppIcon name="terminal" class="h-3.5 w-3.5" />
              CLI Download
            </div>
            <h2 class="mt-2 font-display text-lg font-bold">下载模型命令</h2>
          </div>
          <button
            type="button"
            class="self-start rounded-lg border border-white/10 px-3 py-2 text-[10px] font-semibold text-white/70 transition hover:bg-white/5 hover:text-white"
            @click="copyDownloadCommand"
          >
            {{ copiedTarget === 'download-command' ? '已复制' : '复制命令' }}
          </button>
        </div>

        <div
          class="mt-4 overflow-x-auto rounded-xl border border-white/10 bg-[#0c1813] p-3.5 font-mono text-[11px] leading-6 text-white/85"
        >
          {{ downloadCommand }}
        </div>
        <p class="mt-3 text-[10px] leading-5 text-white/45">
          复制到任意局域网电脑的终端执行。最后一个路径参数就是保存目录，可以改为任意本地文件夹；下载中断后再次执行同一命令会继续传输。
        </p>
      </section>

      <section class="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <article class="rounded-[20px] border border-ink/10 bg-white p-5">
          <p class="text-xs text-ink-soft">存储状态</p>
          <span
            class="mt-3 inline-flex items-center gap-1.5 rounded-full px-2.5 py-1.5 text-[10px] font-bold"
            :class="statusClass(details.status)"
          >
            <span class="h-1.5 w-1.5 rounded-full" :class="statusDotClass(details.status)" />
            {{ statusLabel(details.status) }}
          </span>
        </article>

        <article class="rounded-[20px] border border-ink/10 bg-white p-5">
          <p class="text-xs text-ink-soft">文件数量</p>
          <p class="mt-3 font-display text-2xl font-bold text-ink">{{ details.file_count }}</p>
        </article>

        <article class="rounded-[20px] border border-ink/10 bg-white p-5">
          <p class="text-xs text-ink-soft">模型大小</p>
          <p class="mt-3 font-display text-2xl font-bold text-ink">
            {{ formatBytes(details.size_bytes) }}
          </p>
        </article>

        <article class="rounded-[20px] border border-ink/10 bg-white p-5">
          <p class="text-xs text-ink-soft">更新时间</p>
          <p class="mt-3 text-sm font-semibold text-ink">{{ formatTime(details.updated_at) }}</p>
        </article>
      </section>

      <section class="rounded-[22px] border border-ink/10 bg-white p-5 sm:p-6">
        <div class="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <h2 class="font-display text-xl font-bold tracking-[-0.02em]">模型文件</h2>
            <p class="mt-1 text-xs text-ink-soft">CLI 会按以下相对路径写入所选下载目录</p>
          </div>
          <p class="max-w-md break-all font-mono text-[10px] text-ink-soft sm:text-right">
            s3://{{ details.bucket }}/{{ details.prefix }}/
          </p>
        </div>

        <div class="mt-5 overflow-hidden rounded-2xl border border-ink/10">
          <div
            class="hidden grid-cols-[minmax(0,1fr)_110px_180px] gap-3 border-b border-ink/8 bg-[#fbfbf8] px-4 py-2.5 text-[10px] font-semibold uppercase tracking-[0.1em] text-ink-soft/70 sm:grid"
          >
            <span>文件相对路径</span>
            <span>大小</span>
            <span>类型</span>
          </div>

          <div class="divide-y divide-ink/8">
            <article
              v-for="file in details.files"
              :key="file.relative_path"
              class="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-3 px-4 py-4 sm:grid-cols-[minmax(0,1fr)_110px_180px]"
            >
              <div class="flex min-w-0 items-center gap-3">
                <span class="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-paper text-ink-soft">
                  <AppIcon name="folder" class="h-4 w-4" />
                </span>
                <p class="truncate font-mono text-[11px] font-semibold text-ink">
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
    </template>
  </div>
</template>
