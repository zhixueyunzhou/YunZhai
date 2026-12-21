import { computed, ref } from 'vue'

import { errorMessage } from '@/api/client'
import { fetchHealth, fetchModels, fetchRuntime } from '@/api/models'
import type { HealthResponse, ModelRecord, RuntimeResponse } from '@/types/yunzhai'

import { notify } from './useToast'

const models = ref<ModelRecord[]>([])
const health = ref<HealthResponse | null>(null)
const runtime = ref<RuntimeResponse | null>(null)
const loading = ref(true)
const loadError = ref('')

const readyCount = computed(() => models.value.filter((model) => model.status === 'ready').length)
const uploadingCount = computed(
  () => models.value.filter((model) => model.status === 'uploading').length,
)
const failedCount = computed(() => models.value.filter((model) => model.status === 'failed').length)
const totalBytes = computed(() =>
  models.value.reduce((sum, model) => sum + model.size_bytes, 0),
)
const totalFiles = computed(() =>
  models.value.reduce((sum, model) => sum + model.file_count, 0),
)
const bucketName = computed(() => health.value?.s3.bucket || models.value[0]?.bucket || 'yunzhai')
const s3Connected = computed(() => health.value?.s3.ok ?? false)
const mongoConnected = computed(() => health.value?.mongo.ok ?? false)
const publicEndpoint = computed(() => runtime.value?.public_endpoint || '')
const recentModels = computed(() => models.value.slice(0, 5))

async function refreshModels(showLoading = false) {
  if (showLoading) loading.value = true

  try {
    const response = await fetchModels()
    models.value = response.items
    loadError.value = ''
  } catch (error) {
    loadError.value = errorMessage(error, '加载模型列表失败')
  } finally {
    if (showLoading) loading.value = false
  }
}

async function refreshHealth() {
  try {
    health.value = await fetchHealth()
  } catch {
    health.value = {
      status: 'degraded',
      mongo: { ok: false },
      s3: { ok: false, bucket: bucketName.value, endpoint: '' },
    }
  }
}

async function refreshRuntime() {
  try {
    runtime.value = await fetchRuntime()
  } catch {
    runtime.value = null
  }
}

async function refreshAll(showToast = false) {
  await Promise.all([refreshModels(true), refreshHealth(), refreshRuntime()])
  if (showToast) {
    notify(loadError.value ? '刷新失败，请检查后端服务' : '工作台数据已刷新')
  }
}

export function useYunzhai() {
  return {
    models,
    health,
    loading,
    loadError,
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
  }
}

