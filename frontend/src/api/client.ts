import axios from 'axios'

const client = axios.create({
  baseURL: '/api',
  withCredentials: true,
})

const TOKEN_KEY = 'auth_token'

// Load persisted token on startup
let accessToken: string | null = localStorage.getItem(TOKEN_KEY)

export function setToken(token: string) {
  accessToken = token
  localStorage.setItem(TOKEN_KEY, token)
}
export function clearToken() {
  accessToken = null
  localStorage.removeItem(TOKEN_KEY)
}

client.interceptors.request.use((config) => {
  if (accessToken) config.headers.Authorization = `Bearer ${accessToken}`
  return config
})

client.interceptors.response.use(
  (res) => res,
  async (error) => {
    if (error.response?.status === 401) {
      clearToken()
      window.location.href = '/login'
    }
    return Promise.reject(error)
  }
)

export default client
