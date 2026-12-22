<script setup lang="ts">
import { computed } from 'vue'
import type { EChartsOption } from 'echarts'

import EChart from '@/components/EChart.vue'
import { useYunzhai } from '@/composables/useYunzhai'
import type { ModelFacets, ModelRecord, ModelStatus } from '@/types/yunzhai'
import { formatBytes, repoNameParts } from '@/utils/format'

type FacetKey = keyof ModelFacets

interface FacetDatum {
  key: string
  label: string
  count: number
  bytes: number
  sortValue?: number
}

interface ChartPanel {
  id: string
  title: string
  span: number
  option: EChartsOption
}

interface RepositoryEntry {
  id: string
  name: string
  status: ModelStatus
  file_count: number
  size_bytes: number
  created_at: string
  updated_at: string
  kind: 'model' | 'dataset'
}

const { models, databases } = useYunzhai()

const repositoryEntries = computed<RepositoryEntry[]>(() => [
  ...models.value.map((model) => ({
    id: model.id,
    name: model.name,
    status: model.status,
    file_count: model.file_count,
    size_bytes: model.size_bytes,
    created_at: model.created_at,
    updated_at: model.updated_at,
    kind: 'model' as const,
  })),
  ...databases.value.map((database) => ({
    id: database.id,
    name: database.name,
    status: database.status,
    file_count: database.file_count,
    size_bytes: database.size_bytes,
    created_at: database.created_at,
    updated_at: database.updated_at,
    kind: 'dataset' as const,
  })),
])

const palette = [
  '#355f59',
  '#c5a66b',
  '#8f6c54',
  '#6f918b',
  '#5d7a69',
  '#d2bb84',
  '#7e8b87',
  '#a17b60',
  '#91a7a3',
  '#4e5a57',
]

const chartTextColor = '#525252'
const chartMutedColor = '#525252'
const chartGridLine = 'rgba(0, 0, 0, 0.08)'
const chartAxisLine = 'rgba(0, 0, 0, 0.14)'
const chartFontSize = 12
const chartTitleFontSize = 14

const spanClasses: Record<number, string> = {
  2: 'xl:col-span-2',
  3: 'xl:col-span-3',
  4: 'xl:col-span-4',
  5: 'xl:col-span-5',
  6: 'xl:col-span-6',
}

const facetDefinitions: Array<{ key: FacetKey; label: string; shortLabel: string }> = [
  { key: 'tasks', label: '任务分类', shortLabel: '任务' },
  { key: 'architectures', label: '模型架构', shortLabel: '架构' },
  { key: 'parameter_sizes', label: '参数规模', shortLabel: '参数' },
  { key: 'quantizations', label: '量化精度', shortLabel: '量化' },
  { key: 'formats', label: '文件格式', shortLabel: '格式' },
  { key: 'libraries', label: '推理库', shortLabel: '推理库' },
  { key: 'languages', label: '语言能力', shortLabel: '语言' },
  { key: 'licenses', label: '许可证', shortLabel: '许可' },
  { key: 'tags', label: '模型标签', shortLabel: '标签' },
]

