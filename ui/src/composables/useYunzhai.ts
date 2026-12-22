import { computed, ref } from 'vue'

import { errorMessage } from '@/api/client'
import { fetchDatabases } from '@/api/databases'
import { fetchHealth, fetchModels, fetchRuntime } from '@/api/models'
import type {
  DatabaseRecord,
  HealthResponse,
  ModelRecord,
  RuntimeResponse,
} from '@/types/yunzhai'

import { notify } from './useToast'

const models = ref<ModelRecord[]>([])
const databases = ref<DatabaseRecord[]>([])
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
const databaseReadyCount = computed(
  () => databases.value.filter((database) => database.status === 'ready').length,
)
const databaseUploadingCount = computed(
  () => databases.value.filter((database) => database.status === 'uploading').length,
)
const databaseFailedCount = computed(
  () => databases.value.filter((database) => database.status === 'failed').length,
)
const databaseTotalBytes = computed(() =>
  databases.value.reduce((sum, database) => sum + database.size_bytes, 0),
)

async function refreshModels(showLoading = false): Promise<string | null> {
  if (showLoading) loading.value = true

  try {
    const response = await fetchModels()
    models.value = response.items
    return null
  } catch (error) {
    return errorMessage(error, '加载模型列表失败')
  } finally {
    if (showLoading) loading.value = false
  }
}

async function refreshDatabases(): Promise<string | null> {
  try {
    const response = await fetchDatabases()
    databases.value = response.items
    return null
  } catch (error) {
    return errorMessage(error, '加载数据仓库列表失败')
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
  const [modelsError, databasesError] = await Promise.all([
    refreshModels(true),
    refreshDatabases(),
    refreshHealth(),
    refreshRuntime(),
  ])
  loadError.value = modelsError ?? databasesError ?? ''
  if (showToast) {
    notify(loadError.value ? '刷新失败，请检查后端服务' : '仓库数据已刷新')
  }
}

export function useYunzhai() {
  return {
    models,
    databases,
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
    databaseReadyCount,
    databaseUploadingCount,
    databaseFailedCount,
    databaseTotalBytes,
    refreshAll,
  }
}

