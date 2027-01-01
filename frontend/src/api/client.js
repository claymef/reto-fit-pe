import axios from 'axios'

const apiOrigin = import.meta.env.VITE_API_BASE_URL
  || (import.meta.env.DEV ? 'http://localhost:8000' : '')
const normalizedApiOrigin = apiOrigin.replace(/\/+$/, '').replace(/\/api\/v1$/, '')

const api = axios.create({
  baseURL: `${normalizedApiOrigin}/api/v1`,
  withCredentials: true,
  headers: { 'Content-Type': 'application/json' },
})

function clearSlowRequestTimer(config) {
  if (config?._slowRequestTimer != null) {
    window.clearTimeout(config._slowRequestTimer)
    delete config._slowRequestTimer
  }
}

let accessToken = null
let refreshRequest = null

export function setAccessToken(token) {
  accessToken = token
}

function readCookie(name) {
  const match = document.cookie.match(new RegExp(`(?:^|; )${name}=([^;]*)`))
  return match ? decodeURIComponent(match[1]) : null
}

export async function csrfHeader() {
  let token = readCookie('csrftoken')
  if (!token) {
    const response = await api.get('/auth/csrf')
    token = response.data.csrf_token || readCookie('csrftoken')
  }
  if (!token) {
    throw new Error('No se pudo preparar la protección de seguridad. Recarga la página e inténtalo nuevamente.')
  }
  return { 'X-CSRFToken': token }
}

api.interceptors.request.use((config) => {
  if (accessToken) {
    config.headers.Authorization = `Bearer ${accessToken}`
  }
  config._slowRequestTimer = window.setTimeout(() => {
    window.dispatchEvent(new Event('retofit:slow-request'))
  }, 6000)
  return config
})

api.interceptors.response.use(
  (response) => {
    clearSlowRequestTimer(response.config)
    return response
  },
  async (error) => {
    clearSlowRequestTimer(error.config)
    const originalRequest = error.config
    const status = error.response?.status
    const url = originalRequest?.url || ''
    const isAuthRequest = /\/auth\/(login|register|refresh|csrf)/.test(url)

    if (status !== 401 || !originalRequest || originalRequest._retried || isAuthRequest) {
      return Promise.reject(error)
    }

    originalRequest._retried = true
    try {
      refreshRequest ??= csrfHeader()
        .then((headers) => api.post('/auth/refresh', {}, { headers }))
        .then((response) => response.data.access_token)
        .finally(() => {
          refreshRequest = null
        })
      const newToken = await refreshRequest
      setAccessToken(newToken)
      originalRequest.headers.Authorization = `Bearer ${newToken}`
      return api(originalRequest)
    } catch (refreshError) {
      setAccessToken(null)
      window.dispatchEvent(new Event('retofit:session-expired'))
      return Promise.reject(refreshError)
    }
  },
)

export default api
