<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'

import { createMarkdownFragment } from '@/utils/markdown'

const props = defineProps<{
  source: string
  modelId: string
  resourceType?: 'model' | 'database'
}>()

const container = ref<HTMLDivElement | null>(null)

function renderMarkdown() {
  if (!container.value) return
  const fragment = createMarkdownFragment(
    props.source,
    props.modelId,
    props.resourceType ?? 'model',
  )
  container.value.replaceChildren(fragment)
}

onMounted(renderMarkdown)

watch(
  () => [props.source, props.modelId, props.resourceType],
  () => renderMarkdown(),
  { flush: 'post' },
)
</script>

<template>
  <div ref="container" class="markdown-body" />
</template>
