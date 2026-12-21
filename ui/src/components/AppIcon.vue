<script setup lang="ts">
import { computed } from 'vue'

import { iconPaths } from '@/icons/paths'

const props = defineProps<{
  name: string
}>()

const path = computed(() => iconPaths[props.name] ?? '')
</script>

<template>
  <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
    <path
      :d="path"
      stroke="currentColor"
      stroke-width="1.8"
      stroke-linecap="round"
      stroke-linejoin="round"
    />
  </svg>
</template>

