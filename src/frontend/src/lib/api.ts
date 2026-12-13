let csrfToken = ''

export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message)
    this.name = 'ApiError'
  }
}

async function refreshCsrf() {
  const response = await fetch('/api/auth/csrf', { credentials: 'include' })
  if (!response.ok) throw new Error('Não foi possível preparar a sessão segura.')
  const payload = await response.json()
  csrfToken = payload.csrf_token
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const method = (options.method || 'GET').toUpperCase()
  if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method) && !csrfToken) await refreshCsrf()
  const headers = new Headers(options.headers)
  if (options.body && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json')
  if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) headers.set('X-CSRF-Token', csrfToken)
  const response = await fetch(path, { ...options, method, headers, credentials: 'include' })
  const payload = await response.json().catch(() => ({}))
  if (!response.ok) {
    if (response.status === 401) csrfToken = ''
    throw new ApiError(payload.detail || 'Ocorreu um erro ao falar com o servidor.', response.status)
  }
  return payload as T
}

export async function renewCsrf() {
  csrfToken = ''
  await refreshCsrf()
}
