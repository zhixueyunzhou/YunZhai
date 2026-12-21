import { apiFetch } from './client'
import type {
  RestartResponse,
  SettingsResponse,
  UpdateSettingsRequest,
} from '@/types/yunzhai'

export function fetchSettings(): Promise<SettingsResponse> {
  return apiFetch<SettingsResponse>('/api/settings')
}

export function updateSettings(payload: UpdateSettingsRequest): Promise<SettingsResponse> {
  return apiFetch<SettingsResponse>('/api/settings', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export function requestServiceRestart(): Promise<RestartResponse> {
  return apiFetch<RestartResponse>('/api/system/restart', {
    method: 'POST',
  })
}

