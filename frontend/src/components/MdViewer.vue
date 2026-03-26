<template>
  <v-sheet border rounded color="surface" class="pa-3">
    <div class="md-content" v-html="rendered" />
  </v-sheet>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { marked } from 'marked'

const props = defineProps<{ content: string }>()

const rendered = computed(() => marked(props.content) as string)
</script>

<style scoped>
.md-content :deep(table) {
  border-collapse: collapse;
  width: 100%;
  margin: 8px 0;
}
.md-content :deep(th),
.md-content :deep(td) {
  border: 1px solid rgba(0, 0, 0, 0.12);
  padding: 4px 10px;
  text-align: left;
}
.md-content :deep(th) {
  background: rgba(0, 0, 0, 0.04);
  font-weight: 600;
}
.md-content :deep(tr:nth-child(even)) {
  background: rgba(0, 0, 0, 0.02);
}
.md-content :deep(pre) {
  white-space: pre-wrap;
  overflow: auto;
}
</style>
