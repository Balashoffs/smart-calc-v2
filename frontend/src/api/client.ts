import axios from 'axios'

const client = axios.create({
  baseURL: '/api',
  withCredentials: true,
})

// Store token in memory
let accessToken: string | null = null

export function setToken(token: string) { accessToken = token }
export function clearToken() { accessToken = null }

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
