<template>
  <v-dialog :model-value="open" max-width="500" @update:model-value="!$event && $emit('close')">
    <v-card>
      <v-card-title class="text-h6">Извлечение данных (ИИ)</v-card-title>
      <v-card-text>
        <div v-if="loading" class="d-flex justify-center pa-4">
          <v-progress-circular color="primary" indeterminate />
        </div>
        <template v-else-if="parseError">
          <v-alert type="warning" density="compact" class="mb-2">
            Не удалось разобрать ответ LLM
          </v-alert>
          <v-sheet border class="pa-2 mt-2">
            <pre style="font-family: monospace; white-space: pre-wrap; font-size: 13px;">{{ rawText }}</pre>
          </v-sheet>
        </template>
        <template v-else>
          <p class="mb-3"><strong>Наименование:</strong> {{ name }}</p>
          <v-text-field v-model="form.article" label="Артикул" variant="outlined" density="compact" class="mb-2" />
          <v-text-field v-model="form.manufacturer" label="Производитель" variant="outlined" density="compact" class="mb-2" />
          <v-text-field v-model="form.type_mark" label="Тип/Марка" variant="outlined" density="compact" />
        </template>
      </v-card-text>
      <v-card-actions>
        <v-spacer />
        <v-btn variant="text" @click="$emit('close')">Закрыть</v-btn>
        <v-btn color="primary" :disabled="parseError || loading" @click="$emit('apply', form)">Применить</v-btn>
      </v-card-actions>
    </v-card>
  </v-dialog>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { extract } from '@/api/ollama'

const props = defineProps<{ open: boolean; name: string }>()
const emit = defineEmits<{
  apply: [{ article: string; manufacturer: string; type_mark: string }]
  close: []
}>()

const loading = ref(false)
const parseError = ref(false)
const rawText = ref('')
const form = ref({ article: '', manufacturer: '', type_mark: '' })

watch(() => props.open, async (val) => {
  if (!val) return
  loading.value = true
  parseError.value = false
  rawText.value = ''
  form.value = { article: '', manufacturer: '', type_mark: '' }
  try {
    const result = await extract(props.name)
    if (result.parsed) {
      form.value = {
        article: result.article ?? '',
        manufacturer: result.manufacturer ?? '',
        type_mark: result.type_mark ?? '',
      }
    } else {
      parseError.value = true
      rawText.value = result.raw_text
    }
  } catch {
    parseError.value = true
    rawText.value = 'Ollama недоступна'
  } finally {
    loading.value = false
  }
})
</script>
