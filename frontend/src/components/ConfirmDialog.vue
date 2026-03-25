<template>
  <v-dialog :model-value="open" max-width="400" persistent>
    <v-card>
      <v-card-title class="text-h6">Подтверждение</v-card-title>
      <v-card-text>{{ message }}</v-card-text>
      <v-card-actions>
        <v-spacer />
        <v-btn variant="text" @click="cancel">Отмена</v-btn>
        <v-btn color="primary" @click="confirm">Да</v-btn>
      </v-card-actions>
    </v-card>
  </v-dialog>
</template>

<script setup lang="ts">
defineProps<{ open: boolean; message: string }>()
const emit = defineEmits<{
  'update:open': [boolean]
  confirm: []
  cancel: []
}>()

function confirm() {
  emit('confirm')
  emit('update:open', false)
}
function cancel() {
  emit('cancel')
  emit('update:open', false)
}
</script>