const taskLabels: Record<string, string> = {
  'audio-classification': '音频分类',
  'automatic-speech-recognition': '语音识别',
  conversational: '对话',
  'feature-extraction': '特征提取',
  'fill-mask': '掩码填充',
  'image-classification': '图像分类',
  'image-segmentation': '图像分割',
  'image-text-to-text': '图文理解',
  'image-to-image': '图生图',
  'object-detection': '目标检测',
  'question-answering': '问答',
  reranking: '重排序',
  'sentence-similarity': '句向量',
  summarization: '摘要',
  'text-classification': '文本分类',
  'text-generation': '文本生成',
  'text-to-image': '文生图',
  'text-to-speech': '语音合成',
  'token-classification': '序列标注',
  translation: '翻译',
  'zero-shot-classification': '零样本分类',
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

const architectureLabels: Record<string, string> = {
  audio: '音频',
  decoder: 'Decoder',
  encoder: 'Encoder',
  lora: 'LoRA',
  moe: 'MoE',
  transformer: 'Transformer',
  vision: '视觉',
}

const libraryLabels: Record<string, string> = {
  'llama.cpp': 'llama.cpp',
  mlx: 'MLX',
  onnxruntime: 'ONNX Runtime',
  peft: 'PEFT',
  'sentence-transformers': 'Sentence Transformers',
  tensorflow: 'TensorFlow',
  transformers: 'Transformers',
  vllm: 'vLLM',
}

const languageLabels: Record<string, string> = {
  ar: '阿拉伯语',
  de: '德语',
  en: '英语',
  es: '西班牙语',
  fr: '法语',
  ja: '日语',
  ko: '韩语',
  multilingual: '多语言',
  ru: '俄语',
  zh: '中文',
}

const licenseLabels: Record<string, string> = {
  'apache-2.0': 'Apache 2.0',
  'cc-by-4.0': 'CC BY 4.0',
  'cc-by-nc-4.0': 'CC BY-NC 4.0',
  gemma: 'Gemma',
  mit: 'MIT',
  'openrail': 'OpenRAIL',
}

const tagLabels: Record<string, string> = {
  audio: 'Audio',
  embedding: 'Embedding',
  'function-calling': 'Function Calling',
  instruct: 'Instruct',
  lora: 'LoRA',
  moe: 'MoE',
  multimodal: '多模态',
  reasoning: 'Reasoning',
  vision: 'Vision',
}

const statusStyles: Record<ModelStatus, { label: string; color: string }> = {
  ready: { label: '已存储', color: '#5d8b78' },
  uploading: { label: '上传中', color: '#c5a66b' },
  failed: { label: '上传失败', color: '#a55f49' },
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

function facetValues(model: ModelRecord, key: FacetKey): string[] {
  return [...new Set(modelFacets(model)[key].filter(Boolean))]
}

function formatParameterSize(value: string): string {
  return value
    .replace(/^(\d+)x/i, '$1x')
    .replace(
      /(\d+(?:\.\d+)?)([bmt])$/i,
      (_match: string, number: string, unit: string) => `${number}${unit.toUpperCase()}`,
    )
}

function parseParameterSizeB(value: string): number {
  const match = value.trim().match(/^(?:(\d+)x)?(\d+(?:\.\d+)?)([bmt])$/i)
  if (!match) return 0
  const experts = Number(match[1] ?? 1)
  const amount = Number(match[2] ?? 0)
  const unit = (match[3] ?? 'b').toLowerCase()
  const multiplier = unit === 't' ? 1000 : unit === 'm' ? 0.001 : 1
  return experts * amount * multiplier
}

function modelParameterB(model: ModelRecord): number {
  for (const size of modelFacets(model).parameter_sizes) {
    const parsed = parseParameterSizeB(size)
    if (parsed > 0) return parsed
  }
  if (model.parameter_count && model.parameter_count > 0) {
    return model.parameter_count / 1_000_000_000
  }
  return 0
}

function modelParameterLabel(model: ModelRecord): string {
  const rawSize = modelFacets(model).parameter_sizes[0]
  if (rawSize) return formatParameterSize(rawSize)
  const value = modelParameterB(model)
  if (value <= 0) return ''
  if (value >= 1) {
    const digits = value >= 100 ? 0 : 1
    return `${Number(value.toFixed(digits))}B`
  }
  return `${Number((value * 1000).toFixed(0))}M`
}

function displayFacetValue(key: FacetKey, value: string): string {
  if (key === 'tasks') return taskLabels[value] ?? value
  if (key === 'formats') return formatLabels[value] ?? value
  if (key === 'parameter_sizes') return formatParameterSize(value)
  if (key === 'quantizations') return value.toUpperCase()
  if (key === 'architectures') return architectureLabels[value] ?? value
  if (key === 'libraries') return libraryLabels[value] ?? value
  if (key === 'languages') return languageLabels[value] ?? value
  if (key === 'licenses') return licenseLabels[value] ?? value
  if (key === 'tags') return tagLabels[value] ?? value
  return value
}

function aggregateFacet(
  key: FacetKey,
  options: { limit?: number; includeUnknown?: boolean; groupOther?: boolean } = {},
): FacetDatum[] {
  const { limit = 8, includeUnknown = false, groupOther = false } = options
  const totals = new Map<string, { count: number; bytes: number }>()
  let unknownCount = 0
  let unknownBytes = 0

  for (const model of models.value) {
    const values = facetValues(model, key)
    if (!values.length) {
      unknownCount += 1
      unknownBytes += model.size_bytes
      continue
    }
    for (const value of values) {
      const current = totals.get(value) ?? { count: 0, bytes: 0 }
      current.count += 1
      current.bytes += model.size_bytes
      totals.set(value, current)
    }
  }

  const items: FacetDatum[] = [...totals.entries()]
    .map(([value, stats]) => ({
      key: value,
      label: displayFacetValue(key, value),
      count: stats.count,
      bytes: stats.bytes,
    }))
    .sort(
      (left, right) =>
        right.count - left.count ||
        right.bytes - left.bytes ||
        left.label.localeCompare(right.label),
    )

  if (includeUnknown && unknownCount > 0) {
    items.push({
      key: '__unknown__',
      label: '未标注',
      count: unknownCount,
      bytes: unknownBytes,
    })
  }

  const ordered = items.sort((left, right) => {
    if (left.key === '__unknown__') return 1
    if (right.key === '__unknown__') return -1
    return right.count - left.count || right.bytes - left.bytes
  })

  if (!groupOther || ordered.length <= limit) return ordered.slice(0, limit)

  const kept = ordered.slice(0, limit - 1)
  const rest = ordered.slice(limit - 1)
  return [
    ...kept,
    {
      key: '__other__',
      label: '其他',
      count: rest.reduce((sum, item) => sum + item.count, 0),
      bytes: rest.reduce((sum, item) => sum + item.bytes, 0),
    },
  ]
}

function escapeHtml(value: string): string {
  const entities: Record<string, string> = {
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;',
  }
  return value.replace(/[&<>"']/g, (character) => entities[character] ?? character)
}

function tooltipHtml(
  title: string,
  rows: Array<[string, string]>,
  accent = '#355f59',
): string {
  const rowHtml = rows
    .map(
      ([label, value]) =>
        `<div style="display:flex;justify-content:space-between;gap:24px;margin-top:6px;color:#525252"><span>${escapeHtml(label)}</span><strong style="color:#000000;font-weight:600">${escapeHtml(value)}</strong></div>`,
    )
    .join('')

  return `<div style="min-width:158px"><div style="display:flex;align-items:center;gap:7px;color:#000000;font-weight:600"><span style="width:7px;height:7px;border-radius:50%;background:${accent};display:inline-block"></span>${escapeHtml(title)}</div>${rowHtml}</div>`
}

function tooltipBase() {
  return {
    backgroundColor: 'rgba(255, 255, 255, 0.98)',
    borderColor: 'rgba(0, 0, 0, 0.12)',
    borderWidth: 1,
    padding: [10, 12],
    textStyle: { color: '#000000', fontSize: chartFontSize },
    extraCssText:
      'border-radius:10px;box-shadow:0 14px 36px rgba(0,0,0,.14);backdrop-filter:blur(10px);',
  }
}

function emptyChartOption(message: string): EChartsOption {
  return {
    title: {
      text: message,
      left: 'center',
      top: 'middle',
      textStyle: { color: chartMutedColor, fontSize: chartTitleFontSize, fontWeight: 500 },
    },
    xAxis: { show: false },
    yAxis: { show: false },
    series: [],
  }
}

function centerTextSeries(
  text: string,
  label: string,
  center: [string, string],
) {
  return {
    type: 'pie' as const,
    radius: ['0%', '0%'],
    center,
    silent: true,
    animation: false,
    z: 10,
    label: {
      show: true,
      position: 'center' as const,
      formatter: `{value|${text}}\n{label|${label}}`,
      rich: {
        value: {
          color: '#000000',
          fontSize: 24,
          fontWeight: 700,
          fontFamily: '"Noto Serif SC", serif',
          lineHeight: 30,
          align: 'center' as const,
        },
        label: {
          color: chartTextColor,
          fontSize: chartFontSize,
          lineHeight: 18,
          align: 'center' as const,
        },
      },
    },
    labelLine: { show: false },
    emphasis: { disabled: true },
    itemStyle: { color: 'transparent' },
    data: [{ value: 1, name: '' }],
  }
}

function donutOption(
  items: FacetDatum[],
  options: {
    centerText?: string
    centerLabel?: string
    showBytes?: boolean
    entityLabel?: string
    colors?: string[]
  } = {},
): EChartsOption {
  if (!items.length) return emptyChartOption('暂无数据')

  const {
    centerText,
    centerLabel,
    showBytes = true,
    entityLabel = '模型',
    colors = palette,
  } = options
  return {
    color: colors,
    tooltip: {
      ...tooltipBase(),
      trigger: 'item',
      formatter: (params: unknown) => {
        const parameter = params as { name?: string; value?: number }
        const item = items.find((entry) => entry.label === parameter.name)
        if (!item) return ''
        const rows: Array<[string, string]> = [
          [`${entityLabel}数`, `${item.count} 件`],
        ]
        if (showBytes) rows.push(['占用空间', formatBytes(item.bytes)])
        return tooltipHtml(item.label, rows)
      },
    },
    legend: {
      type: 'scroll',
      bottom: 0,
      left: 'center',
      icon: 'circle',
      itemWidth: 7,
      itemHeight: 7,
      itemGap: 12,
      pageIconColor: '#355f59',
      pageIconInactiveColor: '#a3a3a3',
      pageTextStyle: { color: chartTextColor, fontSize: chartFontSize },
      textStyle: { color: chartTextColor, fontSize: chartFontSize },
    },
    series: [
      {
        type: 'pie',
        radius: ['50%', '72%'],
        center: ['50%', centerText ? '43%' : '45%'],
        startAngle: 110,
        minAngle: 3,
        label: { show: false },
        labelLine: { show: false },
        itemStyle: {
          borderColor: '#ffffff',
          borderWidth: 2,
          borderRadius: 5,
        },
        emphasis: {
          scale: true,
          scaleSize: 5,
          itemStyle: { shadowBlur: 18, shadowColor: 'rgba(0, 0, 0, 0.16)' },
        },
        data: items.map((item) => ({ name: item.label, value: item.count })),
      },
      ...(centerText
        ? [centerTextSeries(centerText, centerLabel ?? '', ['50%', '43%'])]
        : []),
    ],
  }
}

function horizontalFacetOption(
  items: FacetDatum[],
  colorStart: string,
  colorEnd: string,
  options: { entityLabel?: string; emptyMessage?: string } = {},
): EChartsOption {
  const { entityLabel = '模型', emptyMessage = '暂无标签数据' } = options
  if (!items.length) return emptyChartOption(emptyMessage)

  const ordered = [...items].reverse()
  return {
    tooltip: {
      ...tooltipBase(),
      trigger: 'axis',
      axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(0,0,0,0.035)' } },
      formatter: (params: unknown) => {
        const list = params as Array<{ dataIndex?: number }>
        const item = ordered[list[0]?.dataIndex ?? 0]
        if (!item) return ''
        return tooltipHtml(item.label, [
          [`${entityLabel}数`, `${item.count} 件`],
          ['占用空间', formatBytes(item.bytes)],
        ])
      },
    },
    grid: { left: 88, right: 20, top: 4, bottom: 10, containLabel: false },
    xAxis: {
      type: 'value',
      minInterval: 1,
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: chartTextColor, fontSize: chartFontSize },
      splitLine: { lineStyle: { color: chartGridLine } },
    },
    yAxis: {
      type: 'category',
      data: ordered.map((item) => item.label),
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: {
        color: '#525252',
        fontSize: chartFontSize,
        width: 74,
        overflow: 'truncate',
      },
    },
    series: [
      {
        type: 'bar',
        data: ordered.map((item) => item.count),
        barMaxWidth: 10,
        itemStyle: {
          borderRadius: [0, 6, 6, 0],
          color: {
            type: 'linear',
            x: 0,
            y: 0,
            x2: 1,
            y2: 0,
            colorStops: [
              { offset: 0, color: colorStart },
              { offset: 1, color: colorEnd },
            ],
          },
        },
        label: {
          show: true,
          position: 'right',
          color: '#000000',
          fontSize: chartFontSize,
          fontWeight: 600,
        },
      },
    ],
  }
}

const parameterStats = computed<FacetDatum[]>(() => {
  const groups = new Map<
    string,
    { label: string; count: number; bytes: number; sortValue: number }
  >()
  let unknownCount = 0
  let unknownBytes = 0

  for (const model of models.value) {
    const label = modelParameterLabel(model)
    if (!label) {
      unknownCount += 1
      unknownBytes += model.size_bytes
      continue
    }
    const key = label.toLowerCase()
    const current = groups.get(key) ?? {
      label,
      count: 0,
      bytes: 0,
      sortValue: modelParameterB(model),
    }
    current.count += 1
    current.bytes += model.size_bytes
    groups.set(key, current)
  }

  const items: FacetDatum[] = [...groups.entries()]
    .map(([key, value]) => ({
      key,
      label: value.label,
      count: value.count,
      bytes: value.bytes,
      sortValue: value.sortValue,
    }))
    .sort((left, right) => (left.sortValue ?? 0) - (right.sortValue ?? 0))

  if (unknownCount > 0) {
    items.push({
      key: '__unknown__',
      label: '未标注',
      count: unknownCount,
      bytes: unknownBytes,
    })
  }
  return items
})

const sizeBucketDefinitions = [
  { key: 'lt-1', label: '< 1 GB', max: 1 },
  { key: '1-5', label: '1–5 GB', max: 5 },
  { key: '5-20', label: '5–20 GB', max: 20 },
  { key: '20-50', label: '20–50 GB', max: 50 },
  { key: '50-100', label: '50–100 GB', max: 100 },
  { key: 'gte-100', label: '≥ 100 GB', max: Number.POSITIVE_INFINITY },
]

const sizeBucketStats = computed<FacetDatum[]>(() => {
  const buckets = new Map(
    sizeBucketDefinitions.map((definition) => [
      definition.key,
      {
        key: definition.key,
        label: definition.label,
        count: 0,
        bytes: 0,
      },
    ]),
  )

  for (const repository of repositoryEntries.value) {
    if (repository.size_bytes <= 0) continue
    const sizeGB = repository.size_bytes / 1024 ** 3
    const definition =
      sizeBucketDefinitions.find((entry) => sizeGB < entry.max) ??
      sizeBucketDefinitions[sizeBucketDefinitions.length - 1]
    if (!definition) continue
    const bucket = buckets.get(definition.key)
    if (!bucket) continue
    bucket.count += 1
    bucket.bytes += repository.size_bytes
  }

  return [...buckets.values()].filter((bucket) => bucket.count > 0)
})

const statusStats = computed<FacetDatum[]>(() => {
  const counts: Record<ModelStatus, number> = {
    ready: 0,
    uploading: 0,
    failed: 0,
  }
  for (const repository of repositoryEntries.value) {
    counts[repository.status] += 1
  }
  return (Object.keys(statusStyles) as ModelStatus[])
    .map((status) => ({
      key: status,
      label: statusStyles[status].label,
      count: counts[status],
      bytes: 0,
    }))
    .filter((item) => item.count > 0)
})

const datasetStatusStats = computed<FacetDatum[]>(() => {
  const totals: Record<ModelStatus, { count: number; bytes: number }> = {
    ready: { count: 0, bytes: 0 },
    uploading: { count: 0, bytes: 0 },
    failed: { count: 0, bytes: 0 },
  }
  for (const database of databases.value) {
    totals[database.status].count += 1
    totals[database.status].bytes += database.size_bytes
  }
  return (Object.keys(statusStyles) as ModelStatus[])
    .map((status) => ({
      key: status,
      label: statusStyles[status].label,
      count: totals[status].count,
      bytes: totals[status].bytes,
    }))
    .filter((item) => item.count > 0)
})

const taskStats = computed(() =>
  aggregateFacet('tasks', { limit: 7, includeUnknown: true, groupOther: true }),
)
const quantizationStats = computed(() =>
  aggregateFacet('quantizations', { limit: 6, includeUnknown: true, groupOther: true }),
)
const formatStats = computed(() =>
  aggregateFacet('formats', { limit: 6, includeUnknown: true, groupOther: true }),
)
const libraryStats = computed(() =>
  aggregateFacet('libraries', { limit: 6, includeUnknown: true, groupOther: true }),
)
const architectureStats = computed(() =>
  aggregateFacet('architectures', { limit: 8, includeUnknown: false }),
)
const tagStats = computed(() =>
  aggregateFacet('tags', { limit: 10, includeUnknown: false }),
)

const topRepositories = computed(() =>
  [...repositoryEntries.value]
    .sort((left, right) => right.size_bytes - left.size_bytes)
    .slice(0, 8),
)

const namespaceStats = computed<FacetDatum[]>(() => {
  const totals = new Map<string, { count: number; bytes: number }>()
  for (const repository of repositoryEntries.value) {
    const namespace = repoNameParts(repository.name).namespace || '本地仓库'
    const current = totals.get(namespace) ?? { count: 0, bytes: 0 }
    current.count += 1
    current.bytes += repository.size_bytes
    totals.set(namespace, current)
  }
  return [...totals.entries()]
    .map(([namespace, stats]) => ({
      key: namespace,
      label: namespace,
      count: stats.count,
      bytes: stats.bytes,
    }))
    .sort(
      (left, right) =>
        right.count - left.count ||
        right.bytes - left.bytes ||
        left.label.localeCompare(right.label),
    )
    .slice(0, 8)
})

function localDateKey(date: Date): string {
  return [
    date.getFullYear(),
    String(date.getMonth() + 1).padStart(2, '0'),
    String(date.getDate()).padStart(2, '0'),
  ].join('-')
}

const trendStats = computed(() => {
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  const days = Array.from({ length: 14 }, (_, index) => {
    const date = new Date(today)
    date.setDate(today.getDate() - (13 - index))
    return {
      key: localDateKey(date),
      label: `${date.getMonth() + 1}/${date.getDate()}`,
      count: 0,
      bytes: 0,
      modelCount: 0,
      datasetCount: 0,
    }
  })
  const byKey = new Map(days.map((day) => [day.key, day]))

  for (const repository of repositoryEntries.value) {
    const timestamp = new Date(repository.created_at || repository.updated_at)
    if (!Number.isFinite(timestamp.getTime())) continue
    const bucket = byKey.get(localDateKey(timestamp))
    if (!bucket) continue
    bucket.count += 1
    bucket.bytes += repository.size_bytes
    if (repository.kind === 'dataset') {
      bucket.datasetCount += 1
    } else {
      bucket.modelCount += 1
    }
  }
  return days
})

const trendTotalCount = computed(() =>
  trendStats.value.reduce((sum, day) => sum + day.count, 0),
)

const tagCoverage = computed(() =>
  facetDefinitions.map((definition) => {
    if (!models.value.length) {
      return { name: definition.shortLabel, value: 0, count: 0 }
    }
    const count = models.value.filter(
      (model) => facetValues(model, definition.key).length > 0,
    ).length
    return {
      name: definition.shortLabel,
      value: Math.round((count / models.value.length) * 100),
      count,
    }
  }),
)

const scatterModels = computed(() =>
  models.value
    .map((model) => ({
      model,
      parameterB: modelParameterB(model),
      sizeGB: model.size_bytes / 1024 ** 3,
    }))
    .filter((item) => item.parameterB > 0 && item.sizeGB > 0),
)

const taskDonutOption = computed<EChartsOption>(() =>
  donutOption(taskStats.value, {
    centerText: String(models.value.length),
    centerLabel: '件模型',
  }),
)

const parameterBarOption = computed<EChartsOption>(() => {
  if (!parameterStats.value.length) return emptyChartOption('暂无参数规模数据')

  return {
    color: ['#355f59', '#c5a66b'],
    tooltip: {
      ...tooltipBase(),
      trigger: 'axis',
      axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(0,0,0,0.035)' } },
      formatter: (params: unknown) => {
        const list = params as Array<{ dataIndex?: number }>
        const item = parameterStats.value[list[0]?.dataIndex ?? 0]
        if (!item) return ''
        return tooltipHtml(item.label, [
          ['模型数', `${item.count} 件`],
          ['占用空间', formatBytes(item.bytes)],
        ])
      },
    },
    legend: {
      top: 0,
      left: 'center',
      itemWidth: 9,
      itemHeight: 9,
      itemGap: 18,
      textStyle: { color: chartTextColor, fontSize: chartFontSize },
    },
    grid: { left: 26, right: 30, top: 42, bottom: 28, containLabel: true },
    xAxis: {
      type: 'category',
      data: parameterStats.value.map((item) => item.label),
      axisLine: { lineStyle: { color: chartAxisLine } },
      axisTick: { show: false },
      axisLabel: {
        color: chartTextColor,
        fontSize: chartFontSize,
        interval: 0,
        rotate: parameterStats.value.length > 6 ? 24 : 0,
      },
    },
    yAxis: [
      {
        type: 'value',
        name: '模型数',
        minInterval: 1,
        nameGap: 14,
        nameTextStyle: { color: chartTextColor, fontSize: chartFontSize },
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: { color: chartTextColor, fontSize: chartFontSize },
        splitLine: { lineStyle: { color: chartGridLine } },
      },
      {
        type: 'value',
        name: 'GB',
        nameGap: 14,
        nameTextStyle: {
          color: chartTextColor,
          fontSize: chartFontSize,
          align: 'right',
        },
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: { color: chartTextColor, fontSize: chartFontSize },
        splitLine: { show: false },
      },
    ],
    series: [
      {
        name: '模型数',
        type: 'bar',
        barMaxWidth: 32,
        data: parameterStats.value.map((item) => item.count),
        itemStyle: {
          borderRadius: [6, 6, 0, 0],
          color: {
            type: 'linear',
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: '#82a59f' },
              { offset: 1, color: '#355f59' },
            ],
          },
        },
      },
      {
        name: '占用空间',
        type: 'line',
        smooth: true,
        yAxisIndex: 1,
        symbol: 'circle',
        symbolSize: 7,
        lineStyle: { width: 2, color: '#c5a66b' },
        itemStyle: { color: '#c5a66b', borderColor: '#ffffff', borderWidth: 2 },
        areaStyle: { color: 'rgba(197, 166, 107, 0.12)' },
        data: parameterStats.value.map((item) =>
          Number((item.bytes / 1024 ** 3).toFixed(2)),
        ),
      },
    ],
  }
})

const trendOption = computed<EChartsOption>(() => {
  if (!trendTotalCount.value) return emptyChartOption('最近 14 天暂无新增仓库')

  return {
    color: ['#355f59', '#c5a66b', '#4e5a57'],
    tooltip: {
      ...tooltipBase(),
      trigger: 'axis',
      axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(0,0,0,0.035)' } },
      formatter: (params: unknown) => {
        const list = params as Array<{ dataIndex?: number }>
        const day = trendStats.value[list[0]?.dataIndex ?? 0]
        if (!day) return ''
        return tooltipHtml(day.label, [
          ['新增模型', `${day.modelCount} 件`],
          ['新增数据集', `${day.datasetCount} 件`],
          ['新增占用', formatBytes(day.bytes)],
        ])
      },
    },
    legend: {
      top: 0,
      right: 0,
      itemWidth: 9,
      itemHeight: 9,
      textStyle: { color: chartTextColor, fontSize: chartFontSize },
    },
    grid: { left: 26, right: 30, top: 42, bottom: 26, containLabel: true },
    xAxis: {
      type: 'category',
      data: trendStats.value.map((day) => day.label),
      boundaryGap: true,
      axisLine: { lineStyle: { color: chartAxisLine } },
      axisTick: { show: false },
      axisLabel: {
        color: chartTextColor,
        fontSize: chartFontSize,
        interval: 1,
      },
    },
    yAxis: [
      {
        type: 'value',
        minInterval: 1,
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: { color: chartTextColor, fontSize: chartFontSize },
        splitLine: { lineStyle: { color: chartGridLine } },
      },
      {
        type: 'value',
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: {
          color: chartTextColor,
          fontSize: chartFontSize,
          formatter: (value: number) => `${value}G`,
        },
        splitLine: { show: false },
      },
    ],
    series: [
      {
        name: '新增模型',
        type: 'bar',
        stack: 'count',
        barMaxWidth: 14,
        data: trendStats.value.map((day) => day.modelCount),
        itemStyle: {
          borderRadius: [0, 0, 4, 4],
          color: {
            type: 'linear',
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: '#82a59f' },
              { offset: 1, color: '#355f59' },
            ],
          },
        },
      },
      {
        name: '新增数据集',
        type: 'bar',
        stack: 'count',
        barMaxWidth: 14,
        data: trendStats.value.map((day) => day.datasetCount),
        itemStyle: {
          borderRadius: [4, 4, 0, 0],
          color: {
            type: 'linear',
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: '#d2bb84' },
              { offset: 1, color: '#c5a66b' },
            ],
          },
        },
      },
      {
        name: '新增占用',
        type: 'line',
        smooth: true,
        yAxisIndex: 1,
        symbol: 'circle',
        symbolSize: 6,
        lineStyle: { width: 2, color: '#4e5a57' },
        itemStyle: { color: '#4e5a57', borderColor: '#ffffff', borderWidth: 2 },
        areaStyle: { color: 'rgba(78, 90, 87, 0.1)' },
        data: trendStats.value.map((day) => Number((day.bytes / 1024 ** 3).toFixed(2))),
      },
    ],
  }
})

