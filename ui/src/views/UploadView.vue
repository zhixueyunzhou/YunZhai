<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

import AppIcon from '@/components/AppIcon.vue'
import { useClipboard } from '@/composables/useClipboard'
import { useYunzhai } from '@/composables/useYunzhai'
import { buildUploadCommand } from '@/utils/commands'

const { models, readyCount, uploadingCount, publicEndpoint } = useYunzhai()
const { copiedTarget, copy } = useClipboard()

const uploadCommandReady = computed(() => Boolean(publicEndpoint.value))
const uploadCommand = computed(() =>
  publicEndpoint.value
    ? buildUploadCommand(publicEndpoint.value)
    : '正在获取服务地址...',
)

function copyUploadCommand() {
  if (!uploadCommandReady.value) return
  void copy(uploadCommand.value, 'upload-command', '上传命令已复制')
}
</script>

<template>
  <div class="space-y-5">
    <section class="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <p class="text-[11px] font-semibold text-jade">CLI Upload · RustFS S3</p>
        <h1 class="mt-2 font-display text-3xl font-bold tracking-[-0.03em] text-ink sm:text-[34px]">
          上传模型
        </h1>
        <p class="mt-2 text-sm text-ink-soft">
          将本地模型目录直接上传到私有对象存储，上传进度会同步到任务记录。
        </p>
      </div>

      <div class="flex flex-wrap items-center gap-2.5">
        <RouterLink
          :to="{ name: 'models' }"
          class="inline-flex items-center gap-2 rounded-xl border border-ink/10 bg-surface px-4 py-2.5 text-xs font-semibold text-ink transition hover:border-ink/20 hover:bg-black/[0.03]"
        >
          <AppIcon name="cube" class="h-4 w-4 text-ink-soft" />
          查看模型列表
        </RouterLink>
        <RouterLink
          :to="{ name: 'tasks' }"
          class="inline-flex items-center gap-2 rounded-xl bg-elevated px-4 py-2.5 text-xs font-semibold text-white shadow-soft transition hover:-translate-y-0.5 hover:bg-jade-dark"
        >
          <AppIcon name="list" class="h-4 w-4" />
          上传任务
        </RouterLink>
      </div>
    </section>

    <div class="grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_360px]">
      <section
        class="overflow-hidden rounded-[22px] border border-ink/10 bg-surface p-5 text-ink shadow-card sm:p-6"
      >
        <div class="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <div
              class="flex items-center gap-2 text-[10px] font-bold uppercase tracking-[0.16em] text-jade"
            >
              <AppIcon name="terminal" class="h-3.5 w-3.5" />
              CLI Upload
            </div>
            <h2 class="mt-2 font-display text-lg font-bold">上传模型命令</h2>
          </div>
          <button
            type="button"
            class="inline-flex items-center justify-center gap-2 rounded-xl border border-black/10 bg-black/5 px-3.5 py-2 text-[11px] font-semibold text-black/80 transition hover:bg-black/[0.06] hover:text-black disabled:cursor-not-allowed disabled:opacity-40"
            :disabled="!uploadCommandReady"
            @click="copyUploadCommand"
          >
            <AppIcon
              :name="copiedTarget === 'upload-command' ? 'check' : 'copy'"
              class="h-3.5 w-3.5"
            />
            {{ copiedTarget === 'upload-command' ? '已复制' : '复制命令' }}
          </button>
        </div>

        <div
          class="mt-4 overflow-x-auto rounded-xl border border-black/10 bg-paper p-3.5 font-mono text-[11px] leading-6 text-ink/80"
        >
          <code class="whitespace-pre-wrap break-all">{{ uploadCommand }}</code>
        </div>

        <div class="mt-4 flex flex-wrap items-center justify-between gap-2 text-[10px] text-black/45">
          <span>Endpoint 根据当前服务地址自动生成</span>
          <span class="font-mono">{{ publicEndpoint || '等待服务地址' }}</span>
        </div>
      </section>

      <aside class="space-y-5">
        <section class="rounded-[22px] border border-ink/10 bg-surface p-5">
          <h2 class="font-display text-lg font-bold tracking-[-0.02em]">仓库 ID</h2>
          <p class="mt-2 text-xs leading-5 text-ink-soft">
            仓库 ID 采用“命名空间/仓库名”格式。上传
            <code class="rounded bg-paper px-1.5 py-0.5 font-mono text-[10px] text-ink">
              ./Qwen/Qwen3.5-0.8B
            </code>
            时，CLI 默认取路径最后两级作为仓库 ID。
          </p>
          <div class="mt-4 rounded-xl border border-ink/8 bg-black/[0.03] px-3.5 py-3">
            <p class="text-[9px] font-bold uppercase tracking-[0.14em] text-ink-soft/55">
              仓库 ID 示例
            </p>
            <p class="mt-1.5 break-all font-mono text-xs font-semibold text-ink">
              Qwen/Qwen3.5-0.8B
            </p>
          </div>
          <p class="mt-3 text-[10px] leading-5 text-ink-soft">
            也可以通过 <code class="font-mono text-ink">--repo-id</code> 显式指定仓库 ID。
          </p>
        </section>

        <section class="rounded-[22px] border border-ink/10 bg-surface p-5">
          <div class="flex items-center justify-between gap-3">
            <div>
              <h2 class="font-display text-lg font-bold tracking-[-0.02em]">当前模型仓</h2>
              <p class="mt-1 text-[10px] text-ink-soft">上传完成后自动进入模型列表</p>
            </div>
            <span class="rounded-full bg-jade-light px-2.5 py-1 text-[10px] font-bold text-jade">
              {{ models.length }} 个模型
            </span>
          </div>
          <dl class="mt-4 grid grid-cols-2 gap-3">
            <div class="rounded-xl bg-paper px-3.5 py-3">
              <dt class="text-[10px] text-ink-soft">已存储</dt>
              <dd class="mt-1 font-display text-xl font-bold text-ink">{{ readyCount }}</dd>
            </div>
            <div class="rounded-xl bg-paper px-3.5 py-3">
              <dt class="text-[10px] text-ink-soft">上传中</dt>
              <dd class="mt-1 font-display text-xl font-bold text-ink">{{ uploadingCount }}</dd>
            </div>
          </dl>
          <RouterLink
            :to="{ name: 'tasks' }"
            class="mt-4 flex items-center justify-between border-t border-ink/8 pt-4 text-[10px] font-semibold text-ink-soft transition hover:text-jade"
          >
            <span>查看上传任务</span>
            <AppIcon name="chevronRight" class="h-3.5 w-3.5" />
          </RouterLink>
        </section>
      </aside>
    </div>

    <section class="grid gap-3 sm:grid-cols-3">
      <article class="rounded-2xl border border-ink/10 bg-surface p-4">
        <span class="font-mono text-[10px] font-bold text-jade">01</span>
        <h3 class="mt-2 text-sm font-semibold text-ink">准备模型目录</h3>
        <p class="mt-1.5 text-[11px] leading-5 text-ink-soft">
          目录中包含权重、配置和分词器等模型文件。
        </p>
      </article>
      <article class="rounded-2xl border border-ink/10 bg-surface p-4">
        <span class="font-mono text-[10px] font-bold text-jade">02</span>
        <h3 class="mt-2 text-sm font-semibold text-ink">执行上传命令</h3>
        <p class="mt-1.5 text-[11px] leading-5 text-ink-soft">
          在局域网电脑的终端运行上方命令，大文件会分片直传 RustFS。
        </p>
      </article>
      <article class="rounded-2xl border border-ink/10 bg-surface p-4">
        <span class="font-mono text-[10px] font-bold text-jade">03</span>
        <h3 class="mt-2 text-sm font-semibold text-ink">解析分类与参数规模</h3>
        <p class="mt-1.5 text-[11px] leading-5 text-ink-soft">
          上传完成后自动读取权重文件头，生成任务分类、架构、参数量与量化标签。
        </p>
      </article>
    </section>
  </div>
</template>
