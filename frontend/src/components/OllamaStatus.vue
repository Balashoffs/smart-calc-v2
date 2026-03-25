<template>
  <v-chip :color="chipColor" :prepend-icon="chipIcon" label>
    {{ label }}
  </v-chip>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{
  health: { status: string; model_loaded: boolean; model: string } | null
}>()

const status = computed(() => {
  if (!props.health) return 'unknown'
  if (props.health.status !== 'ok') return 'error'
  if (!props.health.model_loaded) return 'warning'
  return 'ok'
})

const chipColor = computed(() => ({
  ok: 'success',
  error: 'error',
  warning: 'warning',
  unknown: 'grey',
}[status.value] ?? 'grey'))

const chipIcon = computed(() => ({
  ok: 'mdi-check-circle',
  error: 'mdi-alert-circle',
  warning: 'mdi-alert',
  unknown: 'mdi-help-circle',
}[status.value] ?? 'mdi-help-circle'))

const label = computed(() => {
  if (!props.health) return '...'
  if (props.health.status !== 'ok') return 'Ollama недоступна'
  if (!props.health.model_loaded) return `Модель ${props.health.model} не загружена`
  return `OK — ${props.health.model}`
})
</script>