const statusDonutOption = computed<EChartsOption>(() => {
  if (!statusStats.value.length) return emptyChartOption('暂无仓库状态数据')
  const colors = statusStats.value.map(
    (item) => statusStyles[item.key as ModelStatus]?.color ?? '#355f59',
  )
  return {
    color: colors,
    tooltip: {
      ...tooltipBase(),
      trigger: 'item',
      formatter: (params: unknown) => {
        const parameter = params as { name?: string; value?: number; percent?: number }
        return tooltipHtml(parameter.name ?? '', [
          ['仓库数', `${parameter.value ?? 0} 件`],
          ['占比', `${parameter.percent ?? 0}%`],
        ])
      },
    },
    legend: {
      bottom: 0,
      left: 'center',
      icon: 'circle',
      itemWidth: 7,
      itemHeight: 7,
      textStyle: { color: chartTextColor, fontSize: chartFontSize },
    },
    series: [
      {
        type: 'pie',
        radius: ['52%', '73%'],
        center: ['50%', '43%'],
        startAngle: 100,
        minAngle: 4,
        label: { show: false },
        labelLine: { show: false },
        itemStyle: {
          borderColor: '#ffffff',
          borderWidth: 2,
          borderRadius: 5,
        },
        data: statusStats.value.map((item) => ({ name: item.label, value: item.count })),
      },
      centerTextSeries(
        String(repositoryEntries.value.length),
        '件仓库',
        ['50%', '43%'],
      ),
    ],
  }
})

