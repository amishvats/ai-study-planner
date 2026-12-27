import type { TokenResponse } from './types'

const BASE_URL: string = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'
const TOKEN_KEY = 'study-planner-token'

// Fired when the server says our token is no longer valid, so the app can log the user out.
export const AUTH_EXPIRED_EVENT = 'auth-expired'

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setToken(token: string | null): void {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

/** FastAPI errors look like {detail: "text"} or {detail: [{loc, msg}, ...]} for validation. Make both readable. */
function errorMessage(body: unknown, fallback: string): string {
  const detail = (body as { detail?: unknown } | null)?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail
      .map((d: { loc?: unknown[]; msg?: string }) => {
        const field = (d.loc ?? []).filter((p) => p !== 'body').join('.')
        const msg = (d.msg ?? 'Invalid value').replace(/^Value error, /, '')
        return field ? `${field}: ${msg}` : msg
      })
      .join('\n')
  }
  return fallback
}

interface RequestOptions {
  method?: string
  json?: unknown // sent as a JSON body
  form?: Record<string, string> // sent as a form body (only the login endpoint wants this)
  files?: FormData // sent as a file upload
}

async function request<T>(path: string, { method = 'GET', json, form, files }: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = {}
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`

  let body: BodyInit | undefined
  if (json !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(json)
  } else if (form) {
    body = new URLSearchParams(form) // the browser sets the form Content-Type itself
  } else if (files) {
    body = files // for uploads the browser must set the Content-Type itself (it adds the boundary)
  }

  let res: Response
  try {
    res = await fetch(BASE_URL + path, { method, headers, body })
  } catch {
    throw new ApiError(0, "Can't reach the server. Is the backend running?")
  }

  if (!res.ok) {
    const data = await res.json().catch(() => null)
    // A 401 on a normal request means our saved token expired. (Login itself returns 401 for a wrong password.)
    if (res.status === 401 && token && !path.startsWith('/auth/')) {
      setToken(null)
      window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT))
    }
    throw new ApiError(res.status, errorMessage(data, `Request failed (${res.status})`))
  }
  if (res.status === 204) return undefined as T
  return (await res.json()) as T
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, json?: unknown) => request<T>(path, { method: 'POST', json }),
  put: <T>(path: string, json?: unknown) => request<T>(path, { method: 'PUT', json }),
  patch: <T>(path: string, json?: unknown) => request<T>(path, { method: 'PATCH', json }),
  delete: <T = void>(path: string) => request<T>(path, { method: 'DELETE' }),
  upload: <T>(path: string, files: FormData) => request<T>(path, { method: 'POST', files }),

  // The login endpoint follows the OAuth2 form standard: fields are called "username" and "password".
  login: (email: string, password: string) =>
    request<TokenResponse>('/auth/login', { method: 'POST', form: { username: email, password } }),

  // Trades the current (still valid) token for a fresh one, so the 15 days restart from this visit.
  refresh: () => request<TokenResponse>('/auth/refresh', { method: 'POST' }),
}
