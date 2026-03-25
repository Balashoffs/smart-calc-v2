<template>
  <v-sheet border rounded color="surface" class="pa-3">
    <pre style="font-family: monospace; overflow: auto; white-space: pre-wrap; margin: 0;">{{ content }}</pre>
  </v-sheet>
</template>

<script setup lang="ts">
defineProps<{ content: string }>()
</script>
