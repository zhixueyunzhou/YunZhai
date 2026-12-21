<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'

import AppIcon from '@/components/AppIcon.vue'
import ModelTable from '@/components/ModelTable.vue'
import UploadButton from '@/components/UploadButton.vue'
import { useYunzhai } from '@/composables/useYunzhai'
import type { ModelFilter, ModelStatus } from '@/types/yunzhai'

const filters: ModelFilter[] = ['全部', '已存储', '上传中', '失败']

const route = useRoute()
const { models, loading, refreshAll } = useYunzhai()

const modelFilter = ref<ModelFilter>('全部')
const searchQuery = ref(typeof route.query.q === 'string' ? route.query.q : '')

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
</script>

<template>
  <div class="space-y-5">
    <section class="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <p class="text-[11px] font-medium text-ink-soft">本地模型 · RustFS S3</p>
        <h1 class="mt-2 font-display text-3xl font-bold tracking-[-0.03em] text-ink sm:text-[34px]">
          模型仓库
        </h1>
        <p class="mt-2 text-sm text-ink-soft">管理已经上传到私有对象存储中的全部模型。</p>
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
        <UploadButton
          class="inline-flex items-center gap-2 rounded-xl bg-ink px-4 py-2.5 text-xs font-semibold text-white shadow-soft transition hover:-translate-y-0.5 hover:bg-jade-dark disabled:cursor-not-allowed disabled:opacity-60"
        />
      </div>
    </section>

    <section
      class="overflow-hidden rounded-[22px] border border-ink/10 bg-white shadow-[0_16px_45px_-34px_rgba(23,35,29,0.35)]"
    >
      <div class="border-b border-ink/10 p-5 sm:p-6">
        <div class="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
          <div>
            <h2 class="font-display text-xl font-bold tracking-[-0.02em] text-ink">全部模型</h2>
            <p class="mt-1 text-xs text-ink-soft">按名称、状态和来源文件夹筛选</p>
          </div>
          <span class="text-[11px] text-ink-soft">
            共 {{ models.length }} 件，当前显示 {{ filteredModels.length }} 件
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

          <label class="relative block sm:hidden">
            <span class="sr-only">搜索模型</span>
            <AppIcon
              name="search"
              class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-soft"
            />
            <input
              v-model="searchQuery"
              type="search"
              placeholder="搜索模型..."
              class="h-10 w-full rounded-xl border border-ink/10 bg-paper pl-9 pr-3 text-xs outline-none focus:border-jade/40"
            />
          </label>
        </div>
      </div>

      <ModelTable :items="filteredModels" :loading="loading">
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
              <h3 class="mt-4 font-display text-lg font-bold">还没有上传模型</h3>
              <p class="mt-1.5 text-xs text-ink-soft">
                点击下方按钮，选择包含模型文件的本地文件夹。
              </p>
              <UploadButton
                class="mt-4 inline-flex items-center gap-2 rounded-lg bg-ink px-4 py-2 text-[11px] font-semibold text-white disabled:opacity-50"
              >
                <AppIcon name="upload" class="h-3.5 w-3.5" />
                选择模型文件夹
              </UploadButton>
            </template>
          </div>
        </template>
      </ModelTable>
    </section>
  </div>
</template>

