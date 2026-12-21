export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

function detailFromPayload(payload: unknown): string | null {
  if (!payload || typeof payload !== 'object' || !('detail' in payload)) return null

  const detail = payload.detail
  if (typeof detail === 'string') return detail
  if (!Array.isArray(detail)) return null

  const messages = detail
    .map((item) => {
      if (item && typeof item === 'object' && 'msg' in item && typeof item.msg === 'string') {
        return item.msg
      }
      return null
    })
    .filter((item): item is string => Boolean(item))

  return messages.length ? messages.join('；') : null
}

export async function apiFetch<T>(input: RequestInfo | URL, init?: RequestInit): Promise<T> {
  const response = await fetch(input, init)
  let payload: unknown

  try {
    payload = await response.json()
  } catch {
    payload = null
  }

  if (!response.ok) {
    throw new ApiError(
      detailFromPayload(payload) ?? `请求失败（${response.status}）`,
      response.status,
    )
  }

  return payload as T
}

export function errorMessage(error: unknown, fallback: string): string {
  return error instanceof Error && error.message ? error.message : fallback
}

