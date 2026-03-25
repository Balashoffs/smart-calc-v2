<template>
  <v-container class="fill-height d-flex align-center justify-center">
    <v-card max-width="420" width="100%" elevation="4">
      <v-card-title class="text-h5 pa-6 pb-2">SmartCalc v2</v-card-title>
      <v-card-text class="pa-6 pt-2">
        <form @submit.prevent="handleLogin" autocomplete="off">
          <v-text-field
            v-model="email"
            label="Email"
            type="email"
            variant="outlined"
            autocomplete="off"
            class="mb-3"
          />
          <v-text-field
            v-model="password"
            label="Пароль"
            type="password"
            variant="outlined"
            autocomplete="new-password"
            class="mb-3"
          />
          <v-alert
            v-if="error"
            type="error"
            density="compact"
            class="mb-3"
          >{{ error }}</v-alert>
          <v-btn block color="primary" type="submit" :loading="loading" size="large">
            Войти
          </v-btn>
        </form>
      </v-card-text>
    </v-card>
  </v-container>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const email = ref('')
const password = ref('')
const loading = ref(false)
const error = ref('')
const router = useRouter()
const auth = useAuthStore()

async function handleLogin() {
  loading.value = true
  error.value = ''
  try {
    await auth.login(email.value, password.value)
    router.push('/sessions')
  } catch (err: any) {
    if (err.response?.status === 401) {
      error.value = 'Неверный email или пароль'
    } else if (err.response) {
      error.value = `Ошибка сервера (${err.response.status})`
    } else {
      error.value = 'Не удалось подключиться к серверу'
    }
  } finally {
    loading.value = false
  }
}
</script>
