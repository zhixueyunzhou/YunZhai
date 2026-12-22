<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'

import { errorMessage } from '@/api/client'
import { fetchSettings, requestServiceRestart, updateSettings } from '@/api/settings'
import AppIcon from '@/components/AppIcon.vue'
import { notify } from '@/composables/useToast'
import { useYunzhai } from '@/composables/useYunzhai'
import type { SettingsResponse } from '@/types/yunzhai'

interface SettingsForm {
  s3_endpoint_url: string
  s3_access_key: string
  s3_secret_key: string
  s3_bucket: string
  s3_region: string
  mongo_uri: string
  mongo_db: string
  public_endpoint: string
  cors_origins: string
}

const inputClass =
  'h-10 w-full rounded-lg border border-ink/15 bg-white px-3 text-sm text-ink outline-none transition placeholder:text-ink-soft focus:border-ink/35 focus:ring-4 focus:ring-black/5'

const { loading, s3Connected, mongoConnected, refreshAll } = useYunzhai()

const settingsLoading = ref(true)
const saving = ref(false)
const restarting = ref(false)
const restartRequired = ref(false)
const loadError = ref('')
const saveError = ref('')
const saveMessage = ref('')
const secretConfigured = ref(false)

const busy = computed(() => saving.value || restarting.value)

const form = reactive<SettingsForm>({
  s3_endpoint_url: '',
  s3_access_key: '',
  s3_secret_key: '',
  s3_bucket: '',
  s3_region: '',
  mongo_uri: '',
  mongo_db: '',
  public_endpoint: '',
  cors_origins: '',
})

function fillForm(data: SettingsResponse) {
  Object.assign(form, {
    s3_endpoint_url: data.s3_endpoint_url,
    s3_access_key: data.s3_access_key,
    s3_secret_key: '',
    s3_bucket: data.s3_bucket,
    s3_region: data.s3_region,
    mongo_uri: data.mongo_uri,
    mongo_db: data.mongo_db,
    public_endpoint: data.public_endpoint,
    cors_origins: data.cors_origins.join(', '),
  })
  secretConfigured.value = data.s3_secret_key_configured
  restartRequired.value = data.restart_required
}

function parseCorsOrigins(): string[] {
  return form.cors_origins
    .split(/[\n,]/)
    .map((origin) => origin.trim())
    .filter(Boolean)
}

async function loadSettings() {
  settingsLoading.value = true
  loadError.value = ''
  try {
    fillForm(await fetchSettings())
  } catch (error) {
    loadError.value = errorMessage(error, '加载系统设置失败')
  } finally {
    settingsLoading.value = false
  }
}

function delay(milliseconds: number) {
  return new Promise((resolve) => window.setTimeout(resolve, milliseconds))
}

async function waitForService(): Promise<void> {
  await delay(1800)
  for (let attempt = 0; attempt < 50; attempt += 1) {
    try {
      const response = await fetch('/api/health', { cache: 'no-store' })
      if (response.ok) return
    } catch {
      // 服务重启期间连接会短暂中断。
    }
    await delay(600)
  }
  throw new Error('服务重启超时，请在服务器上检查进程状态')
}

async function restartAndWait() {
  restarting.value = true
  saveError.value = ''
  saveMessage.value = '正在重启服务并加载新的 .env 配置...'
  try {
    await requestServiceRestart()
    await waitForService()
    await refreshAll()
    restartRequired.value = false
    saveMessage.value = '服务已重启，新的 .env 配置已经生效。'
    notify('服务已重启并加载新配置')
  } catch (error) {
    saveMessage.value = ''
    saveError.value = errorMessage(error, '服务重启失败')
  } finally {
    restarting.value = false
  }
}

async function saveSettings(restartAfterSave = false) {
  if (busy.value) return

  saving.value = true
  saveError.value = ''
  saveMessage.value = ''
  try {
    const updated = await updateSettings({
      s3_endpoint_url: form.s3_endpoint_url.trim(),
      s3_access_key: form.s3_access_key.trim(),
      s3_secret_key: form.s3_secret_key.trim() || null,
      s3_bucket: form.s3_bucket.trim(),
      s3_region: form.s3_region.trim(),
      mongo_uri: form.mongo_uri.trim(),
      mongo_db: form.mongo_db.trim(),
      public_endpoint: form.public_endpoint.trim() || null,
      cors_origins: parseCorsOrigins(),
    })
    fillForm(updated)

    if (restartAfterSave) {
      saving.value = false
      await restartAndWait()
      return
    }

    saveMessage.value = updated.restart_required
      ? '.env 已保存，但当前运行中的服务仍在使用旧配置，请重启服务后生效。'
      : '.env 已保存，当前运行配置没有变化。'
    notify('配置已写入 .env')
  } catch (error) {
    saveError.value = errorMessage(error, '保存系统设置失败')
  } finally {
    saving.value = false
  }
}

