import { apiFetch, apiFetchText } from './client'
import type {
  DatabaseDetails,
  DatabaseRecord,
  DatabasesResponse,
  DeleteDatabaseResponse,
} from '@/types/yunzhai'

export function fetchDatabases(): Promise<DatabasesResponse> {
  return apiFetch<DatabasesResponse>('/api/databases')
}

export function fetchDatabaseDetails(databaseId: string): Promise<DatabaseDetails> {
  return apiFetch<DatabaseDetails>(`/api/databases/${encodeURIComponent(databaseId)}`)
}

export function updateDatabaseName(
  databaseId: string,
  name: string,
): Promise<DatabaseRecord> {
  return apiFetch<DatabaseRecord>(`/api/databases/${encodeURIComponent(databaseId)}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name }),
  })
}

export function deleteDatabase(
  databaseId: string,
  confirmName: string,
): Promise<DeleteDatabaseResponse> {
  return apiFetch<DeleteDatabaseResponse>(
    `/api/databases/${encodeURIComponent(databaseId)}`,
    {
      method: 'DELETE',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ confirm_name: confirmName }),
    },
  )
}

export function databaseFileUrl(databaseId: string, relativePath: string): string {
  const encodedPath = relativePath
    .replaceAll('\\', '/')
    .split('/')
    .filter(Boolean)
    .map((segment) => encodeURIComponent(segment))
    .join('/')
  return `/api/databases/${encodeURIComponent(databaseId)}/files/${encodedPath}`
}

export function fetchDatabaseFileText(
  databaseId: string,
  relativePath: string,
  signal?: AbortSignal,
): Promise<string> {
  return apiFetchText(databaseFileUrl(databaseId, relativePath), { signal })
}
