<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

import AppIcon from '@/components/AppIcon.vue'
import ModelTable from '@/components/ModelTable.vue'
import { useClipboard } from '@/composables/useClipboard'
import { useYunzhai } from '@/composables/useYunzhai'
import { buildUploadCommand } from '@/utils/commands'
import { formatBytes } from '@/utils/format'

const {
  models,
  loading,
  readyCount,
  uploadingCount,
  failedCount,
  totalBytes,
  totalFiles,
  bucketName,
  s3Connected,
  mongoConnected,
  publicEndpoint,
  recentModels,
  refreshAll,
} = useYunzhai()

const { copiedTarget, copy } = useClipboard()
const uploadCommand = computed(() =>
  publicEndpoint.value ? buildUploadCommand(publicEndpoint.value) : '正在获取局域网地址...',
)

const stats = computed(() => [
  {
    id: 'models',
    label: '模型仓库',
    value: String(models.value.length),
    unit: '件模型',
    detail: `${readyCount.value} 件已完整存储`,
    icon: 'cube',
    tone: 'bg-[#e7efe9] text-jade',
  },
  {
    id: 'files',
    label: '模型文件',
    value: String(totalFiles.value),
    unit: '个文件',
    detail: `RustFS 桶 ${bucketName.value}`,
    icon: 'folder',
    tone: 'bg-[#f2eddc] text-[#8a7029]',
  },
  {
    id: 'storage',
    label: '已存模型',
    value: formatBytes(totalBytes.value),
    unit: '',
    detail: 'S3 路径前缀 models/',
    icon: 'database',
    tone: 'bg-[#e4eef1] text-[#3e7c8d]',
  },
  {
    id: 'tasks',
    label: '上传任务',
    value: String(uploadingCount.value),
    unit: '个进行中',
    detail: `${readyCount.value} 已完成 · ${failedCount.value} 失败`,
    icon: 'upload',
    tone: 'bg-[#f4e6dc] text-[#b35d3d]',
  },
])

function copyBucketEndpoint() {
  void copy(`s3://${bucketName.value}`, 'endpoint', 'S3 桶地址已复制')
}

function copyUploadCommand() {
  if (!publicEndpoint.value) return
  void copy(uploadCommand.value, 'upload-command', '上传命令已复制')
}
</script>

