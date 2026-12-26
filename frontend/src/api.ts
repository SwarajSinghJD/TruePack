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

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`/api/v1${path}`, {
    credentials: 'same-origin',
    ...options,
    headers: { Accept: 'application/json', ...options.headers },
  })

  if (response.status === 204) return undefined as T

  const json = response.headers.get('content-type')?.includes('application/json')
  const data = json ? await response.json() : null

  if (!response.ok || data === null) {
    const messages = data && typeof data === 'object'
      ? Object.entries(data).flatMap(([field, value]) => {
          const label = field === 'non_field_errors' ? '' : `${field.replaceAll('_', ' ')}: `
          if (field === 'detail' && typeof value === 'string') return [value]
          if (Array.isArray(value)) {
            return value.filter((item) => typeof item === 'string').map((item) => label + item)
          }
          return []
        })
      : []
    throw new ApiError(response.status, messages.join(' ') || 'The API is unavailable. Try again.')
  }

  return data as T
}

async function write<T>(path: string, method: 'POST' | 'PATCH', data?: object): Promise<T> {
  const { csrfToken } = await request<{ csrfToken: string }>('/auth/csrf/')
  return request<T>(path, {
    method,
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken },
    body: data === undefined ? undefined : JSON.stringify(data),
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
  return error instanceof ApiError ? error.message : 'Could not connect to PetStop. Try again.'
}
