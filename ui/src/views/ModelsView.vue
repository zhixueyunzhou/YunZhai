<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import AppIcon from '@/components/AppIcon.vue'
import ModelList from '@/components/ModelList.vue'
import { useYunzhai } from '@/composables/useYunzhai'
import type { ModelFacets, ModelRecord } from '@/types/yunzhai'

type FacetKey = keyof ModelFacets

interface FacetDefinition {
  key: FacetKey
  label: string
}

interface FacetOption {
  value: string
  label: string
  count: number
}

interface FacetGroup extends FacetDefinition {
  options: FacetOption[]
}

type PaginationItem = number | 'start-ellipsis' | 'end-ellipsis'

const PAGE_SIZE = 10

const facetDefinitions: FacetDefinition[] = [
  { key: 'tasks', label: '任务分类' },
  { key: 'architectures', label: '模型架构' },
  { key: 'parameter_sizes', label: '参数规模' },
  { key: 'quantizations', label: '量化 / 精度' },
]

const taskLabels: Record<string, string> = {
  'automatic-speech-recognition': '语音识别',
  'feature-extraction': '特征提取',
  'image-classification': '图像分类',
  'image-text-to-text': '图文理解',
  'image-to-image': '图生图',
  'reranking': '重排序',
  'text-classification': '文本分类',
  'text-generation': '文本生成',
  'text-to-image': '文生图',
  'text-to-speech': '语音合成',
}

const formatLabels: Record<string, string> = {
  coreml: 'Core ML',
  flax: 'Flax',
  gguf: 'GGUF',
  onnx: 'ONNX',
  openvino: 'OpenVINO',
  pytorch: 'PyTorch',
  safetensors: 'Safetensors',
  tensorflow: 'TensorFlow',
  tflite: 'TFLite',
}

function emptyFacets(): ModelFacets {
  return {
    tasks: [],
    architectures: [],
    parameter_sizes: [],
    quantizations: [],
    formats: [],
    libraries: [],
    languages: [],
    licenses: [],
    tags: [],
  }
}

function modelFacets(model: ModelRecord): ModelFacets {
  if (!model.facets) {
    return { ...emptyFacets(), tags: model.tags ?? [] }
  }
  return {
    tasks: model.facets.tasks ?? [],
    architectures: model.facets.architectures ?? [],
    parameter_sizes: model.facets.parameter_sizes ?? [],
    quantizations: model.facets.quantizations ?? [],
    formats: model.facets.formats ?? [],
    libraries: model.facets.libraries ?? [],
    languages: model.facets.languages ?? [],
    licenses: model.facets.licenses ?? [],
    tags: model.facets.tags ?? [],
  }
}

function emptySelection(): Record<FacetKey, string[]> {
  return {
    tasks: [],
    architectures: [],
    parameter_sizes: [],
    quantizations: [],
    formats: [],
    libraries: [],
    languages: [],
    licenses: [],
    tags: [],
  }
}

function formatFacetLabel(key: FacetKey, value: string): string {
  if (key === 'tasks') return taskLabels[value] ?? value
  if (key === 'parameter_sizes') {
    return value
      .replace(/^(\d+)x/i, '$1x')
      .replace(/(\d+(?:\.\d+)?)([bmt])$/i, (_, number: string, unit: string) => {
        return `${number}${unit.toUpperCase()}`
      })
  }
  if (key === 'quantizations') return value.toUpperCase()
  if (key === 'formats') return formatLabels[value] ?? value
  return value
}

const route = useRoute()
const router = useRouter()
const { models, loading } = useYunzhai()

const selectedFacets = ref<Record<FacetKey, string[]>>(emptySelection())
const searchQuery = ref(typeof route.query.q === 'string' ? route.query.q : '')
const currentPage = ref(1)
const listSection = ref<HTMLElement | null>(null)
const filtersOpen = ref(false)
const activeFacetKey = ref<FacetKey | null>(null)

const facetGroups = computed<FacetGroup[]>(() =>
  facetDefinitions
    .map((definition) => {
      const counts = new Map<string, number>()
      for (const model of models.value) {
        for (const value of modelFacets(model)[definition.key]) {
          if (!value) continue
          counts.set(value, (counts.get(value) ?? 0) + 1)
        }
      }
      return {
        ...definition,
        options: [...counts.entries()]
          .map(([value, count]) => ({
            value,
            label: formatFacetLabel(definition.key, value),
            count,
          }))
          .sort(
            (left, right) =>
              right.count - left.count || left.label.localeCompare(right.label),
          ),
      }
    })
    .filter((group) => group.options.length > 0),
)

const selectedCount = computed(() =>
  Object.values(selectedFacets.value).reduce((sum, values) => sum + values.length, 0),
)

