<script setup lang="ts">
import { RouterLink } from 'vue-router'

import type { ModelRecord } from '@/types/yunzhai'
import {
  formatBytes,
  formatTime,
  monogram,
  repoNameParts,
  statusClass,
  statusDotClass,
  statusLabel,
} from '@/utils/format'

import AppIcon from './AppIcon.vue'

defineProps<{
  items: ModelRecord[]
  loading?: boolean
}>()

function modelTags(model: ModelRecord): string[] {
  const facets = model.facets
  if (!facets) return model.tags ?? []
  return [
    ...new Set([
      ...(facets.tasks ?? []),
      ...(facets.architectures ?? []),
      ...(facets.quantizations ?? []),
      ...(facets.formats ?? []),
      ...(facets.libraries ?? []),
      ...(facets.tags ?? []),
    ]),
  ]
}

function parameterLabel(model: ModelRecord): string {
  const value = model.facets?.parameter_sizes?.[0]
  if (!value) return ''
  return value
    .replace(/^(\d+)x/i, '$1x')
    .replace(/(\d+(?:\.\d+)?)([bmt])$/i, (_, number: string, unit: string) => {
      return `${number}${unit.toUpperCase()}`
    })
}

const tagLabels: Record<string, string> = {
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
  gguf: 'GGUF',
  onnx: 'ONNX',
  pytorch: 'PyTorch',
  safetensors: 'Safetensors',
  tensorflow: 'TensorFlow',
}

function tagLabel(tag: string): string {
  if (tagLabels[tag]) return tagLabels[tag]
  if (
    /^(q\d|iq|mxfp|nvfp)/.test(tag) ||
    ['awq', 'bf16', 'fp16', 'fp32', 'fp8', 'gptq', 'int4', 'int8'].includes(tag)
  ) {
    return tag.toUpperCase()
  }
  return tag
}
</script>

<template>
  <div v-if="loading" class="grid gap-3 md:grid-cols-2" aria-label="正在加载模型列表">
    <div
      v-for="index in 6"
      :key="index"
      class="min-h-[172px] animate-pulse rounded-2xl border border-ink/8 bg-surface p-4"
    >
      <div class="flex items-start gap-3">
        <span class="h-10 w-10 shrink-0 rounded-xl bg-ink/5" />
        <div class="min-w-0 flex-1 space-y-2">
          <span class="block h-4 w-2/3 rounded bg-ink/5" />
          <span class="block h-3 w-4/5 rounded bg-ink/5" />
        </div>
      </div>
      <div class="mt-4 flex gap-1.5">
        <span class="h-6 w-20 rounded-md bg-ink/5" />
        <span class="h-6 w-16 rounded-md bg-ink/5" />
      </div>
      <div class="mt-5 h-3 w-full rounded bg-ink/5" />
    </div>
  </div>

  <div v-else-if="items.length" class="grid gap-3 md:grid-cols-2">
    <RouterLink
      v-for="model in items"
      :key="model.id"
      :to="{ name: 'model-detail', params: { modelId: model.id } }"
      class="group flex h-full min-h-[172px] min-w-0 flex-col rounded-2xl border border-ink/10 bg-surface p-4 transition duration-200 hover:border-jade/35 hover:shadow-[0_18px_38px_-32px_rgba(0,0,0,0.55)]"
      :aria-label="`打开模型 ${model.name}`"
    >
      <div class="flex min-w-0 items-start gap-3.5">
        <span
          class="grid h-10 w-10 shrink-0 place-items-center rounded-xl border border-jade/20 bg-jade-light font-display text-base font-bold text-jade transition group-hover:scale-105"
        >
          {{ monogram(model.name) }}
        </span>

        <div class="min-w-0 flex-1">
          <div class="flex min-w-0 items-center gap-2">
            <h2
              class="min-w-0 flex-1 truncate text-[14px] font-semibold tracking-[-0.01em] text-ink"
              :title="model.name"
            >
              <span v-if="repoNameParts(model.name).namespace" class="text-ink-soft/70">
                {{ repoNameParts(model.name).namespace }}/
              </span>
              <span>{{ repoNameParts(model.name).repository }}</span>
            </h2>
            <div class="flex shrink-0 items-center gap-1.5">
              <span
                v-if="parameterLabel(model)"
                class="rounded-md bg-elevated px-2 py-1 font-mono text-[10px] font-bold text-white"
              >
                {{ parameterLabel(model) }}
              </span>
              <span
                v-if="model.status !== 'ready'"
                class="inline-flex items-center gap-1 rounded-full px-2 py-1 text-[9px] font-bold"
                :class="statusClass(model.status)"
              >
                <span class="h-1 w-1 rounded-full" :class="statusDotClass(model.status)" />
                {{ statusLabel(model.status) }}
              </span>
            </div>
          </div>

          <p
            v-if="model.status === 'failed' && model.error"
            class="mt-2 line-clamp-2 text-[10px] leading-4 text-red-700"
          >
            {{ model.error }}
          </p>
          <p
            v-else
            class="mt-1.5 truncate text-[10px] text-ink-soft"
            :title="model.source_folder"
          >
            {{ model.source_folder }}
          </p>
        </div>
      </div>

      <div v-if="modelTags(model).length" class="mt-4 flex flex-wrap items-center gap-1.5">
        <span
          v-for="tag in modelTags(model).slice(0, 4)"
          :key="tag"
          class="max-w-full truncate rounded-md border border-ink/8 bg-black/[0.04] px-2 py-1 text-[10px] font-medium text-ink-soft"
          :title="tag"
        >
          {{ tagLabel(tag) }}
        </span>
        <span
          v-if="modelTags(model).length > 4"
          class="rounded-md px-1.5 py-1 text-[10px] font-semibold text-ink-soft/70"
        >
          +{{ modelTags(model).length - 4 }}
        </span>
      </div>
      <p
        v-else-if="!parameterLabel(model)"
        class="mt-4 text-[10px] text-ink-soft/55"
      >
        暂无分类标签
      </p>

      <div class="mt-auto flex items-center justify-between gap-3 border-t border-ink/8 pt-3">
        <span class="min-w-0 truncate text-[10px] text-ink-soft">
          {{ model.file_count }} 个文件 · {{ formatBytes(model.size_bytes) }} · 更新于
          {{ formatTime(model.updated_at) }}
        </span>
        <AppIcon
          name="arrowRight"
          class="h-3.5 w-3.5 shrink-0 text-ink-soft/45 transition group-hover:translate-x-0.5 group-hover:text-jade"
        />
      </div>
    </RouterLink>
  </div>

  <slot v-else name="empty" />
</template>