const datasetStatusOption = computed<EChartsOption>(() => {
  if (!datasetStatusStats.value.length) {
    return emptyChartOption('暂无数据集状态数据')
  }
  const colors = datasetStatusStats.value.map(
    (item) => statusStyles[item.key as ModelStatus]?.color ?? '#355f59',
  )
  return donutOption(datasetStatusStats.value, {
    centerText: String(databases.value.length),
    centerLabel: '个数据集',
    entityLabel: '数据集',
    colors,
  })
})

const coverageRadarOption = computed<EChartsOption>(() => {
  if (!models.value.length) return emptyChartOption('暂无标签覆盖数据')
  return {
    tooltip: {
      ...tooltipBase(),
      trigger: 'item',
      formatter: () =>
        tooltipHtml(
          '标签覆盖度',
          tagCoverage.value.map((item) => [
            item.name,
            `${item.value}% · ${item.count}/${models.value.length}`,
          ]),
        ),
    },
    radar: {
      center: ['50%', '52%'],
      radius: '66%',
      splitNumber: 4,
      shape: 'polygon',
      indicator: tagCoverage.value.map((item) => ({
        name: item.name,
        max: 100,
      })),
      axisName: { color: '#525252', fontSize: chartFontSize },
      axisLine: { lineStyle: { color: 'rgba(0, 0, 0, 0.14)' } },
      splitLine: { lineStyle: { color: 'rgba(0, 0, 0, 0.09)' } },
      splitArea: {
        areaStyle: {
          color: ['rgba(0,0,0,0.012)', 'rgba(0,0,0,0.03)'],
        },
      },
    },
    series: [
      {
        type: 'radar',
        symbol: 'circle',
        symbolSize: 5,
        lineStyle: { color: '#355f59', width: 2 },
        itemStyle: { color: '#355f59' },
        areaStyle: { color: 'rgba(53, 95, 89, 0.24)' },
        data: [
          {
            name: '标签覆盖率',
            value: tagCoverage.value.map((item) => item.value),
          },
        ],
      },
    ],
  }
})

