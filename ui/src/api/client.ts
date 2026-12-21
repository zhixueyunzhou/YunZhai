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

async function errorFromResponse(response: Response): Promise<ApiError> {
  let payload: unknown
  try {
    payload = await response.json()
  } catch {
    payload = null
  }
  return new ApiError(
    detailFromPayload(payload) ?? `请求失败（${response.status}）`,
    response.status,
  )
}

export async function apiFetch<T>(input: RequestInfo | URL, init?: RequestInit): Promise<T> {
  const response = await fetch(input, init)
  if (!response.ok) {
    throw await errorFromResponse(response)
  }

  try {
    return (await response.json()) as T
  } catch {
    throw new ApiError('服务端返回了无法解析的 JSON', response.status)
  }
}

export async function apiFetchText(input: RequestInfo | URL, init?: RequestInit): Promise<string> {
  const response = await fetch(input, init)
  if (!response.ok) {
    throw await errorFromResponse(response)
  }
  return response.text()
}

export function errorMessage(error: unknown, fallback: string): string {
  return error instanceof Error && error.message ? error.message : fallback
}

