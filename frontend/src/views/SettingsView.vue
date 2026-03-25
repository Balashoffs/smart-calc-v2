<template>
  <v-container>
    <v-card max-width="600">
      <v-card-title>Настройки Ollama</v-card-title>
      <v-card-text>
        <div class="d-flex align-center mb-4 gap-3">
          <OllamaStatus :health="health" />
          <v-btn variant="outlined" size="small" @click="refreshHealth">
            Проверить подключение
          </v-btn>
        </div>
        <v-text-field
          v-model="form.ollama_url"
          label="URL"
          variant="outlined"
          class="mb-2"
        />
        <v-text-field
          v-model.number="form.ollama_port"
          label="Порт"
          type="number"
          variant="outlined"
          class="mb-2"
        />
        <v-text-field
          v-model="form.ollama_model"
          label="Модель"
          variant="outlined"
        />
      </v-card-text>
      <v-card-actions class="pa-4">
        <v-spacer />
        <v-btn color="primary" @click="save">Сохранить</v-btn>
      </v-card-actions>
    </v-card>

    <v-snackbar v-model="saved" :timeout="2000" color="success">
      Настройки сохранены
    </v-snackbar>
  </v-container>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { storeToRefs } from 'pinia'
import OllamaStatus from '@/components/OllamaStatus.vue'
import { getSettings, updateSettings } from '@/api/settings'
import { useSettingsStore } from '@/stores/settings'

const form = ref({ ollama_url: 'http://localhost', ollama_port: 11434, ollama_model: 'llama3' })
const saved = ref(false)
const settingsStore = useSettingsStore()
const { health } = storeToRefs(settingsStore)

onMounted(async () => {
  form.value = await getSettings()
  await settingsStore.checkHealth(true)
})

async function refreshHealth() {
  await settingsStore.checkHealth(true)
}

async function save() {
  await updateSettings(form.value)
  saved.value = true
}
</script>
