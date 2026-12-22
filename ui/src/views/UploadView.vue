<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import AppIcon from '@/components/AppIcon.vue'
import { useClipboard } from '@/composables/useClipboard'
import { useYunzhai } from '@/composables/useYunzhai'
import type { RepositoryKind } from '@/types/yunzhai'
import { buildUploadCommand } from '@/utils/commands'

const route = useRoute()
const {
  models,
  databases,
  readyCount,
  uploadingCount,
  databaseReadyCount,
  databaseUploadingCount,
  publicEndpoint,
} = useYunzhai()
const { copiedTarget, copy } = useClipboard()

const activeKind = computed<RepositoryKind>(() =>
  route.query.type === 'database' ? 'database' : 'model',
)
const isDatabaseView = computed(() => activeKind.value === 'database')
const kindLabel = computed(() => (isDatabaseView.value ? '数据库' : '模型'))
const targetRouteName = computed(() =>
  isDatabaseView.value ? 'databases' : 'models',
)
const targetRouteLabel = computed(() =>
  isDatabaseView.value ? '返回数据仓库' : '查看模型列表',
)
const repositoryCount = computed(() =>
  isDatabaseView.value ? databases.value.length : models.value.length,
)
const storedCount = computed(() =>
  isDatabaseView.value ? databaseReadyCount.value : readyCount.value,
)
const activeUploadCount = computed(() =>
  isDatabaseView.value ? databaseUploadingCount.value : uploadingCount.value,
)
const exampleFolder = computed(() =>
  isDatabaseView.value ? './mysql/prod-backup' : './Qwen/Qwen3.5-0.8B',
)
const exampleRepoId = computed(() =>
  isDatabaseView.value ? 'mysql/prod-backup' : 'Qwen/Qwen3.5-0.8B',
)

