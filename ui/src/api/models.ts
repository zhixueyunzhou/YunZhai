import { apiFetch } from './client'
import type {
  HealthResponse,
  ModelDetails,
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