const activeFilters = computed(() => {
  const filters: Array<{
    key: FacetKey
    value: string
    groupLabel: string
    optionLabel: string
  }> = []

  for (const group of facetGroups.value) {
    for (const value of selectedFacets.value[group.key]) {
      const option = group.options.find((entry) => entry.value === value)
      filters.push({
        key: group.key,
        value,
        groupLabel: group.label,
        optionLabel: option?.label ?? value,
      })
    }
  }

  return filters
})

const activeGroup = computed(
  () =>
    facetGroups.value.find((group) => group.key === activeFacetKey.value) ??
    facetGroups.value[0] ??
    null,
)

const hasActiveFilters = computed(
  () => selectedCount.value > 0 || Boolean(searchQuery.value.trim()),
)

const filteredModels = computed(() => {
  const query = searchQuery.value.trim().toLowerCase()

  return models.value.filter((model) => {
    const facets = modelFacets(model)
    const matchesFacets = facetDefinitions.every(({ key }) => {
      const selected = selectedFacets.value[key]
      if (selected.length === 0) return true
      return selected.some((value) => facets[key].includes(value))
    })
    const searchable = [
      model.name,
      model.source_folder,
      model.prefix,
      model.status,
      model.id,
      ...(model.tags ?? []),
      ...Object.values(facets).flat(),
    ]
    const matchesQuery =
      !query || searchable.join(' ').toLowerCase().includes(query)
    return matchesFacets && matchesQuery
  })
})

const totalPages = computed(() =>
  Math.max(1, Math.ceil(filteredModels.value.length / PAGE_SIZE)),
)

const paginatedModels = computed(() => {
  const start = (currentPage.value - 1) * PAGE_SIZE
  return filteredModels.value.slice(start, start + PAGE_SIZE)
})

const pageStart = computed(() =>
  filteredModels.value.length ? (currentPage.value - 1) * PAGE_SIZE + 1 : 0,
)

const pageEnd = computed(() =>
  Math.min(currentPage.value * PAGE_SIZE, filteredModels.value.length),
)

const paginationItems = computed<PaginationItem[]>(() => {
  const total = totalPages.value
  const current = currentPage.value
  if (total <= 7) {
    return Array.from({ length: total }, (_, index) => index + 1)
  }

  const pages = new Set<number>([1, total, current - 1, current, current + 1])
  if (current <= 3) {
    for (const page of [2, 3, 4]) pages.add(page)
  }
  if (current >= total - 2) {
    for (const page of [total - 3, total - 2, total - 1]) pages.add(page)
  }

  const sortedPages = [...pages]
    .filter((page) => page >= 1 && page <= total)
    .sort((left, right) => left - right)
  const items: PaginationItem[] = []

  sortedPages.forEach((page, index) => {
    const previous = sortedPages[index - 1]
    if (previous !== undefined && page - previous > 1) {
      items.push(index === 1 ? 'start-ellipsis' : 'end-ellipsis')
    }
    items.push(page)
  })

  return items
})

watch(
  () => route.query.q,
  (value) => {
    searchQuery.value = typeof value === 'string' ? value : ''
  },
)

watch(
  [searchQuery, selectedFacets],
  () => {
    currentPage.value = 1
  },
  { deep: true },
)

watch(totalPages, (pages) => {
  if (currentPage.value > pages) currentPage.value = pages
})

watch(
  facetGroups,
  (groups) => {
    if (!groups.length) {
      activeFacetKey.value = null
      return
    }
    if (!groups.some((group) => group.key === activeFacetKey.value)) {
      activeFacetKey.value = groups[0]?.key ?? null
    }
  },
  { immediate: true },
)

function goToPage(page: number) {
  const nextPage = Math.min(Math.max(1, page), totalPages.value)
  if (nextPage === currentPage.value) return
  currentPage.value = nextPage
  void nextTick(() => {
    listSection.value?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  })
}

function clearFilters() {
  selectedFacets.value = emptySelection()
  searchQuery.value = ''
  if (route.query.q) {
    void router.replace({ name: 'models' })
  }
}

function toggleFacet(key: FacetKey, value: string) {
  const selected = selectedFacets.value[key]
  const isSelected = selected.includes(value)
  selectedFacets.value = {
    ...selectedFacets.value,
    [key]: isSelected
      ? selected.filter((item) => item !== value)
      : [...selected, value],
  }
  if (!isSelected) activeFacetKey.value = key
}

function selectFacetGroup(key: FacetKey) {
  activeFacetKey.value = key
}
</script>

