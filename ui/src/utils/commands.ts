import type { DatabaseRecord, ModelRecord, RepositoryKind } from '@/types/yunzhai'
import { repoNameParts } from './format'

function quoteShellArg(value: string): string {
  if (/^[A-Za-z0-9_./:@%+,-]+$/.test(value)) return value
  return `"${value.replaceAll('\\', '\\\\').replaceAll('"', '\\"')}"`
}

function safeDirectoryName(name: string, fallback = 'model'): string {
  const { namespace, repository } = repoNameParts(name)
  return [namespace, repository].filter(Boolean).join('/') || fallback
}

export function buildUploadCommand(
  endpoint: string,
  kind: RepositoryKind = 'model',
): string {
  if (kind === 'database') {
    return [
      'yunzhai upload ./mysql/prod-backup',
      '--dataset mysql/prod-backup',
      `--endpoint ${quoteShellArg(endpoint)}`,
    ].join(' ')
  }
  return [
    'yunzhai upload ./Qwen/Qwen3.5-0.8B',
    '--model Qwen/Qwen3.5-0.8B',
    `--endpoint ${quoteShellArg(endpoint)}`,
  ].join(' ')
}

export function buildDownloadCommand(
  model: Pick<ModelRecord | DatabaseRecord, 'id' | 'name'>,
  endpoint: string,
  kind: RepositoryKind = 'model',
): string {
  const repoId = repoNameParts(model.name).full
  const selector = kind === 'database' ? '--dataset' : '--model'
  return [
    'yunzhai download',
    selector,
    quoteShellArg(repoId),
    '--local_dir',
    quoteShellArg(
      `./${safeDirectoryName(repoId, kind === 'database' ? 'database' : 'model')}`,
    ),
    `--endpoint ${quoteShellArg(endpoint)}`,
  ].join(' ')
}