const uploadCommandReady = computed(() => Boolean(publicEndpoint.value))
const uploadCommand = computed(() =>
  publicEndpoint.value
    ? buildUploadCommand(publicEndpoint.value, activeKind.value)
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
        <p class="text-xs font-semibold text-jade">CLI Upload · RustFS S3</p>
        <h1 class="mt-2 font-display text-2xl font-bold tracking-[-0.03em] text-ink sm:text-3xl">
          上传{{ kindLabel }}
        </h1>
        <p class="mt-2 text-sm text-ink-soft">
          将本地{{ kindLabel }}目录直接上传到私有对象存储，上传进度会同步到任务记录。
        </p>
      </div>

      <div class="flex flex-wrap items-center gap-2.5">
        <RouterLink
          :to="{ name: targetRouteName }"
          class="inline-flex items-center gap-2 rounded-xl border border-ink/10 bg-surface px-4 py-2.5 text-sm font-semibold text-ink transition hover:border-ink/20 hover:bg-black/[0.03]"
        >
          <AppIcon :name="isDatabaseView ? 'database' : 'cube'" class="h-4 w-4 text-ink-soft" />
          {{ targetRouteLabel }}
        </RouterLink>
        <RouterLink
          :to="{ name: 'tasks' }"
          class="inline-flex items-center gap-2 rounded-xl bg-elevated px-4 py-2.5 text-sm font-semibold text-white shadow-soft transition hover:-translate-y-0.5 hover:bg-jade-dark"
        >
          <AppIcon name="list" class="h-4 w-4" />
          上传任务
        </RouterLink>
      </div>
    </section>

    <nav
      class="inline-flex rounded-xl border border-ink/10 bg-surface p-1"
      aria-label="上传仓库类型"
    >
      <RouterLink
        :to="{ name: 'upload' }"
        class="inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold transition"
        :class="
          !isDatabaseView
            ? 'bg-elevated text-white shadow-soft'
            : 'text-ink-soft hover:text-ink'
        "
      >
        <AppIcon name="cube" class="h-4 w-4" />
        模型仓库
      </RouterLink>
      <RouterLink
        :to="{ name: 'upload', query: { type: 'database' } }"
        class="inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold transition"
        :class="
          isDatabaseView
            ? 'bg-elevated text-white shadow-soft'
            : 'text-ink-soft hover:text-ink'
        "
      >
        <AppIcon name="database" class="h-4 w-4" />
        数据仓库
      </RouterLink>
    </nav>

    <div class="grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_360px]">
      <section
        class="overflow-hidden rounded-[22px] border border-ink/10 bg-surface p-5 text-ink shadow-card sm:p-6"
      >
        <div class="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <div
              class="flex items-center gap-2 text-xs font-bold uppercase tracking-[0.14em] text-jade"
            >
              <AppIcon name="terminal" class="h-3.5 w-3.5" />
              CLI Upload
            </div>
            <h2 class="mt-2 font-display text-lg font-bold">上传{{ kindLabel }}命令</h2>
          </div>
          <button
            type="button"
            class="inline-flex items-center justify-center gap-2 rounded-xl border border-black/10 bg-black/5 px-3.5 py-2 text-sm font-semibold text-ink transition hover:bg-black/[0.06] disabled:cursor-not-allowed disabled:opacity-45"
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
          class="mt-4 overflow-x-auto rounded-xl border border-black/10 bg-paper p-3.5 font-mono text-sm leading-6 text-ink"
        >
          <code class="whitespace-pre-wrap break-all">{{ uploadCommand }}</code>
        </div>

        <div class="mt-4 flex flex-wrap items-center justify-between gap-2 text-xs text-ink-soft">
          <span>Endpoint 根据当前服务地址自动生成</span>
          <span class="font-mono">{{ publicEndpoint || '等待服务地址' }}</span>
        </div>
      </section>

      <aside class="space-y-5">
        <section class="rounded-[22px] border border-ink/10 bg-surface p-5">
          <h2 class="font-display text-lg font-bold tracking-[-0.02em]">仓库 ID</h2>
          <p class="mt-2 text-sm leading-6 text-ink-soft">
            仓库 ID 采用“命名空间/仓库名”格式。上传
            <code class="rounded bg-paper px-1.5 py-0.5 font-mono text-xs text-ink">
              {{ exampleFolder }}
            </code>
            时，CLI 默认取路径最后两级作为仓库 ID。
          </p>
          <div class="mt-4 rounded-xl border border-ink/8 bg-black/[0.03] px-3.5 py-3">
            <p class="text-xs font-bold uppercase tracking-[0.12em] text-ink-soft">
              仓库 ID 示例
            </p>
            <p class="mt-1.5 break-all font-mono text-sm font-semibold text-ink">
              {{ exampleRepoId }}
            </p>
          </div>
          <p class="mt-3 text-sm leading-6 text-ink-soft">
            也可以通过 <code class="font-mono text-ink">--repo-id</code> 显式指定仓库 ID。
          </p>
          <p class="mt-2 text-sm leading-6 text-ink-soft">
            {{
              isDatabaseView
                ? '数据仓库命令使用'
                : '模型仓库命令使用'
            }}
            <code class="rounded bg-paper px-1.5 py-0.5 font-mono text-xs text-ink">
              {{ isDatabaseView ? '--dataset <仓库ID>' : '--model <仓库ID>' }}
            </code>
            ，也可以省略仓库 ID 让 CLI 从本地路径推导。
          </p>
        </section>

        <section class="rounded-[22px] border border-ink/10 bg-surface p-5">
          <div class="flex items-center justify-between gap-3">
            <div>
              <h2 class="font-display text-lg font-bold tracking-[-0.02em]">
                当前{{ isDatabaseView ? '数据仓' : '模型仓' }}
              </h2>
              <p class="mt-1 text-sm text-ink-soft">
                上传完成后自动进入{{ isDatabaseView ? '数据仓库' : '模型列表' }}
              </p>
            </div>
            <span class="rounded-full bg-jade-light px-2.5 py-1 text-xs font-bold text-jade">
              {{ repositoryCount }} 个{{ kindLabel }}
            </span>
          </div>
          <dl class="mt-4 grid grid-cols-2 gap-3">
            <div class="rounded-xl bg-paper px-3.5 py-3">
              <dt class="text-xs text-ink-soft">已存储</dt>
              <dd class="mt-1 font-display text-2xl font-bold text-ink">{{ storedCount }}</dd>
            </div>
            <div class="rounded-xl bg-paper px-3.5 py-3">
              <dt class="text-xs text-ink-soft">上传中</dt>
              <dd class="mt-1 font-display text-2xl font-bold text-ink">{{ activeUploadCount }}</dd>
            </div>
          </dl>
          <RouterLink
            :to="{ name: 'tasks' }"
            class="mt-4 flex items-center justify-between border-t border-ink/8 pt-4 text-sm font-semibold text-ink-soft transition hover:text-jade"
          >
            <span>查看上传任务</span>
            <AppIcon name="chevronRight" class="h-3.5 w-3.5" />
          </RouterLink>
        </section>
      </aside>
    </div>

    <section class="grid gap-3 sm:grid-cols-3">
      <article class="rounded-2xl border border-ink/10 bg-surface p-4">
        <span class="font-mono text-xs font-bold text-jade">01</span>
        <h3 class="mt-2 text-base font-semibold text-ink">准备{{ kindLabel }}目录</h3>
        <p class="mt-1.5 text-sm leading-6 text-ink-soft">
          {{
            isDatabaseView
              ? '目录中可以包含 SQL 转储、备份文件、压缩包和 README 说明。'
              : '目录中包含权重、配置和分词器等模型文件。'
          }}
        </p>
      </article>
      <article class="rounded-2xl border border-ink/10 bg-surface p-4">
        <span class="font-mono text-xs font-bold text-jade">02</span>
        <h3 class="mt-2 text-base font-semibold text-ink">执行上传命令</h3>
        <p class="mt-1.5 text-sm leading-6 text-ink-soft">
          在局域网电脑的终端运行上方命令，大文件会分片直传 RustFS。
        </p>
      </article>
      <article class="rounded-2xl border border-ink/10 bg-surface p-4">
        <span class="font-mono text-xs font-bold text-jade">03</span>
        <h3 class="mt-2 text-base font-semibold text-ink">
          {{ isDatabaseView ? '归档并查看备份' : '解析分类与参数规模' }}
        </h3>
        <p class="mt-1.5 text-sm leading-6 text-ink-soft">
          {{
            isDatabaseView
              ? '上传完成后可在数据仓库查看文件清单、下载命令与 README 说明。'
              : '上传完成后自动读取权重文件头，生成任务分类、架构、参数量与量化标签。'
          }}
        </p>
      </article>
    </section>
  </div>
</template>
