<template>
  <div>
    <v-textarea
      v-model="local"
      label="Редактировать Markdown"
      variant="outlined"
      auto-grow
      rows="10"
      style="font-family: monospace;"
      @update:model-value="$emit('update:modelValue', $event)"
    />
    <v-btn color="primary" @click="$emit('save', local)">Сохранить</v-btn>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
const props = defineProps<{ modelValue: string }>()
defineEmits<{ save: [string]; 'update:modelValue': [string] }>()
const local = ref(props.modelValue)
watch(() => props.modelValue, v => { local.value = v })
</script>
