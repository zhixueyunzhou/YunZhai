<script setup lang="ts">
import { RouterLink } from 'vue-router'

import AppIcon from '@/components/AppIcon.vue'

const features = [
  {
    title: '模型仓库',
    description:
      '按任务、架构、参数规模和量化精度筛选模型，查看 README、文件清单与下载命令。',
  },
  {
    title: '数据仓库',
    description:
      '保存整个数据库备份目录或单个备份文件，使用与模型仓库相同的检索和详情页面。',
  },
  {
    title: '存储与任务',
    description:
      '查看 RustFS 中的对象分布，跟踪 CLI 上传结果、文件数量和状态。',
  },
  {
    title: '系统设置',
    description:
      '在页面中修改 MongoDB、RustFS 和局域网访问地址，保存后重启服务生效。',
  },
]

const workflow = [
  {
    title: '运行上传命令',
    description: '在本地执行 yunzhai upload，CLI 根据本地目录和参数确定仓库 ID。',
  },
  {
    title: '申请预签名地址',
    description: 'CLI 向 FastAPI 请求上传地址，文件随后直接写入 RustFS，不经过 API 服务器中转。',
  },
  {
    title: '记录仓库信息',
    description: '服务端把仓库名称、文件信息、README 和上传状态写入 MongoDB。',
  },
]

const stack = [
  { label: '网页', value: 'Vue 3 + Tailwind CSS' },
  { label: '服务端', value: 'FastAPI + MongoDB' },
  { label: '文件存储', value: 'RustFS（S3 兼容）' },
  { label: '命令行', value: 'yunzhai CLI' },
]
</script>

<template>
  <div class="mx-auto w-full max-w-6xl space-y-5">
    <section class="flex items-center gap-4 border-b border-ink/10 pb-5">
      <div
        class="grid h-14 w-14 shrink-0 place-items-center rounded-2xl border border-ink/10 bg-paper"
      >
        <img src="/logo.png" alt="" class="h-11 w-11 object-contain" />
      </div>
      <div class="min-w-0">
        <h1 class="font-display text-2xl font-bold tracking-[-0.03em] text-ink sm:text-3xl">
          关于云斋
        </h1>
        <p class="mt-1.5 text-sm text-ink-soft">
          一个部署在自己网络里的模型与数据库仓库。
        </p>
      </div>
    </section>

    <section class="rounded-[22px] border border-ink/10 bg-surface p-6 shadow-soft sm:p-8">
      <div class="grid gap-8 lg:grid-cols-[minmax(0,1fr)_280px]">
        <div>
          <h2 class="font-display text-xl font-bold tracking-[-0.02em] text-ink">
            项目说明
          </h2>
          <div class="mt-4 space-y-3.5 text-[15px] leading-7 text-ink-soft">
            <p>
              云斋用来集中整理本地模型目录和数据库备份。文件保存在 RustFS
              （S3 兼容对象存储）中，仓库名称、文件信息、README 和上传记录由 MongoDB 管理。
            </p>
            <p>
              网页端只负责查看、检索和管理，实际上传与下载由
              <code class="rounded bg-paper px-1.5 py-0.5 font-mono text-[13px] text-ink">yunzhai</code>
              命令行完成。文件通过预签名地址直接传到 RustFS，大文件支持分片并发和断点续传。
            </p>
            <p>
              服务可以部署在局域网或自己的服务器上，模型和备份不需要交给第三方托管平台。
            </p>
          </div>
        </div>

        <aside class="rounded-2xl bg-paper p-5">
          <p class="text-xs font-semibold text-ink-soft">项目组成</p>
          <dl class="mt-3 divide-y divide-ink/8">
            <div
              v-for="item in stack"
              :key="item.label"
              class="flex items-center justify-between gap-4 py-2.5 first:pt-0 last:pb-0"
            >
              <dt class="text-xs text-ink-soft">{{ item.label }}</dt>
              <dd class="text-right text-sm font-medium text-ink">{{ item.value }}</dd>
            </div>
          </dl>
        </aside>
      </div>
    </section>

    <div class="grid gap-5 lg:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)]">
      <section class="rounded-[22px] border border-ink/10 bg-surface p-6">
        <h2 class="font-display text-xl font-bold tracking-[-0.02em] text-ink">
          主要功能
        </h2>
        <dl class="mt-4 divide-y divide-ink/8">
          <div
            v-for="feature in features"
            :key="feature.title"
            class="grid gap-1.5 py-3.5 first:pt-0 last:pb-0 sm:grid-cols-[92px_minmax(0,1fr)] sm:gap-4"
          >
            <dt class="text-sm font-semibold text-ink">{{ feature.title }}</dt>
            <dd class="text-sm leading-6 text-ink-soft">{{ feature.description }}</dd>
          </div>
        </dl>
      </section>

      <section class="rounded-[22px] border border-ink/10 bg-surface p-6">
        <h2 class="font-display text-xl font-bold tracking-[-0.02em] text-ink">
          上传流程
        </h2>
        <ol class="mt-4 space-y-4">
          <li
            v-for="(item, index) in workflow"
            :key="item.title"
            class="flex gap-3"
          >
            <span
              class="mt-0.5 grid h-6 w-6 shrink-0 place-items-center rounded-full bg-jade-light text-xs font-bold text-jade"
            >
              {{ index + 1 }}
            </span>
            <div>
              <h3 class="text-sm font-semibold text-ink">{{ item.title }}</h3>
              <p class="mt-1 text-sm leading-6 text-ink-soft">{{ item.description }}</p>
            </div>
          </li>
        </ol>

        <div class="mt-5 border-t border-ink/8 pt-4">
          <p class="text-xs font-semibold text-ink-soft">对象在 RustFS 中的位置</p>
          <div class="mt-2 grid gap-2 sm:grid-cols-2">
            <code class="rounded-xl bg-paper px-3 py-2 font-mono text-xs text-ink">
              models/&lt;model_id&gt;/
            </code>
            <code class="rounded-xl bg-paper px-3 py-2 font-mono text-xs text-ink">
              databases/&lt;database_id&gt;/
            </code>
          </div>
        </div>
      </section>
    </div>

    <section
      class="flex flex-col gap-3 rounded-2xl border border-ink/10 bg-paper px-5 py-4 sm:flex-row sm:items-center sm:justify-between"
    >
      <div class="min-w-0">
        <p class="text-sm font-semibold text-ink">源码与问题反馈</p>
        <a
          href="https://github.com/zhixueyunzhou/YunZhai"
          target="_blank"
          rel="noopener noreferrer"
          class="mt-0.5 inline-flex items-center gap-1.5 text-sm text-ink-soft transition hover:text-ink"
        >
          github.com/zhixueyunzhou/YunZhai
          <AppIcon name="external" class="h-3.5 w-3.5" />
        </a>
      </div>
      <div class="flex shrink-0 items-center gap-3">
        <span class="text-xs text-ink-soft">Apache-2.0 License</span>
        <RouterLink
          :to="{ name: 'dashboard' }"
          class="inline-flex items-center gap-1.5 rounded-lg border border-ink/10 bg-surface px-3 py-2 text-sm font-semibold text-ink transition hover:border-ink/20 hover:bg-black/[0.03]"
        >
          打开存储看板
          <AppIcon name="arrowRight" class="h-3.5 w-3.5" />
        </RouterLink>
      </div>
    </section>
  </div>
</template>
