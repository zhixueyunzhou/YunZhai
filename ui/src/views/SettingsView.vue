<script setup lang="ts">
import AppIcon from '@/components/AppIcon.vue'
import { useYunzhai } from '@/composables/useYunzhai'

const { health, loading, bucketName, mongoConnected, s3Connected, refreshAll } = useYunzhai()
</script>

<template>
  <div class="space-y-5">
    <section class="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <p class="text-[11px] font-medium text-ink-soft">系统 · 运行配置</p>
        <h1 class="mt-2 font-display text-3xl font-bold tracking-[-0.03em] text-ink sm:text-[34px]">
          系统设置
        </h1>
        <p class="mt-2 text-sm text-ink-soft">查看当前运行配置，并为后续设置项保留独立入口。</p>
      </div>

      <button
        type="button"
        class="inline-flex items-center gap-2 self-start rounded-xl border border-ink/10 bg-white px-4 py-2.5 text-xs font-semibold text-ink transition hover:border-ink/20 hover:bg-[#fbfbf8] disabled:opacity-50 sm:self-auto"
        :disabled="loading"
        @click="refreshAll(true)"
      >
        <AppIcon name="refresh" class="h-4 w-4 text-ink-soft" />
        刷新状态
      </button>
    </section>

    <section class="grid gap-4 lg:grid-cols-3">
      <article class="rounded-[20px] border border-ink/10 bg-white p-5">
        <div class="flex items-start justify-between gap-3">
          <div>
            <p class="text-[10px] font-bold uppercase tracking-[0.14em] text-ink-soft/65">
              Object Storage
            </p>
            <h2 class="mt-2 font-display text-lg font-bold">RustFS</h2>
          </div>
          <span class="h-2 w-2 rounded-full" :class="s3Connected ? 'bg-[#3c9a76]' : 'bg-seal'" />
        </div>
        <p class="mt-4 truncate font-mono text-[11px] text-ink">s3://{{ bucketName }}</p>
        <p class="mt-2 truncate text-[10px] text-ink-soft">
          {{ health?.s3.endpoint || '等待连接' }}
        </p>
      </article>

      <article class="rounded-[20px] border border-ink/10 bg-white p-5">
        <div class="flex items-start justify-between gap-3">
          <div>
            <p class="text-[10px] font-bold uppercase tracking-[0.14em] text-ink-soft/65">
              Metadata
            </p>
            <h2 class="mt-2 font-display text-lg font-bold">MongoDB</h2>
          </div>
          <span class="h-2 w-2 rounded-full" :class="mongoConnected ? 'bg-[#3c9a76]' : 'bg-seal'" />
        </div>
        <p class="mt-4 text-[11px] font-semibold text-ink">
          {{ mongoConnected ? '连接正常' : '连接异常' }}
        </p>
        <p class="mt-2 text-[10px] text-ink-soft">模型与文件元数据存储</p>
      </article>

      <article class="rounded-[20px] border border-ink/10 bg-white p-5">
        <p class="text-[10px] font-bold uppercase tracking-[0.14em] text-ink-soft/65">
          Upload Mode
        </p>
        <h2 class="mt-2 font-display text-lg font-bold">本地文件夹</h2>
        <p class="mt-4 font-mono text-[11px] text-ink">models/&lt;model-id&gt;/</p>
        <p class="mt-2 text-[10px] text-ink-soft">逐文件上传，保留内部目录结构</p>
      </article>
    </section>

    <section
      class="rounded-[22px] border border-dashed border-ink/15 bg-white/60 p-6 text-center sm:p-10"
    >
      <span class="mx-auto grid h-12 w-12 place-items-center rounded-2xl bg-paper text-ink-soft">
        <AppIcon name="settings" class="h-5 w-5" />
      </span>
      <h2 class="mt-4 font-display text-lg font-bold">更多系统设置将在后续迭代加入</h2>
      <p class="mx-auto mt-2 max-w-xl text-xs leading-6 text-ink-soft">
        当前连接信息由后端环境变量控制，浏览器端不展示密钥。该页面已预留独立路由，后续可直接增加并发数、上传限制、存储策略等配置项。
      </p>
    </section>
  </div>
</template>

