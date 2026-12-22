<script setup lang="ts">
import { RouterLink } from 'vue-router'

import AppIcon from '@/components/AppIcon.vue'
import SocialLinks from '@/components/SocialLinks.vue'
</script>

<template>
  <div class="relative h-full w-full overflow-hidden bg-black">
    <SocialLinks
      tone="inverse"
      class="absolute right-4 top-4 z-20 sm:right-6 sm:top-6 lg:right-8 lg:top-8"
    />

    <div class="home-scene absolute inset-0">
      <img
        src="/封面.png"
        alt=""
        class="absolute inset-0 h-full w-full object-cover object-center"
      />

      <div
        class="absolute inset-0 bg-gradient-to-r from-black/85 via-black/45 to-transparent"
      />
      <div
        class="absolute inset-x-0 bottom-0 h-36 bg-gradient-to-t from-black/65 to-transparent"
      />
    </div>

    <div
      class="relative z-10 flex h-full items-center px-6 py-8 sm:px-10 lg:px-14 xl:px-20"
    >
      <div class="max-w-2xl text-white">
        <p
          class="home-reveal text-5xl font-semibold leading-none tracking-[0.08em] text-white sm:text-6xl xl:text-7xl"
        >
          YunZhai
        </p>

        <h1
          class="home-reveal home-delay-1 mt-5 whitespace-nowrap font-display text-2xl font-bold leading-[1.15] tracking-[-0.03em] text-white/90 sm:text-3xl"
        >
          一方云斋，尽藏万象模型
        </h1>

        <p
          class="home-reveal home-delay-2 mt-5 max-w-xl text-base leading-7 text-white/85 sm:text-lg"
        >
          面向本地运行的开源模型藏馆，发现并管理来自各方的万千模型。
        </p>

        <div class="home-reveal home-delay-3 mt-7 flex flex-wrap items-center gap-2.5">
          <RouterLink
            :to="{ name: 'dashboard' }"
            class="inline-flex items-center gap-2 rounded-xl bg-white px-4 py-2.5 text-sm font-semibold text-black transition hover:bg-white/85"
          >
            查看模型情况
            <AppIcon name="arrowRight" class="h-3.5 w-3.5" />
          </RouterLink>
          <RouterLink
            :to="{ name: 'models' }"
            class="inline-flex items-center gap-2 rounded-xl border border-white/20 bg-white/[0.08] px-4 py-2.5 text-sm font-semibold text-white backdrop-blur-sm transition hover:bg-white/[0.14]"
          >
            <AppIcon name="cube" class="h-3.5 w-3.5" />
            浏览模型仓库
          </RouterLink>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.home-scene {
  animation: home-scene-in 1.1s cubic-bezier(0.22, 1, 0.36, 1) both;
}

.home-reveal {
  opacity: 0;
  animation: home-text-in 0.8s cubic-bezier(0.22, 1, 0.36, 1) both;
}

.home-delay-1 {
  animation-delay: 0.14s;
}

.home-delay-2 {
  animation-delay: 0.28s;
}

.home-delay-3 {
  animation-delay: 0.42s;
}

@keyframes home-scene-in {
  from {
    opacity: 0;
    filter: blur(8px) brightness(0.55);
    transform: scale(1.06);
  }
  to {
    opacity: 1;
    filter: blur(0) brightness(1);
    transform: scale(1);
  }
}

@keyframes home-text-in {
  from {
    opacity: 0;
    transform: translateY(22px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@media (prefers-reduced-motion: reduce) {
  .home-scene,
  .home-reveal {
    animation: none;
    opacity: 1;
    filter: none;
    transform: none;
  }
}
</style>