<template>
  <div class="grid items-start gap-5 xl:grid-cols-[400px_minmax(0,1fr)] 2xl:grid-cols-[440px_minmax(0,1fr)]">
    <aside
      class="overflow-hidden rounded-[22px] border border-ink/10 bg-surface shadow-[0_20px_55px_-42px_rgba(0,0,0,0.45)] xl:sticky xl:top-[92px]"
      aria-label="模型筛选"
    >
      <div
        class="flex items-center justify-between gap-3 border-b border-ink/8 bg-white px-4 py-3.5"
      >
        <div class="flex min-w-0 items-center gap-2.5">
          <span
            class="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-jade-light text-jade"
          >
            <AppIcon name="settings" class="h-4 w-4" />
          </span>
          <div class="min-w-0">
            <div class="flex items-center gap-2">
              <p class="text-sm font-semibold text-ink">筛选</p>
              <span
                v-if="selectedCount"
                class="rounded-full bg-jade-light px-2 py-0.5 text-xs font-bold text-jade"
              >
                {{ selectedCount }}
              </span>
            </div>
            <p class="mt-0.5 truncate text-xs text-ink-soft">
              {{ selectedCount ? `已选 ${selectedCount} 项条件` : '按分类快速缩小范围' }}
            </p>
          </div>
        </div>

        <div class="flex shrink-0 items-center gap-1.5">
          <button
            v-if="hasActiveFilters"
            type="button"
            class="rounded-lg px-2 py-1.5 text-xs font-semibold text-jade transition hover:bg-jade-light"
            @click="clearFilters"
          >
            清除
          </button>
          <button
            type="button"
            class="grid h-9 w-9 place-items-center rounded-xl border border-ink/10 bg-white text-ink-soft transition hover:border-ink/20 hover:text-ink xl:hidden"
            :aria-expanded="filtersOpen"
            aria-controls="model-filter-body"
            :aria-label="filtersOpen ? '收起筛选条件' : '展开筛选条件'"
            @click="filtersOpen = !filtersOpen"
          >
            <AppIcon
              name="chevronRight"
              class="h-4 w-4 transition-transform"
              :class="filtersOpen ? 'rotate-90' : ''"
            />
          </button>
        </div>
      </div>

      <div
        id="model-filter-body"
        :class="filtersOpen ? 'block' : 'hidden xl:block'"
      >
        <div
          v-if="activeFilters.length"
          class="border-b border-ink/8 px-4 py-3"
        >
          <p class="px-1 text-xs font-semibold text-ink-soft">已选条件</p>
          <div class="mt-2 flex flex-wrap gap-1.5">
            <button
              v-for="filter in activeFilters"
              :key="`${filter.key}-${filter.value}`"
              type="button"
              class="inline-flex max-w-full items-center gap-1.5 rounded-lg border border-jade/20 bg-white px-2.5 py-1.5 text-xs font-semibold text-jade shadow-sm transition hover:border-jade/35 hover:bg-jade-light"
              :aria-label="`移除筛选：${filter.groupLabel} ${filter.optionLabel}`"
              @click="toggleFacet(filter.key, filter.value)"
            >
              <span class="truncate">
                {{ filter.groupLabel }}：{{ filter.optionLabel }}
              </span>
              <AppIcon name="close" class="h-3 w-3 shrink-0" />
            </button>
          </div>
        </div>

        <div v-if="activeGroup" class="p-3">
          <div
            class="grid grid-cols-2 border-b border-ink/8 sm:grid-cols-4"
            role="tablist"
            aria-label="筛选分类"
          >
            <button
              v-for="group in facetGroups"
              :id="`facet-tab-${group.key}`"
              :key="group.key"
              type="button"
              role="tab"
              :aria-selected="activeGroup.key === group.key"
              aria-controls="facet-panel"
              class="relative inline-flex min-w-0 items-center justify-center px-2 py-2.5 text-sm font-semibold transition"
              :class="
                activeGroup.key === group.key
                  ? 'text-jade'
                  : 'text-ink-soft hover:text-ink'
              "
              @click="selectFacetGroup(group.key)"
            >
              <span class="truncate">{{ group.label }}</span>
              <span
                v-if="activeGroup.key === group.key"
                class="absolute inset-x-3 -bottom-px h-0.5 rounded-full bg-jade"
                aria-hidden="true"
              />
            </button>
          </div>

          <div
            id="facet-panel"
            role="tabpanel"
            :aria-labelledby="`facet-tab-${activeGroup.key}`"
            class="flex flex-wrap content-start gap-2 pt-3"
          >
            <button
              v-for="option in activeGroup.options"
              :key="`${activeGroup.key}-${option.value}`"
              type="button"
              class="inline-flex max-w-full items-center gap-1.5 rounded-lg border px-3 py-2 text-sm font-medium transition"
              :class="
                selectedFacets[activeGroup.key].includes(option.value)
                  ? 'border-jade bg-jade text-white shadow-soft'
                  : 'border-ink/10 bg-white text-ink-soft hover:border-jade/30 hover:bg-jade-light hover:text-jade'
              "
              :aria-pressed="selectedFacets[activeGroup.key].includes(option.value)"
              @click="toggleFacet(activeGroup.key, option.value)"
            >
              <AppIcon
                v-if="selectedFacets[activeGroup.key].includes(option.value)"
                name="check"
                class="h-3 w-3 shrink-0"
              />
              <span class="min-w-0 max-w-[240px] truncate" :title="option.label">
                {{ option.label }}
              </span>
            </button>
          </div>
        </div>
        <p v-else class="p-4 text-sm leading-6 text-ink-soft">
          暂无可筛选分类
        </p>
      </div>
    </aside>

    <section ref="listSection" class="min-w-0 scroll-mt-24" aria-label="模型列表">
      <div class="mb-3 flex items-center gap-3">
        <label class="relative block min-w-0 flex-1 sm:max-w-[340px]">
          <span class="sr-only">搜索模型</span>
          <AppIcon
            name="search"
            class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-soft"
          />
          <input
            v-model="searchQuery"
            type="search"
            placeholder="搜索模型、分类或参数规模..."
            class="h-10 w-full rounded-xl border border-ink/10 bg-surface pl-9 pr-3 text-sm outline-none transition placeholder:text-ink-soft focus:border-jade/40 focus:ring-4 focus:ring-jade/10"
          />
        </label>
        <span class="ml-auto shrink-0 text-sm text-ink-soft">
          {{ filteredModels.length }} / {{ models.length }}
        </span>
      </div>

      <ModelList :items="paginatedModels" :loading="loading">
        <template #empty>
          <div
            class="flex flex-col items-center rounded-2xl border border-dashed border-ink/15 bg-surface px-6 py-16 text-center"
          >
            <span class="grid h-12 w-12 place-items-center rounded-2xl bg-paper text-ink-soft">
              <AppIcon :name="models.length ? 'search' : 'cube'" class="h-5 w-5" />
            </span>
            <template v-if="models.length">
              <h3 class="mt-4 font-display text-lg font-bold">没有符合条件的模型</h3>
              <p class="mt-1.5 text-sm text-ink-soft">调整左侧分类或搜索关键词后再试。</p>
              <button
                type="button"
                class="mt-4 rounded-lg bg-elevated px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-jade-dark"
                @click="clearFilters"
              >
                清除筛选
              </button>
            </template>
            <template v-else>
              <h3 class="mt-4 font-display text-lg font-bold">暂无模型</h3>
              <p class="mt-1.5 text-sm text-ink-soft">模型上传到私有存储后会显示在这里。</p>
            </template>
          </div>
        </template>
      </ModelList>

      <nav
        v-if="!loading && filteredModels.length"
        class="mt-4 flex flex-col gap-3 border-t border-ink/10 pt-4 sm:flex-row sm:items-center sm:justify-between"
        aria-label="模型分页"
      >
        <p class="text-sm text-ink-soft">
          第 {{ pageStart }}–{{ pageEnd }} 个，共 {{ filteredModels.length }} 个模型
        </p>

        <div v-if="totalPages > 1" class="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            class="inline-flex h-9 items-center gap-1 rounded-lg border border-ink/10 bg-white px-3 text-sm font-semibold text-ink-soft transition hover:border-ink/20 hover:text-ink disabled:cursor-not-allowed disabled:opacity-45"
            :disabled="currentPage === 1"
            @click="goToPage(currentPage - 1)"
          >
            <AppIcon name="chevronRight" class="h-3.5 w-3.5 rotate-180" />
            上一页
          </button>

          <template v-for="(item, index) in paginationItems" :key="`${item}-${index}`">
            <span v-if="typeof item === 'string'" class="px-1 text-sm text-ink-soft">
              ...
            </span>
            <button
              v-else
              type="button"
              class="grid h-9 min-w-9 place-items-center rounded-lg px-2 text-sm font-semibold transition"
              :class="
                currentPage === item
                  ? 'bg-jade text-white'
                  : 'border border-ink/10 bg-white text-ink-soft hover:border-ink/20 hover:text-ink'
              "
              :aria-current="currentPage === item ? 'page' : undefined"
              @click="goToPage(item)"
            >
              {{ item }}
            </button>
          </template>

          <button
            type="button"
            class="inline-flex h-9 items-center gap-1 rounded-lg border border-ink/10 bg-white px-3 text-sm font-semibold text-ink-soft transition hover:border-ink/20 hover:text-ink disabled:cursor-not-allowed disabled:opacity-45"
            :disabled="currentPage === totalPages"
            @click="goToPage(currentPage + 1)"
          >
            下一页
            <AppIcon name="chevronRight" class="h-3.5 w-3.5" />
          </button>
        </div>
      </nav>
    </section>
  </div>
</template>
