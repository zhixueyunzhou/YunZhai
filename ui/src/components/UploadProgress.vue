<script setup lang="ts">
import { useYunzhai } from '@/composables/useYunzhai'

import AppIcon from './AppIcon.vue'

const { uploadState, uploadPercent, clearUploadError } = useYunzhai()
</script>

<template>
  <Transition
    enter-active-class="transition duration-200"
    enter-from-class="translate-y-2 opacity-0"
    enter-to-class="translate-y-0 opacity-100"
    leave-active-class="transition duration-150"
    leave-from-class="translate-y-0 opacity-100"
    leave-to-class="translate-y-2 opacity-0"
  >
    <section
      v-if="uploadState.active || uploadState.error"
      class="mb-5 rounded-[20px] border p-4 shadow-[0_12px_35px_-30px_rgba(23,35,29,0.35)] sm:p-5"
      :class="uploadState.error ? 'border-[#d9aaa0] bg-[#fff8f6]' : 'border-jade/20 bg-white'"
      aria-live="polite"
    >
      <div class="flex items-start gap-3">
        <span
          class="grid h-10 w-10 shrink-0 place-items-center rounded-xl"
          :class="uploadState.error ? 'bg-[#f5e3df] text-[#a84e3a]' : 'bg-jade-light text-jade'"
        >
          <AppIcon :name="uploadState.error ? 'alert' : 'upload'" class="h-5 w-5" />
        </span>
        <div class="min-w-0 flex-1">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div class="min-w-0">
              <p class="truncate text-sm font-semibold text-ink">
                {{
                  uploadState.error
                    ? `“${uploadState.modelName}”上传失败`
                    : `正在上传“${uploadState.modelName}”`
                }}
              </p>
              <p class="mt-1 truncate text-[11px] text-ink-soft">
                {{
                  uploadState.error
                    ? uploadState.error
                    : `${uploadState.currentIndex}/${uploadState.totalFiles} · ${uploadState.currentFile || '准备文件'}`
                }}
              </p>
            </div>
            <span v-if="!uploadState.error" class="font-mono text-xs font-bold text-jade">
              {{ uploadPercent }}%
            </span>
            <button
              v-else
              type="button"
              class="rounded-lg border border-ink/10 bg-white px-3 py-1.5 text-[10px] font-semibold text-ink"
              @click="clearUploadError"
            >
              关闭提示
            </button>
          </div>
          <div v-if="!uploadState.error" class="mt-3 h-2 overflow-hidden rounded-full bg-ink/5">
            <div
              class="h-full rounded-full bg-jade transition-all duration-200"
              :style="{ width: `${uploadPercent}%` }"
            />
          </div>
        </div>
      </div>
    </section>
  </Transition>
</template>

