import { defineStore } from 'pinia'
import { ref } from 'vue'
import { login as apiLogin, logout as apiLogout } from '@/api/auth'

export const useAuthStore = defineStore('auth', () => {
  const isAuthenticated = ref(!!localStorage.getItem('auth_token'))

  async function login(email: string, password: string) {
    await apiLogin(email, password)
    isAuthenticated.value = true
  }

  async function logout() {
    await apiLogout()
    isAuthenticated.value = false
  }

  return { isAuthenticated, login, logout }
})
