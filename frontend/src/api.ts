export type Profile = {
  id: number
  username: string
  email: string
  first_name: string
  last_name: string
  city: string
}

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

function validationMessages(value: unknown, label = ''): string[] {
  if (typeof value === 'string') return [label ? `${label}: ${value}` : value]
  if (Array.isArray(value)) return value.flatMap((item) => validationMessages(item, label))
  if (value && typeof value === 'object') {
    return Object.entries(value).flatMap(([field, detail]) =>
      validationMessages(detail, ['detail', 'non_field_errors'].includes(field) ? label : field.replaceAll('_', ' ')),
    )
  }
  return []
}

export async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`/api/v1${path}`, {
    credentials: 'same-origin',
    ...options,
    headers: { Accept: 'application/json', ...options.headers },
  })

  if (response.status === 204) return undefined as T

  const json = response.headers.get('content-type')?.includes('application/json')
  const data = json ? await response.json() : null

  if (!response.ok || data === null) {
    const messages = validationMessages(data)
    throw new ApiError(response.status, messages.join(' ') || 'The API is unavailable. Try again.')
  }

  return data as T
}

export async function write<T>(
  path: string, method: 'POST' | 'PATCH' | 'PUT' | 'DELETE', data?: object, signal?: AbortSignal,
): Promise<T> {
  const { csrfToken } = await request<{ csrfToken: string }>('/auth/csrf/', { signal })
  const upload = data instanceof FormData
  return request<T>(path, {
    method,
    signal,
    headers: upload ? { 'X-CSRFToken': csrfToken } : { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken },
    body: upload ? data : data === undefined ? undefined : JSON.stringify(data),
  })
}

export const api = {
  health: (signal: AbortSignal) => request<{ status: 'ok'; database: 'ok' }>('/health/', { signal }),
  profile: (signal?: AbortSignal) => request<Profile>('/auth/profile/', { signal }),
  login: (data: { username: string; password: string }) => write<Profile>('/auth/login/', 'POST', data),
  register: (data: { username: string; email: string; password: string }) =>
    write<Profile>('/auth/register/', 'POST', data),
  logout: () => write<void>('/auth/logout/', 'POST'),
  updateProfile: (data: Pick<Profile, 'first_name' | 'last_name' | 'city'>) =>
    write<Profile>('/auth/profile/', 'PATCH', data),
  resetPassword: (email: string) =>
    write<{ detail: string }>('/auth/password-reset/', 'POST', { email }),
}

export function errorMessage(error: unknown) {
  return error instanceof ApiError ? error.message : 'Could not connect to TruePack. Try again.'
}
