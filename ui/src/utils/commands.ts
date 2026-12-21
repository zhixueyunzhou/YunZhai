import type { ModelRecord } from '@/types/yunzhai'
import { repoNameParts } from './format'

function quoteShellArg(value: string): string {
  if (/^[A-Za-z0-9_./:@%+,-]+$/.test(value)) return value
  return `"${value.replaceAll('\\', '\\\\').replaceAll('"', '\\"')}"`
}

function safeDirectoryName(name: string): string {
  const { namespace, repository } = repoNameParts(name)
  return [namespace, repository].filter(Boolean).join('/') || 'model'
}

export function buildUploadCommand(endpoint: string): string {
  return [
    'yunzhai upload ./Qwen/Qwen3.5-0.8B',
    `--endpoint ${quoteShellArg(endpoint)}`,
  ].join(' ')
}

export function buildDownloadCommand(
  model: Pick<ModelRecord, 'id' | 'name'>,
  endpoint: string,
): string {
  const repoId = repoNameParts(model.name).full
  return [
    'yunzhai download',
    quoteShellArg(repoId),
    quoteShellArg(`./${safeDirectoryName(repoId)}`),
    `--endpoint ${quoteShellArg(endpoint)}`,
  ].join(' ')
}

