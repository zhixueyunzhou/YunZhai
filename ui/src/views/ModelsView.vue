<script setup lang="ts">
import { computed, ref, watch } from 'vue'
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

const facetDefinitions: FacetDefinition[] = [
  { key: 'tasks', label: '任务分类' },
  { key: 'architectures', label: '模型架构' },
  { key: 'parameter_sizes', label: '参数规模' },
  { key: 'quantizations', label: '量化 / 精度' },
  { key: 'formats', label: '文件格式' },
  { key: 'libraries', label: '推理库' },
  { key: 'languages', label: '语言' },
  { key: 'licenses', label: '许可证' },
  { key: 'tags', label: '模型标签' },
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

watch(
  () => route.query.q,
  (value) => {
    searchQuery.value = typeof value === 'string' ? value : ''
  },
)

function clearFilters() {
  selectedFacets.value = emptySelection()
  searchQuery.value = ''
  if (route.query.q) {
    void router.replace({ name: 'models' })
  }
}

function toggleFacet(key: FacetKey, value: string) {
  const selected = selectedFacets.value[key]
  selectedFacets.value = {
    ...selectedFacets.value,
    [key]: selected.includes(value)
      ? selected.filter((item) => item !== value)
      : [...selected, value],
  }
}
</script>

<template>
  <div class="grid items-start gap-5 xl:grid-cols-[360px_minmax(0,1fr)] 2xl:grid-cols-[480px_minmax(0,1fr)]">
    <aside
      class="overflow-hidden rounded-2xl border border-ink/10 bg-white xl:sticky xl:top-[92px] xl:max-h-[calc(100vh-116px)] xl:overflow-y-auto"
      aria-label="模型筛选"
    >
      <div class="flex items-center justify-between border-b border-ink/8 px-4 py-3.5">
        <div>
          <p class="text-xs font-semibold text-ink">筛选</p>
          <p v-if="selectedCount" class="mt-0.5 text-[9px] text-ink-soft">
            已选 {{ selectedCount }} 项
          </p>
        </div>
        <button
          v-if="hasActiveFilters"
          type="button"
          class="text-[10px] font-semibold text-jade transition hover:text-jade-dark"
          @click="clearFilters"
        >
          清除
        </button>
      </div>

      <div
        v-if="facetGroups.length"
        class="grid gap-x-5 gap-y-4 p-3 sm:grid-cols-2 2xl:grid-cols-3"
      >
        <section v-for="group in facetGroups" :key="group.key" class="min-w-0">
          <p class="px-2 text-[10px] font-bold uppercase tracking-[0.14em] text-ink-soft/65">
            {{ group.label }}
          </p>
          <div class="mt-2 space-y-1">
            <button
              v-for="option in group.options"
              :key="`${group.key}-${option.value}`"
              type="button"
              class="flex w-full items-center justify-between gap-2 rounded-lg px-2.5 py-2 text-left text-[11px] font-semibold transition"
              :class="
                selectedFacets[group.key].includes(option.value)
                  ? 'bg-jade-light text-jade'
                  : 'text-ink-soft hover:bg-paper hover:text-ink'
              "
              :aria-pressed="selectedFacets[group.key].includes(option.value)"
              @click="toggleFacet(group.key, option.value)"
            >
              <span class="truncate" :title="option.label">{{ option.label }}</span>
              <span
                class="rounded-full px-1.5 py-0.5 text-[9px] font-bold"
                :class="
                  selectedFacets[group.key].includes(option.value)
                    ? 'bg-white/75 text-jade'
                    : 'bg-ink/5'
                "
              >
                {{ option.count }}
              </span>
            </button>
          </div>
        </section>
      </div>
      <p v-else class="p-4 text-[10px] leading-5 text-ink-soft/65">
        暂无可筛选分类
      </p>
    </aside>

    <section class="min-w-0" aria-label="模型列表">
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
            class="h-10 w-full rounded-xl border border-ink/10 bg-white pl-9 pr-3 text-xs outline-none transition placeholder:text-ink-soft/60 focus:border-jade/40 focus:ring-4 focus:ring-jade/10"
          />
        </label>
        <span class="ml-auto shrink-0 text-[11px] text-ink-soft">
          {{ filteredModels.length }} / {{ models.length }}
        </span>
      </div>

      <ModelList :items="filteredModels" :loading="loading">
        <template #empty>
          <div
            class="flex flex-col items-center rounded-2xl border border-dashed border-ink/15 bg-white px-6 py-16 text-center"
          >
            <span class="grid h-12 w-12 place-items-center rounded-2xl bg-paper text-ink-soft">
              <AppIcon :name="models.length ? 'search' : 'cube'" class="h-5 w-5" />
            </span>
            <template v-if="models.length">
              <h3 class="mt-4 font-display text-lg font-bold">没有符合条件的模型</h3>
              <p class="mt-1.5 text-xs text-ink-soft">调整左侧分类或搜索关键词后再试。</p>
              <button
                type="button"
                class="mt-4 rounded-lg bg-ink px-4 py-2 text-[11px] font-semibold text-white transition hover:bg-jade-dark"
                @click="clearFilters"
              >
                清除筛选
              </button>
            </template>
            <template v-else>
              <h3 class="mt-4 font-display text-lg font-bold">暂无模型</h3>
              <p class="mt-1.5 text-xs text-ink-soft">模型上传到私有存储后会显示在这里。</p>
            </template>
          </div>
        </template>
      </ModelList>
    </section>
  </div>
</template>
