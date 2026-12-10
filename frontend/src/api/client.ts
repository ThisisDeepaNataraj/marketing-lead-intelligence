import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api/v1'

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
})

apiClient.interceptors.request.use((config) => {
  const access = localStorage.getItem('mlip_access_token')
  const activeOrgId = localStorage.getItem('mlip_active_org_id')
  if (access) {
    config.headers.Authorization = `Bearer ${access}`
  }
  if (activeOrgId) {
    config.headers['X-Organization-ID'] = activeOrgId
  }
  return config
})

let refreshPromise: Promise<string | null> | null = null

apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config
    if (error.response?.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true
      const refresh = localStorage.getItem('mlip_refresh_token')
      if (!refresh) {
        return Promise.reject(error)
      }
      if (!refreshPromise) {
        refreshPromise = axios
          .post(`${API_BASE_URL}/auth/token/refresh/`, { refresh })
          .then((res) => {
            const newAccess = res.data.access as string
            localStorage.setItem('mlip_access_token', newAccess)
            if (res.data.refresh) {
              localStorage.setItem('mlip_refresh_token', res.data.refresh)
            }
            return newAccess
          })
          .catch(() => {
            localStorage.removeItem('mlip_access_token')
            localStorage.removeItem('mlip_refresh_token')
            return null
          })
          .finally(() => {
            refreshPromise = null
          })
      }
      const newAccess = await refreshPromise
      if (newAccess) {
        originalRequest.headers.Authorization = `Bearer ${newAccess}`
        return apiClient(originalRequest)
      }
    }
    return Promise.reject(error)
  },
)
