import { apiFetch, apiFetchText } from './client'
import type {
  DeleteModelResponse,
  HealthResponse,
  ModelDetails,
  ModelRecord,
  ModelsResponse,
  RuntimeResponse,
} from '@/types/yunzhai'

export function fetchHealth(): Promise<HealthResponse> {
  return apiFetch<HealthResponse>('/api/health')
}

export function fetchModels(): Promise<ModelsResponse> {
  return apiFetch<ModelsResponse>('/api/models')
}

export function fetchRuntime(): Promise<RuntimeResponse> {
  return apiFetch<RuntimeResponse>('/api/runtime')
}

export function fetchModelDetails(modelId: string): Promise<ModelDetails> {
  return apiFetch<ModelDetails>(`/api/models/${encodeURIComponent(modelId)}`)
}

export function updateModelName(modelId: string, name: string): Promise<ModelRecord> {
  return apiFetch<ModelRecord>(`/api/models/${encodeURIComponent(modelId)}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name }),
  })
}

export function deleteModel(
  modelId: string,
  confirmName: string,
): Promise<DeleteModelResponse> {
  return apiFetch<DeleteModelResponse>(`/api/models/${encodeURIComponent(modelId)}`, {
    method: 'DELETE',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ confirm_name: confirmName }),
  })
}

export function modelFileUrl(modelId: string, relativePath: string): string {
  const encodedPath = relativePath
    .replaceAll('\\', '/')
    .split('/')
    .filter(Boolean)
    .map((segment) => encodeURIComponent(segment))
    .join('/')
  return `/api/models/${encodeURIComponent(modelId)}/files/${encodedPath}`
}

export function fetchModelFileText(
  modelId: string,
  relativePath: string,
  signal?: AbortSignal,
): Promise<string> {
  return apiFetchText(modelFileUrl(modelId, relativePath), { signal })
}
