import client, { setToken, clearToken } from './client'

export async function login(email: string, password: string) {
  const resp = await client.post('/auth/login', { email, password })
  setToken(resp.data.access_token)
  return resp.data
}

export async function logout() {
  clearToken()
}
