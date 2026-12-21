import { ApiError, apiFetch } from './client'
import type {
  HealthResponse,
  ModelRecord,
  ModelsResponse,
  UploadFileResponse,
} from '@/types/yunzhai'

export function fetchHealth(): Promise<HealthResponse> {
  return apiFetch<HealthResponse>('/api/health')
}

export function fetchModels(): Promise<ModelsResponse> {
  return apiFetch<ModelsResponse>('/api/models')
}

export function createModel(name: string, sourceFolder: string): Promise<ModelRecord> {
  return apiFetch<ModelRecord>('/api/models', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, source_folder: sourceFolder }),
  })
}

export function completeModel(modelId: string): Promise<ModelRecord> {
  return apiFetch<ModelRecord>(`/api/models/${encodeURIComponent(modelId)}/complete`, {
    method: 'POST',
  })
}

export function failModel(modelId: string, reason: string): Promise<ModelRecord> {
  const query = reason.trim() ? `?reason=${encodeURIComponent(reason.trim())}` : ''
  return apiFetch<ModelRecord>(`/api/models/${encodeURIComponent(modelId)}/fail${query}`, {
    method: 'POST',
  })
}

export function uploadModelFile(
  modelId: string,
  file: File,
  relativePath: string,
  onProgress: (loaded: number) => void,
): Promise<UploadFileResponse> {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest()
    request.open('POST', `/api/models/${encodeURIComponent(modelId)}/files`)

    request.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(event.loaded)
    }

    request.onerror = () => {
      reject(new Error('网络连接中断，文件未上传完成'))
    }

    request.onload = () => {
      let payload: UploadFileResponse | null = null
      try {
        payload = JSON.parse(request.responseText) as UploadFileResponse
      } catch {
        payload = null
      }

      if (request.status >= 200 && request.status < 300 && payload) {
        resolve(payload)
        return
      }

      const detail =
        payload && typeof payload === 'object' && 'detail' in payload
          ? (payload as unknown as { detail?: unknown }).detail
          : null
      reject(
        new ApiError(
          typeof detail === 'string' ? detail : `上传失败（${request.status}）`,
          request.status,
        ),
      )
    }

    const form = new FormData()
    form.append('relative_path', relativePath)
    form.append('file', file, file.name)
    request.send(form)
  })
}

