import { apiFetch } from './client'
import type { StorageBrowseResponse } from '@/types/yunzhai'

export interface FetchStorageObjectsOptions {
  prefix?: string
  pageSize?: number
  continuationToken?: string | null
  signal?: AbortSignal
}

export function fetchStorageObjects(
  options: FetchStorageObjectsOptions = {},
): Promise<StorageBrowseResponse> {
  const params = new URLSearchParams()
  if (options.prefix) params.set('prefix', options.prefix)
  if (options.pageSize) params.set('page_size', String(options.pageSize))
  if (options.continuationToken) {
    params.set('continuation_token', options.continuationToken)
  }
  const query = params.toString()
  return apiFetch<StorageBrowseResponse>(
    `/api/storage/objects${query ? `?${query}` : ''}`,
    { signal: options.signal },
  )
}