const scatterOption = computed<EChartsOption>(() => {
  if (!scatterModels.value.length) return emptyChartOption('暂无参数与体积关联数据')

  return {
    tooltip: {
      ...tooltipBase(),
      trigger: 'item',
      formatter: (params: unknown) => {
        const parameter = params as {
          name?: string
          seriesName?: string
          value?: number[]
        }
        const values = Array.isArray(parameter.value) ? parameter.value : []
        return tooltipHtml(parameter.name ?? '', [
          ['状态', parameter.seriesName ?? '—'],
          ['参数规模', `${values[0] ?? 0}B`],
          ['占用空间', `${Number(values[1] ?? 0).toFixed(2)} GB`],
          ['文件数量', `${values[2] ?? 0} 个`],
        ])
      },
    },
    legend: {
      top: 0,
      right: 0,
      icon: 'circle',
      itemWidth: 8,
      itemHeight: 8,
      textStyle: { color: chartTextColor, fontSize: chartFontSize },
    },
    grid: { left: 46, right: 18, top: 42, bottom: 36, containLabel: true },
    xAxis: {
      type: 'value',
      name: '参数规模（B）',
      nameLocation: 'middle',
      nameGap: 24,
      nameTextStyle: { color: chartTextColor, fontSize: chartFontSize },
      scale: true,
      axisLine: { lineStyle: { color: chartAxisLine } },
      axisTick: { show: false },
      axisLabel: {
        color: chartTextColor,
        fontSize: chartFontSize,
        formatter: (value: number) => `${value}B`,
      },
      splitLine: { lineStyle: { color: chartGridLine } },
    },
    yAxis: {
      type: 'value',
      name: '占用空间（GB）',
      nameTextStyle: { color: chartTextColor, fontSize: chartFontSize },
      scale: true,
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: {
        color: chartTextColor,
        fontSize: chartFontSize,
        formatter: (value: number) => `${value}G`,
      },
      splitLine: { lineStyle: { color: chartGridLine } },
    },
    series: (Object.keys(statusStyles) as ModelStatus[])
      .map((status) => {
        const meta = statusStyles[status]
        return {
          name: meta.label,
          type: 'scatter' as const,
          symbol: 'circle',
          data: scatterModels.value
            .filter((item) => item.model.status === status)
            .map((item) => ({
              name: item.model.name,
              value: [item.parameterB, Number(item.sizeGB.toFixed(2)), item.model.file_count],
              symbolSize: Math.max(12, Math.min(36, 10 + Math.sqrt(item.model.file_count) * 3.2)),
            })),
          itemStyle: {
            color: meta.color,
            opacity: 0.82,
            borderColor: '#ffffff',
            borderWidth: 2,
          },
          emphasis: {
            scale: 1.12,
            itemStyle: { opacity: 1, shadowBlur: 18, shadowColor: meta.color },
          },
        }
      })
      .filter((series) => series.data.length > 0),
  }
})

