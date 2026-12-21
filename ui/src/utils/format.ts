import type { ModelStatus } from '@/types/yunzhai'

export function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB', 'TB']
  const exponent = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1)
  const value = bytes / 1024 ** exponent
  const digits = exponent === 0 || value >= 100 ? 0 : value >= 10 ? 1 : 2
  return `${value.toFixed(digits)} ${units[exponent]}`
}

export function formatTime(value: string): string {
  const timestamp = new Date(value).getTime()
  if (!Number.isFinite(timestamp)) return '-'

  const elapsed = Math.max(0, Date.now() - timestamp)
  const minute = 60_000
  const hour = 60 * minute
  const day = 24 * hour

  if (elapsed < minute) return '刚刚'
  if (elapsed < hour) return `${Math.floor(elapsed / minute)} 分钟前`
  if (elapsed < day) return `${Math.floor(elapsed / hour)} 小时前`
  if (elapsed < 7 * day) return `${Math.floor(elapsed / day)} 天前`

  return new Intl.DateTimeFormat('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(timestamp))
}

export function formatDateTime(value: string | null): string {
  if (!value) return '-'
  const timestamp = new Date(value).getTime()
  if (!Number.isFinite(timestamp)) return '-'
  return new Intl.DateTimeFormat('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(timestamp))
}

export interface RepoNameParts {
  namespace: string
  repository: string
  full: string
}

export function repoNameParts(name: string): RepoNameParts {
  const normalized = name.replaceAll('\\', '/').replace(/\/+/g, '/').replace(/^\/|\/$/g, '')
  const segments = normalized.split('/').filter(Boolean)
  if (segments.length >= 2) {
    return {
      namespace: segments.slice(0, -1).join('/'),
      repository: segments.at(-1) ?? normalized,
      full: normalized,
    }
  }
  return {
    namespace: '',
    repository: normalized || name,
    full: normalized || name,
  }
}

export function monogram(name: string): string {
  return repoNameParts(name).repository.trim().charAt(0).toUpperCase() || 'M'
}

export function statusLabel(status: ModelStatus): string {
  if (status === 'ready') return '已存储'
  if (status === 'failed') return '上传失败'
  return '上传中'
}

export function statusClass(status: ModelStatus): string {
  if (status === 'ready') return 'bg-jade-light text-jade'
  if (status === 'failed') return 'bg-[#f5e3df] text-[#a84e3a]'
  return 'bg-[#f2eddc] text-[#80652a]'
}

export function statusDotClass(status: ModelStatus): string {
  if (status === 'ready') return 'bg-[#3c9a76]'
  if (status === 'failed') return 'bg-[#c8563e]'
  return 'bg-[#b89a3d]'
}

