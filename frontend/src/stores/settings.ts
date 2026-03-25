import { defineStore } from 'pinia'
import { ref } from 'vue'
import { checkHealth as apiHealth } from '@/api/ollama'

export const useSettingsStore = defineStore('settings', () => {
  const health = ref<any>(null)
  let lastChecked = 0
  const TTL_MS = 30_000

  async function checkHealth(force = false) {
    if (!force && Date.now() - lastChecked < TTL_MS && health.value) return health.value
    health.value = await apiHealth()
    lastChecked = Date.now()
    return health.value
  }

  return { health, checkHealth }
})
