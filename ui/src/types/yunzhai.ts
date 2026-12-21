export type ModelStatus = 'uploading' | 'ready' | 'failed'
export type ModelFilter = '全部' | '已存储' | '上传中' | '失败'

export interface ModelRecord {
  id: string
  name: string
  source_folder: string
  bucket: string
  prefix: string
  status: ModelStatus
  file_count: number
  size_bytes: number
  error: string | null
  created_at: string
  updated_at: string
}

export interface ModelsResponse {
  items: ModelRecord[]
  total: number
  total_bytes: number
}

export interface HealthResponse {
  status: 'ok' | 'degraded'
  mongo: {
    ok: boolean
  }
  s3: {
    ok: boolean
    bucket: string
    endpoint: string
  }
}

export interface UploadState {
  active: boolean
  modelId: string
  modelName: string
  currentFile: string
  currentIndex: number
  totalFiles: number
  completedBytes: number
  currentLoaded: number
  totalBytes: number
  error: string
}

export interface UploadFileResponse {
  model_id: string
  relative_path: string
  object_key: string
  size_bytes: number
  etag: string | null
  model: ModelRecord | null
}