const topRepositoriesOption = computed<EChartsOption>(() => {
  if (!topRepositories.value.length) return emptyChartOption('暂无仓库存储数据')
  const ordered = [...topRepositories.value].reverse()

  return {
    tooltip: {
      ...tooltipBase(),
      trigger: 'axis',
      axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(0,0,0,0.035)' } },
      formatter: (params: unknown) => {
        const list = params as Array<{ dataIndex?: number }>
        const repository = ordered[list[0]?.dataIndex ?? 0]
        if (!repository) return ''
        return tooltipHtml(repository.name, [
          ['类型', repository.kind === 'dataset' ? '数据集' : '模型'],
          ['占用空间', formatBytes(repository.size_bytes)],
          ['文件数量', `${repository.file_count} 个`],
          ['状态', statusStyles[repository.status]?.label ?? repository.status],
        ])
      },
    },
    grid: { left: 92, right: 14, top: 6, bottom: 26, containLabel: false },
    xAxis: {
      type: 'value',
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: {
        color: chartTextColor,
        fontSize: chartFontSize,
        formatter: (value: number) => formatBytes(value),
      },
      splitLine: { lineStyle: { color: chartGridLine } },
    },
    yAxis: {
      type: 'category',
      data: ordered.map((repository) => repository.name),
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: {
        color: '#525252',
        fontSize: chartFontSize,
        width: 80,
        overflow: 'truncate',
      },
    },
    series: [
      {
        type: 'bar',
        data: ordered.map((repository) => repository.size_bytes),
        barMaxWidth: 15,
        itemStyle: {
          borderRadius: [0, 6, 6, 0],
          color: {
            type: 'linear',
            x: 0,
            y: 0,
            x2: 1,
            y2: 0,
            colorStops: [
              { offset: 0, color: '#82a59f' },
              { offset: 1, color: '#355f59' },
            ],
          },
        },
      },
    ],
  }
})