<template>
  <div class="space-y-5">
    <section class="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <div class="flex items-center gap-2 text-[11px] font-medium text-ink-soft">
          <span
            class="h-1.5 w-1.5 rounded-full"
            :class="s3Connected && mongoConnected ? 'bg-[#3c9a76]' : 'bg-seal'"
          />
          {{ s3Connected && mongoConnected ? '私有模型仓运行正常' : '部分服务连接异常' }}
        </div>
        <h1 class="mt-2 font-display text-3xl font-bold tracking-[-0.03em] text-ink sm:text-[34px]">
          工作台
        </h1>
        <p class="mt-2 text-sm text-ink-soft">模型、文件与存储状态，一屏掌握。</p>
      </div>

      <div class="flex flex-wrap items-center gap-2.5">
        <button
          type="button"
          class="inline-flex items-center gap-2 rounded-xl border border-ink/10 bg-white px-4 py-2.5 text-xs font-semibold text-ink transition hover:border-ink/20 hover:bg-[#fbfbf8] disabled:opacity-50"
          :disabled="loading"
          @click="refreshAll(true)"
        >
          <AppIcon name="refresh" class="h-4 w-4 text-ink-soft" />
          刷新数据
        </button>
        <RouterLink
          :to="{ name: 'upload' }"
          class="inline-flex items-center gap-2 rounded-xl bg-ink px-4 py-2.5 text-xs font-semibold text-white shadow-soft transition hover:-translate-y-0.5 hover:bg-jade-dark"
        >
          <AppIcon name="upload" class="h-4 w-4" />
          上传模型
        </RouterLink>
      </div>
    </section>

    <section class="grid gap-4 sm:grid-cols-2 xl:grid-cols-4" aria-label="数据概览">
      <article
        v-for="stat in stats"
        :key="stat.id"
        class="rounded-[20px] border border-ink/10 bg-white p-5 shadow-[0_12px_35px_-30px_rgba(23,35,29,0.35)] transition duration-300 hover:-translate-y-0.5 hover:border-ink/20"
      >
        <div class="flex items-start justify-between gap-3">
          <p class="text-xs font-medium text-ink-soft">{{ stat.label }}</p>
          <span class="grid h-9 w-9 place-items-center rounded-xl" :class="stat.tone">
            <AppIcon :name="stat.icon" class="h-[18px] w-[18px]" />
          </span>
        </div>
        <div class="mt-4 flex items-baseline gap-2">
          <p class="font-display text-[30px] font-bold leading-none tracking-[-0.035em] text-ink">
            {{ stat.value }}
          </p>
          <span v-if="stat.unit" class="text-[11px] font-medium text-ink-soft">{{ stat.unit }}</span>
        </div>
        <p class="mt-4 border-t border-ink/8 pt-3 text-[11px] text-ink-soft">
          {{ stat.detail }}
        </p>
      </article>
    </section>

    <div class="grid gap-5 xl:grid-cols-[minmax(0,1.65fr)_minmax(330px,0.78fr)]">
      <section
        class="overflow-hidden rounded-[22px] border border-ink/10 bg-white shadow-[0_16px_45px_-34px_rgba(23,35,29,0.35)]"
      >
        <div class="flex items-start justify-between gap-4 border-b border-ink/10 p-5 sm:p-6">
          <div>
            <h2 class="font-display text-xl font-bold tracking-[-0.02em] text-ink">最近上传</h2>
            <p class="mt-1 text-xs text-ink-soft">最新写入私有仓的本地模型</p>
          </div>
          <RouterLink
            :to="{ name: 'models' }"
            class="inline-flex shrink-0 items-center gap-1.5 text-xs font-semibold text-jade transition hover:text-jade-dark"
          >
            查看全部
            <AppIcon name="arrowRight" class="h-3.5 w-3.5" />
          </RouterLink>
        </div>

        <ModelTable :items="recentModels" :loading="loading">
          <template #empty>
            <div class="flex flex-col items-center px-6 py-14 text-center">
              <span class="grid h-12 w-12 place-items-center rounded-2xl bg-paper text-ink-soft">
                <AppIcon name="upload" class="h-5 w-5" />
              </span>
              <h3 class="mt-4 font-display text-lg font-bold">还没有上传模型</h3>
              <p class="mt-1.5 text-xs text-ink-soft">请在终端运行 yunzhai upload 命令上传模型。</p>
              <RouterLink
                :to="{ name: 'models' }"
                class="mt-4 inline-flex items-center gap-2 rounded-lg bg-ink px-4 py-2 text-[11px] font-semibold text-white"
              >
                <AppIcon name="cube" class="h-3.5 w-3.5" />
                查看模型列表
              </RouterLink>
            </div>
          </template>
        </ModelTable>
      </section>

      <aside class="flex flex-col gap-5">
        <section
          class="rounded-[22px] border border-ink/10 bg-white p-5 shadow-[0_16px_45px_-34px_rgba(23,35,29,0.35)] sm:p-6"
        >
          <div class="flex items-start justify-between gap-3">
            <div>
              <h2 class="font-display text-xl font-bold tracking-[-0.02em]">存储仓</h2>
              <p class="mt-1 text-xs text-ink-soft">RustFS · S3 兼容对象存储</p>
            </div>
            <span
              class="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1.5 text-[10px] font-bold"
              :class="s3Connected ? 'bg-jade-light text-jade' : 'bg-[#f5e3df] text-[#a84e3a]'"
            >
              <span
                class="h-1.5 w-1.5 rounded-full"
                :class="s3Connected ? 'bg-jade' : 'bg-seal'"
              />
              {{ s3Connected ? '已连接' : '未连接' }}
            </span>
          </div>

          <div class="mt-6 flex items-center gap-5">
            <div
              class="grid h-[112px] w-[112px] shrink-0 place-items-center rounded-full border-[10px] border-jade-light bg-white text-center"
            >
              <div>
                <p class="font-display text-2xl font-bold leading-none text-ink">S3</p>
                <p class="mt-1 text-[9px] font-medium text-ink-soft">私有模型仓</p>
              </div>
            </div>

            <div class="min-w-0 flex-1 space-y-3">
              <div class="flex items-center justify-between gap-2">
                <span class="text-[11px] text-ink-soft">模型数量</span>
                <span class="text-[11px] font-semibold text-ink">{{ readyCount }} 个</span>
              </div>
              <div class="flex items-center justify-between gap-2">
                <span class="text-[11px] text-ink-soft">文件数量</span>
                <span class="text-[11px] font-semibold text-ink">{{ totalFiles }} 个</span>
              </div>
              <div class="flex items-center justify-between gap-2">
                <span class="text-[11px] text-ink-soft">占用空间</span>
                <span class="text-[11px] font-semibold text-ink">{{ formatBytes(totalBytes) }}</span>
              </div>
            </div>
          </div>

          <div class="mt-6 rounded-xl border border-ink/10 bg-[#fbfbf8] p-3.5">
            <div class="flex items-center justify-between gap-3">
              <div class="min-w-0">
                <p class="text-[9px] font-bold uppercase tracking-[0.14em] text-ink-soft/65">
                  S3 Bucket
                </p>
                <p class="mt-1 truncate font-mono text-[11px] text-ink">s3://{{ bucketName }}</p>
              </div>
              <button
                type="button"
                class="grid h-8 w-8 shrink-0 place-items-center rounded-lg border border-ink/10 bg-white text-ink-soft transition hover:text-ink"
                aria-label="复制 S3 桶地址"
                @click="copyBucketEndpoint"
              >
                <AppIcon
                  :name="copiedTarget === 'endpoint' ? 'check' : 'copy'"
                  class="h-3.5 w-3.5"
                />
              </button>
            </div>
          </div>

          <RouterLink
            :to="{ name: 'storage' }"
            class="mt-4 flex items-center justify-between border-t border-ink/8 pt-4 text-[10px] text-ink-soft transition hover:text-jade"
          >
            <span>查看存储详情</span>
            <AppIcon name="chevronRight" class="h-3.5 w-3.5" />
          </RouterLink>
        </section>

        <section class="overflow-hidden rounded-[22px] bg-[#15251f] p-5 text-white shadow-card sm:p-6">
          <div class="flex items-start justify-between gap-3">
            <div>
              <div
                class="flex items-center gap-2 text-[10px] font-bold uppercase tracking-[0.16em] text-[#90c7b3]"
              >
                <AppIcon name="terminal" class="h-3.5 w-3.5" />
                CLI Upload
              </div>
              <h2 class="mt-2 font-display text-lg font-bold">从终端上传模型</h2>
            </div>
            <button
              type="button"
              class="rounded-lg border border-white/10 px-2.5 py-1.5 text-[10px] font-medium text-white/70 transition hover:bg-white/5 hover:text-white"
              @click="copyUploadCommand"
            >
              {{ copiedTarget === 'upload-command' ? '已复制' : '复制命令' }}
            </button>
          </div>

          <div
            class="mt-4 overflow-x-auto rounded-xl border border-white/10 bg-[#0c1813] p-3.5 font-mono text-[11px] leading-6 text-white/85"
          >
            {{ uploadCommand }}
          </div>

          <p class="mt-4 text-[10px] leading-5 text-white/45">
            浏览器只读模型信息与命令。将命令复制到局域网电脑的终端执行即可上传或下载。
          </p>
          <RouterLink
            :to="{ name: 'upload' }"
            class="mt-4 flex items-center justify-between border-t border-white/10 pt-4 text-[10px] font-semibold text-[#90c7b3] transition hover:text-white"
          >
            <span>打开上传模型页面</span>
            <AppIcon name="chevronRight" class="h-3.5 w-3.5" />
          </RouterLink>
        </section>
      </aside>
    </div>
  </div>
</template>

