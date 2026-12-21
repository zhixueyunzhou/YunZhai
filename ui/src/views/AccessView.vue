<script setup lang="ts">
import AppIcon from '@/components/AppIcon.vue'
import { notify } from '@/composables/useToast'
</script>

<template>
  <div class="space-y-5">
    <section>
      <p class="text-[11px] font-medium text-ink-soft">系统 · 后续迭代</p>
      <h1 class="mt-2 font-display text-3xl font-bold tracking-[-0.03em] text-ink sm:text-[34px]">
        访问凭证
      </h1>
      <p class="mt-2 text-sm text-ink-soft">统一管理 RustFS 与 CLI 访问凭据。</p>
    </section>

    <section
      class="rounded-[22px] border border-ink/10 bg-white p-6 shadow-[0_16px_45px_-34px_rgba(23,35,29,0.35)] sm:p-8"
    >
      <div class="flex flex-col gap-5 sm:flex-row sm:items-start">
        <span class="grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-jade-light text-jade">
          <AppIcon name="key" class="h-5 w-5" />
        </span>
        <div class="max-w-2xl">
          <span class="inline-flex rounded-full bg-[#f2eddc] px-2.5 py-1 text-[10px] font-bold text-[#80652a]">
            预留模块
          </span>
          <h2 class="mt-3 font-display text-xl font-bold text-ink">访问凭证管理尚未接入</h2>
          <p class="mt-2 text-sm leading-6 text-ink-soft">
            当前版本通过 yunzhai CLI 上传和下载模型，浏览器只读查看模型与命令。RustFS 凭证由后端环境变量提供，不会下发到浏览器；后续可以在这里迭代用户凭证、CLI Token 与访问权限。
          </p>
          <button
            type="button"
            class="mt-5 rounded-xl bg-ink px-4 py-2.5 text-xs font-semibold text-white transition hover:bg-jade-dark"
            @click="notify('访问凭证模块将在后续迭代接入')"
          >
            查看接入计划
          </button>
        </div>
      </div>

      <div class="mt-8 grid gap-3 border-t border-ink/8 pt-6 md:grid-cols-3">
        <article class="rounded-2xl bg-[#fbfbf8] p-4">
          <p class="font-mono text-[10px] font-bold text-jade">01</p>
          <h3 class="mt-2 text-xs font-semibold text-ink">RustFS 访问密钥</h3>
          <p class="mt-1 text-[11px] leading-5 text-ink-soft">按环境和用途管理 S3 读写权限。</p>
        </article>
        <article class="rounded-2xl bg-[#fbfbf8] p-4">
          <p class="font-mono text-[10px] font-bold text-jade">02</p>
          <h3 class="mt-2 text-xs font-semibold text-ink">CLI 访问 Token</h3>
          <p class="mt-1 text-[11px] leading-5 text-ink-soft">为命令行客户端生成、吊销访问凭据。</p>
        </article>
        <article class="rounded-2xl bg-[#fbfbf8] p-4">
          <p class="font-mono text-[10px] font-bold text-jade">03</p>
          <h3 class="mt-2 text-xs font-semibold text-ink">操作审计</h3>
          <p class="mt-1 text-[11px] leading-5 text-ink-soft">记录凭证创建、使用和权限变更。</p>
        </article>
      </div>
    </section>
  </div>
</template>

