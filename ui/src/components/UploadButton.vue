<script setup lang="ts">
import { ref } from 'vue'

import { useYunzhai } from '@/composables/useYunzhai'

import AppIcon from './AppIcon.vue'

defineOptions({ inheritAttrs: false })

const { uploadState, uploadFolder } = useYunzhai()
const folderInput = ref<HTMLInputElement | null>(null)

function openFolderPicker() {
  if (!uploadState.active) folderInput.value?.click()
}

function handleFolderSelected(event: Event) {
  const input = event.target as HTMLInputElement
  const files = Array.from(input.files ?? [])
  input.value = ''
  void uploadFolder(files)
}
</script>

<template>
  <button type="button" v-bind="$attrs" :disabled="uploadState.active" @click="openFolderPicker">
    <slot>
      <AppIcon name="upload" class="h-4 w-4" />
      {{ uploadState.active ? '正在上传' : '上传模型' }}
    </slot>
  </button>
  <input
    ref="folderInput"
    type="file"
    webkitdirectory
    multiple
    class="hidden"
    aria-hidden="true"
    @change="handleFolderSelected"
  />
</template>

