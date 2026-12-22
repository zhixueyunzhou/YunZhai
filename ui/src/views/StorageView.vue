<script setup lang="ts">
import AppIcon from '@/components/AppIcon.vue'
import { useClipboard } from '@/composables/useClipboard'
import { useYunzhai } from '@/composables/useYunzhai'
import { formatBytes } from '@/utils/format'

const {
  models,
  health,
  loading,
  readyCount,
  totalBytes,
  totalFiles,
  bucketName,
  s3Connected,
  mongoConnected,
  refreshAll,
} = useYunzhai()

const { copiedTarget, copy } = useClipboard()

function copyBucketEndpoint() {
  void copy(`s3://${bucketName.value}`, 'endpoint', 'S3 桶地址已复制')
}

function copyRootPrefix() {
  void copy(`s3://${bucketName.value}/models/`, 'root-prefix', '模型存储根路径已复制')
}
</script>

<template>
  <div class="space-y-5">
    <section class="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <p class="text-[11px] font-semibold text-jade">对象存储 · 私有化部署</p>
        <h1 class="mt-2 font-display text-3xl font-bold tracking-[-0.03em] text-ink sm:text-[34px]">
          存储管理
        </h1>
        <p class="mt-2 text-sm text-ink-soft">查看 RustFS 连接状态、桶信息与模型对象布局。</p>
      </div>

      <button
        type="button"
        class="inline-flex items-center gap-2 self-start rounded-xl border border-ink/10 bg-surface px-4 py-2.5 text-xs font-semibold text-ink transition hover:border-ink/20 hover:bg-black/[0.03] disabled:opacity-50 sm:self-auto"
        :disabled="loading"
        @click="refreshAll(true)"
      >
        <AppIcon name="refresh" class="h-4 w-4 text-ink-soft" />
        检查连接
      </button>
    </section>

    <div class="grid gap-5 xl:grid-cols-[minmax(0,1.45fr)_minmax(320px,0.75fr)]">
      <section
        class="rounded-[22px] border border-ink/10 bg-surface p-5 shadow-[0_16px_45px_-34px_rgba(0,0,0,0.55)] sm:p-6"
      >
        <div class="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <div class="flex items-center gap-2">
              <span
                class="h-2 w-2 rounded-full"
                :class="s3Connected ? 'bg-jade' : 'bg-seal'"
              />
              <h2 class="font-display text-xl font-bold tracking-[-0.02em]">
                RustFS 连接
              </h2>
            </div>
            <p class="mt-1 text-xs text-ink-soft">S3 兼容接口，按路径方式访问存储桶</p>
          </div>
          <span
            class="inline-flex self-start items-center gap-1.5 rounded-full px-2.5 py-1.5 text-[10px] font-bold"
            :class="s3Connected ? 'bg-jade-light text-jade' : 'bg-red-50 text-red-700'"
          >
            {{ s3Connected ? '连接正常' : '连接异常' }}
          </span>
        </div>

        <div class="mt-6 grid gap-3 sm:grid-cols-2">
          <div class="rounded-2xl border border-ink/10 bg-black/[0.03] p-4">
            <p class="text-[9px] font-bold uppercase tracking-[0.14em] text-ink-soft/65">
              S3 Endpoint
            </p>
            <p class="mt-2 truncate font-mono text-xs font-semibold text-ink">
              {{ health?.s3.endpoint || '等待后端连接' }}
            </p>
          </div>
          <div class="rounded-2xl border border-ink/10 bg-black/[0.03] p-4">
            <p class="text-[9px] font-bold uppercase tracking-[0.14em] text-ink-soft/65">
              Mongo Database
            </p>
            <p class="mt-2 flex items-center gap-2 text-xs font-semibold text-ink">
              <span
                class="h-1.5 w-1.5 rounded-full"
                :class="mongoConnected ? 'bg-jade' : 'bg-seal'"
              />
              {{ mongoConnected ? '元数据库运行正常' : '元数据库连接异常' }}
            </p>
          </div>
        </div>

        <div class="mt-4 rounded-xl border border-ink/10 bg-black/[0.03] p-3.5">
          <div class="flex items-center justify-between gap-3">
            <div class="min-w-0">
              <p class="text-[9px] font-bold uppercase tracking-[0.14em] text-ink-soft/65">
                S3 Bucket
              </p>
              <p class="mt-1 truncate font-mono text-[11px] text-ink">s3://{{ bucketName }}</p>
            </div>
            <button
              type="button"
              class="grid h-8 w-8 shrink-0 place-items-center rounded-lg border border-ink/10 bg-surface text-ink-soft transition hover:text-ink"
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
      </section>

      <section
        class="rounded-[22px] border border-ink/10 bg-surface p-5 shadow-[0_16px_45px_-34px_rgba(0,0,0,0.55)] sm:p-6"
      >
        <h2 class="font-display text-xl font-bold tracking-[-0.02em]">仓储存量</h2>
        <p class="mt-1 text-xs text-ink-soft">当前由 YunZhai 管理的模型文件</p>

        <div class="mt-6 grid grid-cols-3 gap-3">
          <div class="rounded-2xl bg-paper p-3.5 text-center">
            <p class="font-display text-2xl font-bold text-ink">{{ readyCount }}</p>
            <p class="mt-1 text-[9px] text-ink-soft">模型</p>
          </div>
          <div class="rounded-2xl bg-paper p-3.5 text-center">
            <p class="font-display text-2xl font-bold text-ink">{{ totalFiles }}</p>
            <p class="mt-1 text-[9px] text-ink-soft">文件</p>
          </div>
          <div class="rounded-2xl bg-paper p-3.5 text-center">
            <p class="font-display text-lg font-bold text-ink">{{ formatBytes(totalBytes) }}</p>
            <p class="mt-1 text-[9px] text-ink-soft">占用</p>
          </div>
        </div>

        <p class="mt-5 border-t border-ink/8 pt-4 text-[10px] leading-5 text-ink-soft">
          共记录 {{ models.length }} 件模型。当前版本不读取桶内未登记的散落对象。
        </p>
      </section>
    </div>

    <section
      class="overflow-hidden rounded-[22px] border border-ink/10 bg-surface p-5 text-ink shadow-card sm:p-6"
    >
      <div class="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <div
            class="flex items-center gap-2 text-[10px] font-bold uppercase tracking-[0.16em] text-jade"
          >
            <AppIcon name="folder" class="h-3.5 w-3.5" />
            S3 Layout
          </div>
          <h2 class="mt-2 font-display text-lg font-bold">对象存储结构</h2>
        </div>
        <button
          type="button"
          class="self-start rounded-lg border border-black/10 px-3 py-2 text-[10px] font-semibold text-black/70 transition hover:bg-black/5 hover:text-black"
          @click="copyRootPrefix"
        >
          {{ copiedTarget === 'root-prefix' ? '已复制' : '复制根路径' }}
        </button>
      </div>

      <div
        class="mt-5 rounded-xl border border-black/10 bg-paper p-4 font-mono text-[11px] leading-7 sm:p-5"
      >
        <p class="text-black/60">s3://{{ bucketName }}/</p>
        <p class="pl-3 text-black/90">└── models/</p>
        <p class="pl-6 text-black/55">└── &lt;model-id&gt;/</p>
        <p class="pl-9 text-black/45">├── config.json</p>
        <p class="pl-9 text-black/45">├── tokenizer.json</p>
        <p class="pl-9 text-black/45">└── nested/weights.safetensors</p>
      </div>
      <p class="mt-4 text-[10px] text-black/40">
        CLI 上传时只移除所选根文件夹名称，保留其余相对目录结构。
      </p>
    </section>
  </div>
</template>

