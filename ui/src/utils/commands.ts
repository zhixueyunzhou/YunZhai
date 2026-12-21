import type { ModelRecord } from '@/types/yunzhai'

function quoteShellArg(value: string): string {
  if (/^[A-Za-z0-9_./:@%+,-]+$/.test(value)) return value
  return `"${value.replaceAll('\\', '\\\\').replaceAll('"', '\\"')}"`
}

function safeDirectoryName(name: string): string {
  const cleaned = name.replaceAll('/', '_').replaceAll('\\', '_').trim()
  return cleaned && cleaned !== '.' && cleaned !== '..' ? cleaned : 'model'
}

export function buildUploadCommand(endpoint: string): string {
  return [
    'yunzhai upload ./my-model',
    '--name my-model',
    `--endpoint ${quoteShellArg(endpoint)}`,
  ].join(' ')
}

export function buildDownloadCommand(
  model: Pick<ModelRecord, 'id' | 'name'>,
  endpoint: string,
): string {
  return [
    'yunzhai download',
    quoteShellArg(model.id),
    quoteShellArg(`./${safeDirectoryName(model.name)}`),
    `--endpoint ${quoteShellArg(endpoint)}`,
  ].join(' ')
}

