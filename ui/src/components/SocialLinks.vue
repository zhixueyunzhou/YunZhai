<script setup lang="ts">
import SocialIcon from './SocialIcon.vue'

withDefaults(
  defineProps<{
    tone?: 'default' | 'inverse'
  }>(),
  {
    tone: 'default',
  },
)

const socialLinks = [
  {
    label: 'GitHub',
    title: 'GitHub',
    href: 'https://github.com/zhixueyunzhou',
  },
  {
    label: 'Hugging Face',
    title: 'Hugging Face',
    href: 'https://huggingface.co/zhixueyunzhou',
  },
  {
    label: 'ModelScope',
    title: '魔搭社区（ModelScope）',
    href: 'https://www.modelscope.cn/profile/zhixueyunzhou',
  },
]
</script>

<template>
  <nav class="flex items-center gap-0.5" aria-label="开源社区链接">
    <a
      v-for="social in socialLinks"
      :key="social.href"
      :href="social.href"
      target="_blank"
      rel="noopener noreferrer"
      :aria-label="`${social.title}（在新窗口中打开）`"
      :title="social.title"
      class="grid h-10 w-10 shrink-0 place-items-center rounded-xl transition-colors"
      :class="
        tone === 'inverse'
          ? 'text-white/80 hover:bg-white/10 hover:text-white'
          : 'text-ink-soft hover:bg-black/[0.05] hover:text-ink'
      "
    >
      <SocialIcon :label="social.label" class="h-[19px] w-[19px]" />
    </a>
  </nav>
</template>
