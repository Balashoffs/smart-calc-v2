<template>
  <v-app>
    <v-app-bar color="primary" elevation="2">
      <v-toolbar-title>SmartCalc v2</v-toolbar-title>
      <v-spacer />
      <v-btn variant="text" to="/sessions">Спецификации</v-btn>
      <v-btn variant="text" to="/settings">Настройки</v-btn>
      <v-btn variant="text" @click="auth.logout()">Выйти</v-btn>
    </v-app-bar>
    <v-main>
      <router-view />
    </v-main>
  </v-app>
</template>

<script setup lang="ts">
import { useAuthStore } from '@/stores/auth'
const auth = useAuthStore()
</script>