const architectureOption = computed<EChartsOption>(() =>
  horizontalFacetOption(architectureStats.value, '#6f918b', '#355f59'),
)
const sizeBucketOption = computed<EChartsOption>(() =>
  horizontalFacetOption(sizeBucketStats.value, '#c5a66b', '#8f6c54', {
    entityLabel: '仓库',
    emptyMessage: '暂无仓库体积数据',
  }),
)
const tagOption = computed<EChartsOption>(() =>
  horizontalFacetOption(tagStats.value, '#7e8b87', '#4e5a57'),
)
const namespaceOption = computed<EChartsOption>(() =>
  horizontalFacetOption(namespaceStats.value, '#5d7a69', '#91a7a3', {
    entityLabel: '仓库',
    emptyMessage: '暂无仓库命名空间数据',
  }),
)

const quantizationOption = computed<EChartsOption>(() =>
  horizontalFacetOption(quantizationStats.value, '#c5a66b', '#8f6c54'),
)
const formatOption = computed<EChartsOption>(() =>
  horizontalFacetOption(formatStats.value, '#6f918b', '#355f59'),
)
const libraryOption = computed<EChartsOption>(() =>
  horizontalFacetOption(libraryStats.value, '#7e8b87', '#4e5a57'),
)

const chartPanels = computed<ChartPanel[]>(() => [
  {
    id: 'parameters',
    title: '模型参数规模与存储',
    span: 6,
    option: parameterBarOption.value,
  },
  {
    id: 'trend',
    title: '上传趋势',
    span: 6,
    option: trendOption.value,
  },
  {
    id: 'scatter',
    title: '参数规模 × 占用空间',
    span: 5,
    option: scatterOption.value,
  },
  {
    id: 'coverage',
    title: '标签覆盖度',
    span: 2,
    option: coverageRadarOption.value,
  },
  {
    id: 'tasks',
    title: '模型任务分布',
    span: 2,
    option: taskDonutOption.value,
  },
  {
    id: 'status',
    title: '仓库状态',
    span: 3,
    option: statusDonutOption.value,
  },
  {
    id: 'top-repositories',
    title: '存储占用 Top 8',
    span: 4,
    option: topRepositoriesOption.value,
  },
  {
    id: 'architectures',
    title: '模型架构特征',
    span: 4,
    option: architectureOption.value,
  },
  {
    id: 'quantizations',
    title: '量化 / 精度分布',
    span: 2,
    option: quantizationOption.value,
  },
  {
    id: 'formats',
    title: '文件格式分布',
    span: 2,
    option: formatOption.value,
  },
  {
    id: 'libraries',
    title: '推理库分布',
    span: 2,
    option: libraryOption.value,
  },
  {
    id: 'model-size',
    title: '仓库体积分布',
    span: 2,
    option: sizeBucketOption.value,
  },
  {
    id: 'datasets',
    title: '数据集状态',
    span: 2,
    option: datasetStatusOption.value,
  },
  {
    id: 'tags',
    title: '高频模型标签',
    span: 3,
    option: tagOption.value,
  },
  {
    id: 'namespaces',
    title: '仓库命名空间分布',
    span: 3,
    option: namespaceOption.value,
  },
])
</script>