onMounted(() => {
  void loadSettings()
})
</script>

<template>
  <div class="flex h-full min-h-0 flex-col gap-3 overflow-hidden p-4 text-ink">
    <section class="flex shrink-0 flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div class="min-w-0">
        <h1 class="font-display text-2xl font-bold leading-none tracking-[-0.03em] text-ink sm:text-3xl">
          系统设置
        </h1>
        <p class="mt-2 truncate text-sm text-ink-soft">
          修改服务端 .env，用于切换 MongoDB、RustFS 存储桶和局域网命令地址
        </p>
      </div>

      <div class="flex shrink-0 flex-wrap items-center gap-1.5 sm:justify-end">
        <button
          type="button"
          class="inline-flex h-10 items-center gap-1.5 rounded-lg border border-ink/10 bg-surface px-3 text-sm font-semibold text-ink transition hover:border-ink/20 hover:bg-black/[0.03] disabled:opacity-50"
          :disabled="settingsLoading || busy"
          @click="loadSettings"
        >
          <AppIcon name="refresh" class="h-3.5 w-3.5 text-ink-soft" />
          重新读取
        </button>
        <button
          type="submit"
          form="settings-form"
          class="inline-flex h-10 items-center gap-1.5 rounded-lg border border-ink/10 bg-surface px-3 text-sm font-semibold text-ink transition hover:border-ink/20 hover:bg-black/[0.03] disabled:cursor-not-allowed disabled:opacity-50"
          :disabled="settingsLoading || busy"
        >
          <AppIcon name="check" class="h-3.5 w-3.5" />
          {{ saving ? '保存中...' : '保存配置' }}
        </button>
        <button
          type="button"
          class="inline-flex h-10 items-center gap-1.5 rounded-lg bg-elevated px-3 text-sm font-semibold text-white transition hover:bg-jade-dark disabled:cursor-not-allowed disabled:opacity-50"
          :disabled="settingsLoading || busy"
          @click="saveSettings(true)"
        >
          <span
            v-if="restarting"
            class="h-3 w-3 animate-spin rounded-full border-2 border-white/35 border-t-white"
          />
          <AppIcon v-else name="refresh" class="h-3.5 w-3.5" />
          {{ restarting ? '重启中...' : '保存并重启' }}
        </button>
      </div>
    </section>

    <div
      v-if="loadError"
      class="flex shrink-0 flex-col gap-2 rounded-xl border border-red-200 bg-red-50 px-3 py-2.5 text-sm text-red-700 sm:flex-row sm:items-center sm:justify-between"
    >
      <span class="flex items-center gap-2">
        <AppIcon name="alert" class="h-4 w-4 shrink-0" />
        {{ loadError }}
      </span>
      <button
        type="button"
        class="self-start rounded-lg border border-red-200 bg-surface px-3 py-1.5 font-semibold sm:self-auto"
        @click="loadSettings"
      >
        重试
      </button>
    </div>

    <div
      v-if="saveError"
      class="flex shrink-0 items-start gap-2 rounded-xl border border-red-200 bg-red-50 px-3 py-2.5 text-sm text-red-700"
    >
      <AppIcon name="alert" class="mt-0.5 h-4 w-4 shrink-0" />
      <span>{{ saveError }}</span>
    </div>

    <div
      v-if="saveMessage"
      class="flex shrink-0 items-start gap-2 rounded-xl border border-jade/20 bg-jade-light px-3 py-2.5 text-sm text-jade"
    >
      <AppIcon name="check" class="mt-0.5 h-4 w-4 shrink-0" />
      <span>{{ saveMessage }}</span>
    </div>

    <div
      v-if="restartRequired"
      class="flex shrink-0 flex-col gap-2 rounded-xl border border-black/10 bg-black/[0.04] px-3 py-2.5 text-sm text-ink-soft sm:flex-row sm:items-center sm:justify-between"
    >
      <span class="flex items-center gap-2">
        <AppIcon name="alert" class="h-4 w-4 shrink-0" />
        .env 已更新，但服务仍在使用启动时加载的配置。
      </span>
      <button
        type="button"
        class="self-start rounded-lg bg-elevated px-3 py-1.5 font-semibold text-white disabled:opacity-50 sm:self-auto"
        :disabled="busy"
        @click="restartAndWait"
      >
        重启服务生效
      </button>
    </div>

    <form
      id="settings-form"
      class="flex min-h-0 flex-1 flex-col gap-3 overflow-hidden"
      @submit.prevent="saveSettings(false)"
    >
      <div class="grid min-h-0 flex-1 gap-3 lg:grid-cols-3">
        <section
          class="flex min-h-0 flex-col rounded-2xl border border-ink/15 bg-[#fafafa] p-4 shadow-[0_12px_30px_-28px_rgba(0,0,0,0.22)]"
        >
          <div class="flex items-start justify-between gap-3 border-b border-ink/10 pb-3">
            <div class="flex min-w-0 items-start gap-2.5">
              <span
                class="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-jade-light text-jade"
              >
                <AppIcon name="database" class="h-4 w-4" />
              </span>
              <div class="min-w-0">
                <h2 class="font-display text-lg font-bold tracking-[-0.02em]">
                  RustFS 对象存储
                </h2>
                <p class="mt-1 text-sm text-ink-soft">S3 兼容接口与模型存储桶配置</p>
              </div>
            </div>
            <span
              class="inline-flex shrink-0 items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-bold"
              :class="s3Connected ? 'bg-jade-light text-jade' : 'bg-red-50 text-red-700'"
            >
              <span
                class="h-1.5 w-1.5 rounded-full"
                :class="s3Connected ? 'bg-jade' : 'bg-seal'"
              />
              {{ s3Connected ? '连接正常' : '连接异常' }}
            </span>
          </div>

          <div class="mt-4 grid flex-1 content-center gap-3 sm:grid-cols-2">
          <label class="block">
            <span class="mb-1.5 block text-sm font-semibold text-ink">S3_ENDPOINT_URL</span>
            <input
              v-model="form.s3_endpoint_url"
              type="url"
              required
              autocomplete="off"
              placeholder="http://192.168.31.241:9000"
              :class="inputClass"
            />
          </label>

          <label class="block">
            <span class="mb-1.5 block text-sm font-semibold text-ink">S3_BUCKET</span>
            <input
              v-model="form.s3_bucket"
              type="text"
              required
              autocomplete="off"
              placeholder="yunzhai"
              :class="inputClass"
            />
          </label>

          <label class="block">
            <span class="mb-1.5 block text-sm font-semibold text-ink">S3_ACCESS_KEY</span>
            <input
              v-model="form.s3_access_key"
              type="text"
              required
              autocomplete="off"
              placeholder="RustFS Access Key"
              :class="inputClass"
            />
          </label>

          <label class="block">
            <span class="mb-1.5 block text-sm font-semibold text-ink">S3_REGION</span>
            <input
              v-model="form.s3_region"
              type="text"
              required
              autocomplete="off"
              placeholder="us-east-1"
              :class="inputClass"
            />
          </label>

          <label class="block sm:col-span-2">
            <span class="mb-1.5 flex items-center justify-between gap-3 text-sm font-semibold text-ink">
              <span>S3_SECRET_KEY</span>
              <span
                v-if="secretConfigured"
                class="rounded-full bg-jade-light px-2 py-0.5 text-xs font-bold text-jade"
              >
                已配置
              </span>
            </span>
            <input
              v-model="form.s3_secret_key"
              type="password"
              autocomplete="new-password"
              :placeholder="secretConfigured ? '留空保持不变，输入新值可替换' : '输入 Secret Key'"
              :class="inputClass"
            />
            <span class="mt-1.5 block text-xs leading-5 text-ink-soft">
              现有 Secret Key 不会回传到浏览器，留空表示继续使用 .env 中的原值。
            </span>
          </label>
        </div>
      </section>

        <div class="contents">
          <section
            class="flex min-h-0 flex-col rounded-2xl border border-ink/15 bg-[#fafafa] p-4 shadow-[0_12px_30px_-28px_rgba(0,0,0,0.22)]"
          >
            <div class="flex items-start justify-between gap-3 border-b border-ink/10 pb-3">
              <div class="flex min-w-0 items-start gap-2.5">
                <span
                  class="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-jade-light text-jade"
                >
                  <AppIcon name="list" class="h-4 w-4" />
                </span>
                <div class="min-w-0">
                  <h2 class="font-display text-lg font-bold tracking-[-0.02em]">
                    MongoDB 元数据
                  </h2>
                  <p class="mt-1 text-sm text-ink-soft">重启后切换模型记录所在数据库</p>
                </div>
              </div>
              <span
                class="inline-flex shrink-0 items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-bold"
                :class="mongoConnected ? 'bg-jade-light text-jade' : 'bg-red-50 text-red-700'"
              >
                <span
                  class="h-1.5 w-1.5 rounded-full"
                  :class="mongoConnected ? 'bg-jade' : 'bg-seal'"
                />
                {{ mongoConnected ? '连接正常' : '连接异常' }}
              </span>
            </div>

            <div class="mt-4 grid flex-1 content-center gap-4">
          <label class="block">
            <span class="mb-1.5 block text-sm font-semibold text-ink">MONGO_URI</span>
            <input
              v-model="form.mongo_uri"
              type="text"
              required
              autocomplete="off"
              placeholder="mongodb://192.168.31.131:27017/"
              :class="inputClass"
            />
          </label>

          <label class="block">
            <span class="mb-1.5 block text-sm font-semibold text-ink">MONGO_DB</span>
            <input
              v-model="form.mongo_db"
              type="text"
              required
              autocomplete="off"
              placeholder="yunzhai"
              :class="inputClass"
            />
          </label>
            </div>
            <p class="mt-auto border-t border-ink/10 pt-3 text-xs leading-5 text-ink-soft">
              保存前会检查 MongoDB 连接，切换数据库后需要重启服务才能生效。
            </p>
          </section>

          <section
            class="flex min-h-0 flex-col rounded-2xl border border-ink/15 bg-[#fafafa] p-4 shadow-[0_12px_30px_-28px_rgba(0,0,0,0.22)]"
          >
            <div class="flex items-start gap-2.5 border-b border-ink/10 pb-3">
              <span
                class="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-jade-light text-jade"
              >
                <AppIcon name="external" class="h-4 w-4" />
              </span>
              <div class="min-w-0">
                <h2 class="font-display text-lg font-bold tracking-[-0.02em]">
                  访问地址与 CORS
                </h2>
                <p class="mt-1 text-sm text-ink-soft">浏览器生成的 CLI 地址与跨域来源</p>
              </div>
            </div>

            <div class="mt-4 grid flex-1 content-center gap-4">
          <label class="block">
            <span class="mb-1.5 block text-sm font-semibold text-ink">
              YUNZHAI_PUBLIC_ENDPOINT
            </span>
            <input
              v-model="form.public_endpoint"
              type="url"
              autocomplete="off"
              placeholder="http://192.168.31.241:8000"
              :class="inputClass"
            />
            <span class="mt-1.5 block text-xs leading-5 text-ink-soft">
              留空时自动探测本机局域网 IP。多网卡或容器部署时，建议明确填写其他电脑可访问的地址。
            </span>
          </label>

          <label class="block">
            <span class="mb-1.5 block text-sm font-semibold text-ink">CORS_ORIGINS</span>
            <input
              v-model="form.cors_origins"
              type="text"
              autocomplete="off"
              placeholder="http://localhost:5173, http://127.0.0.1:5173"
              :class="inputClass"
            />
            <span class="mt-1.5 block text-xs leading-5 text-ink-soft">
              多个地址用逗号分隔。重启服务后生效。
            </span>
          </label>
            </div>
          </section>
        </div>
      </div>

      <div
        class="flex shrink-0 items-center justify-between gap-3 rounded-xl border border-ink/10 bg-black/[0.03] px-3.5 py-2.5 text-sm text-ink-soft"
      >
        <span class="truncate">
          配置会写入服务器本地 .env，文件权限设为 600，不会写入 Git。
        </span>
        <button
          type="submit"
          class="inline-flex h-10 shrink-0 items-center justify-center gap-1.5 rounded-lg bg-elevated px-3.5 text-sm font-semibold text-white transition hover:bg-jade-dark disabled:opacity-50"
          :disabled="saving || settingsLoading || loading"
        >
          <AppIcon name="check" class="h-4 w-4" />
          {{ saving ? '保存中...' : '保存到 .env' }}
        </button>
      </div>
    </form>
  </div>
</template>
