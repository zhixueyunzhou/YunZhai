<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'

import AppIcon from '@/components/AppIcon.vue'
import ModelCards from '@/components/ModelCards.vue'
import { useClipboard } from '@/composables/useClipboard'
import { useYunzhai } from '@/composables/useYunzhai'
import type { ModelFilter, ModelStatus } from '@/types/yunzhai'
import { buildUploadCommand } from '@/utils/commands'

const filters: ModelFilter[] = ['全部', '已存储', '上传中', '失败']

const route = useRoute()
const { models, loading, publicEndpoint, refreshAll } = useYunzhai()
const { copiedTarget, copy } = useClipboard()

const modelFilter = ref<ModelFilter>('全部')
const searchQuery = ref(typeof route.query.q === 'string' ? route.query.q : '')
const uploadCommand = computed(() =>
  publicEndpoint.value ? buildUploadCommand(publicEndpoint.value) : '正在获取局域网地址...',
)

const filteredModels = computed(() => {
  const query = searchQuery.value.trim().toLowerCase()
  const statusMap: Record<Exclude<ModelFilter, '全部'>, ModelStatus> = {
    已存储: 'ready',
    上传中: 'uploading',
    失败: 'failed',
  }

  return models.value.filter((model) => {
    const matchesFilter =
      modelFilter.value === '全部' || model.status === statusMap[modelFilter.value]
    const matchesQuery =
      !query ||
      [model.name, model.source_folder, model.prefix, model.status, model.id]
        .join(' ')
        .toLowerCase()
        .includes(query)
    return matchesFilter && matchesQuery
  })
})

watch(
  () => route.query.q,
  (value) => {
    searchQuery.value = typeof value === 'string' ? value : ''
  },
)

function copyUploadCommand() {
  if (!publicEndpoint.value) return
  void copy(uploadCommand.value, 'upload-command', '上传命令已复制')
}
</script>

<template>
  <div class="space-y-5">
    <section class="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <p class="text-[11px] font-medium text-ink-soft">本地模型 · RustFS S3</p>
        <h1 class="mt-2 font-display text-3xl font-bold tracking-[-0.03em] text-ink sm:text-[34px]">
          模型仓库
        </h1>
        <p class="mt-2 text-sm text-ink-soft">查看私有对象存储中的模型，并复制对应的 CLI 命令。</p>
      </div>

      <div class="flex flex-wrap items-center gap-2.5">
        <button
          type="button"
          class="inline-flex items-center gap-2 rounded-xl border border-ink/10 bg-white px-4 py-2.5 text-xs font-semibold text-ink transition hover:border-ink/20 hover:bg-[#fbfbf8] disabled:opacity-50"
          :disabled="loading"
          @click="refreshAll(true)"
        >
          <AppIcon name="refresh" class="h-4 w-4 text-ink-soft" />
          刷新列表
        </button>
        <button
          type="button"
          class="inline-flex items-center gap-2 rounded-xl bg-ink px-4 py-2.5 text-xs font-semibold text-white shadow-soft transition hover:-translate-y-0.5 hover:bg-jade-dark"
          @click="copyUploadCommand"
        >
          <AppIcon name="terminal" class="h-4 w-4" />
          {{ copiedTarget === 'upload-command' ? '已复制' : '复制上传命令' }}
        </button>
      </div>
    </section>

    <section class="overflow-hidden rounded-[22px] bg-[#15251f] p-5 text-white shadow-card sm:p-6">
      <div class="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <div
            class="flex items-center gap-2 text-[10px] font-bold uppercase tracking-[0.16em] text-[#90c7b3]"
          >
            <AppIcon name="terminal" class="h-3.5 w-3.5" />
            CLI Upload
          </div>
          <h2 class="mt-2 font-display text-lg font-bold">上传模型命令</h2>
        </div>
        <span class="text-[10px] text-white/45">Endpoint 根据当前访问地址自动生成</span>
      </div>

      <div
        class="mt-4 overflow-x-auto rounded-xl border border-white/10 bg-[#0c1813] p-3.5 font-mono text-[11px] leading-6 text-white/85"
      >
        {{ uploadCommand }}
      </div>
      <p class="mt-3 text-[10px] leading-5 text-white/45">
        仓库 ID 采用“命名空间/仓库名”格式。上传 ./Qwen/Qwen3.5-0.8B 时，CLI
        默认取路径最后两级作为仓库 ID，也可用 --repo-id 显式指定。
      </p>
    </section>

    <section
      class="overflow-hidden rounded-[22px] border border-ink/10 bg-white shadow-[0_16px_45px_-34px_rgba(23,35,29,0.35)]"
    >
      <div class="border-b border-ink/10 p-5 sm:p-6">
        <div class="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
          <div>
            <h2 class="font-display text-xl font-bold tracking-[-0.02em] text-ink">全部模型</h2>
            <p class="mt-1 text-xs text-ink-soft">以卡片浏览仓库，点击进入 README、元信息与下载命令</p>
          </div>
          <span class="text-[11px] text-ink-soft">
            共 {{ models.length }} 个仓库，当前显示 {{ filteredModels.length }} 个
          </span>
        </div>

        <div class="mt-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div class="flex flex-wrap items-center gap-1.5">
            <button
              v-for="filter in filters"
              :key="filter"
              type="button"
              class="rounded-lg px-3 py-2 text-[11px] font-semibold transition"
              :class="
                modelFilter === filter
                  ? 'bg-ink text-white shadow-sm'
                  : 'bg-paper text-ink-soft hover:bg-paper-deep hover:text-ink'
              "
              @click="modelFilter = filter"
            >
              {{ filter }}
            </button>
          </div>

          <label class="relative block w-full sm:max-w-[280px]">
            <span class="sr-only">搜索模型</span>
            <AppIcon
              name="search"
              class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-soft"
            />
            <input
              v-model="searchQuery"
              type="search"
              placeholder="搜索仓库 ID..."
              class="h-10 w-full rounded-xl border border-ink/10 bg-paper pl-9 pr-3 text-xs outline-none focus:border-jade/40"
            />
          </label>
        </div>
      </div>

      <ModelCards :items="filteredModels" :loading="loading">
        <template #empty>
          <div class="flex flex-col items-center px-6 py-14 text-center">
            <span class="grid h-12 w-12 place-items-center rounded-2xl bg-paper text-ink-soft">
              <AppIcon :name="models.length ? 'search' : 'upload'" class="h-5 w-5" />
            </span>
            <template v-if="models.length">
              <h3 class="mt-4 font-display text-lg font-bold">没有找到匹配的模型</h3>
              <p class="mt-1.5 text-xs text-ink-soft">换一个关键词，或者回到全部状态。</p>
              <button
                type="button"
                class="mt-4 rounded-lg bg-ink px-4 py-2 text-[11px] font-semibold text-white"
                @click="
                  searchQuery = '';
                  modelFilter = '全部'
                "
              >
                查看全部
              </button>
            </template>
            <template v-else>
              <h3 class="mt-4 font-display text-lg font-bold">仓库里还没有模型</h3>
              <p class="mt-1.5 text-xs text-ink-soft">
                复制上方上传命令，在局域网电脑的终端执行。
              </p>
              <button
                type="button"
                class="mt-4 inline-flex items-center gap-2 rounded-lg bg-ink px-4 py-2 text-[11px] font-semibold text-white"
                @click="copyUploadCommand"
              >
                <AppIcon name="terminal" class="h-3.5 w-3.5" />
                复制上传命令
              </button>
            </template>
          </div>
        </template>
      </ModelCards>
    </section>
  </div>
</template>