<template>
  <div
    class="dashboard-surface flex min-h-0 flex-1 flex-col overflow-hidden p-3 text-ink sm:p-4 lg:p-5"
  >
    <section
      class="dashboard-chart-grid grid min-h-0 flex-1 gap-2.5"
      aria-label="仓库存储数据图表"
    >
      <article
        v-for="panel in chartPanels"
        :key="panel.id"
        class="flex min-h-0 min-w-0 flex-col overflow-hidden rounded-xl border border-ink/10 bg-surface/90 p-2 shadow-[0_12px_28px_-24px_rgba(0,0,0,0.16)]"
        :class="spanClasses[panel.span] ?? ''"
      >
        <h2 class="shrink-0 truncate font-display text-sm font-bold tracking-[-0.01em] text-ink">
          {{ panel.title }}
        </h2>
        <div class="relative min-h-0 flex-1">
          <EChart :option="panel.option" class="absolute inset-0" />
        </div>
      </article>
    </section>
  </div>
</template>

<style scoped>
.dashboard-surface {
  background-color: #ffffff;
}

.dashboard-chart-grid {
  grid-template-columns: repeat(2, minmax(0, 1fr));
  grid-template-rows: repeat(8, minmax(0, 1fr));
}

@media (min-width: 640px) {
  .dashboard-chart-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
    grid-template-rows: repeat(5, minmax(0, 1fr));
  }
}

@media (min-width: 1280px) {
  .dashboard-chart-grid {
    grid-template-columns: repeat(12, minmax(0, 1fr));
    grid-template-rows: 1.35fr 1.1fr 0.95fr 0.85fr;
  }
}
</style>
