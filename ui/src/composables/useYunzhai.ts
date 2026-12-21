import { computed, reactive, ref } from 'vue'

import { errorMessage } from '@/api/client'
import {
  completeModel,
  createModel,
  failModel,
  fetchHealth,
  fetchModels,
  uploadModelFile,
} from '@/api/models'
import type { HealthResponse, ModelRecord, UploadState } from '@/types/yunzhai'

import { notify } from './useToast'

const models = ref<ModelRecord[]>([])
const health = ref<HealthResponse | null>(null)
const loading = ref(true)
const loadError = ref('')

const uploadState = reactive<UploadState>({
  active: false,
  modelId: '',
  modelName: '',
  currentFile: '',
  currentIndex: 0,
  totalFiles: 0,
  completedBytes: 0,
  currentLoaded: 0,
  totalBytes: 0,
  error: '',
})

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
const recentModels = computed(() => models.value.slice(0, 5))

const uploadPercent = computed(() => {
  if (!uploadState.active) return 0
  if (uploadState.totalBytes > 0) {
    const uploaded = uploadState.completedBytes + uploadState.currentLoaded
    return Math.min(100, Math.round((uploaded / uploadState.totalBytes) * 100))
  }
  if (uploadState.totalFiles > 0) {
    return Math.round(((uploadState.currentIndex - 1) / uploadState.totalFiles) * 100)
  }
  return 0
})

function replaceModel(record: ModelRecord) {
  const index = models.value.findIndex((model) => model.id === record.id)
  if (index === -1) {
    models.value = [record, ...models.value]
    return
  }
  models.value.splice(index, 1, record)
}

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

async function refreshAll(showToast = false) {
  await Promise.all([refreshModels(true), refreshHealth()])
  if (showToast) {
    notify(loadError.value ? '刷新失败，请检查后端服务' : '工作台数据已刷新')
  }
}

function folderNameOf(file: File): string {
  const path = (file.webkitRelativePath || file.name).replaceAll('\\', '/')
  const segments = path.split('/').filter(Boolean)
  return segments.length > 1 ? (segments[0] ?? '未命名模型') : '未命名模型'
}

function relativePathOf(file: File): string {
  const path = (file.webkitRelativePath || file.name).replaceAll('\\', '/')
  const segments = path.split('/').filter(Boolean)
  if (segments.length > 1) segments.shift()
  return segments.join('/') || file.name
}

async function uploadFolder(files: File[]) {
  if (!files.length || uploadState.active) return

  const firstFile = files[0]
  if (!firstFile) return

  const modelName = folderNameOf(firstFile)
  let modelId = ''

  Object.assign(uploadState, {
    active: true,
    modelId: '',
    modelName,
    currentFile: '',
    currentIndex: 0,
    totalFiles: files.length,
    completedBytes: 0,
    currentLoaded: 0,
    totalBytes: files.reduce((sum, file) => sum + file.size, 0),
    error: '',
  })

  try {
    const created = await createModel(modelName, modelName)
    modelId = created.id
    uploadState.modelId = created.id
    replaceModel(created)

    let completedBytes = 0
    for (const [index, file] of files.entries()) {
      const relativePath = relativePathOf(file)
      uploadState.currentIndex = index + 1
      uploadState.currentFile = relativePath
      uploadState.currentLoaded = 0

      const result = await uploadModelFile(created.id, file, relativePath, (loaded) => {
        uploadState.currentLoaded = loaded
      })

      completedBytes += file.size
      uploadState.completedBytes = completedBytes
      uploadState.currentLoaded = 0
      if (result.model) replaceModel(result.model)
    }

    const completed = await completeModel(created.id)
    replaceModel(completed)
    notify(`模型“${modelName}”已上传到 ${bucketName.value} 存储桶`)
  } catch (error) {
    const message = errorMessage(error, '上传失败')
    uploadState.error = message

    if (modelId) {
      try {
        replaceModel(await failModel(modelId, message))
      } catch {
        // 保留原始上传错误。
      }
    }
    notify(`上传失败：${message}`)
  } finally {
    uploadState.active = false
    uploadState.currentFile = ''
    uploadState.currentIndex = 0
    uploadState.currentLoaded = 0
    if (modelId) await refreshModels()
  }
}

function clearUploadError() {
  uploadState.error = ''
}

export function useYunzhai() {
  return {
    models,
    health,
    loading,
    loadError,
    uploadState,
    readyCount,
    uploadingCount,
    failedCount,
    totalBytes,
    totalFiles,
    bucketName,
    s3Connected,
    mongoConnected,
    recentModels,
    uploadPercent,
    refreshAll,
    uploadFolder,
    clearUploadError,
  }
}

