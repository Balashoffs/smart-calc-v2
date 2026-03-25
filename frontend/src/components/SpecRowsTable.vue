<template>
  <v-data-table-server
    :headers="headers"
    :items="rows"
    :items-length="total"
    :items-per-page="PAGE_SIZE"
    v-model:page="page"
    @update:page="loadRows"
    density="compact"
  >
    <template #item.name="{ item }">
      <v-text-field
        v-model="item.name"
        density="compact"
        variant="underlined"
        hide-details
        @blur="save(item)"
      />
    </template>
    <template #item.type_mark="{ item }">
      <v-text-field
        v-model="item.type_mark"
        density="compact"
        variant="underlined"
        hide-details
        @blur="save(item)"
      />
    </template>
    <template #item.article="{ item }">
      <v-text-field
        v-model="item.article"
        density="compact"
        variant="underlined"
        hide-details
        @blur="save(item)"
      />
    </template>
    <template #item.manufacturer="{ item }">
      <v-text-field
        v-model="item.manufacturer"
        density="compact"
        variant="underlined"
        hide-details
        @blur="save(item)"
      />
    </template>
    <template #item.unit="{ item }">
      <v-text-field
        v-model="item.unit"
        density="compact"
        variant="underlined"
        hide-details
        style="max-width: 70px"
        @blur="save(item)"
      />
    </template>
    <template #item.qty="{ item }">
      <v-text-field
        v-model.number="item.qty"
        type="number"
        density="compact"
        variant="underlined"
        hide-details
        style="max-width: 70px"
        @blur="save(item)"
      />
    </template>
    <template #item.section="{ item }">
      <v-select
        v-model="item.section"
        :items="sectionItems"
        density="compact"
        variant="underlined"
        hide-details
        @update:model-value="save(item)"
      />
    </template>
    <template #item.llm="{ item }">
      <v-btn icon size="small" :disabled="!ollamaOk" @click="openLlm(item)">
        <v-icon>mdi-robot</v-icon>
      </v-btn>
    </template>
    <template #item.delete="{ item }">
      <v-btn icon size="small" color="error" @click="removeRow(item)">
        <v-icon>mdi-delete</v-icon>
      </v-btn>
    </template>
  </v-data-table-server>

  <LlmExtractModal
    :open="llmOpen"
    :name="llmRow?.name ?? ''"
    @apply="applyLlm"
    @close="llmOpen = false"
  />
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { getRows, patchRow, deleteRow as apiDeleteRow } from '@/api/sessions'
import { checkHealth } from '@/api/ollama'
import LlmExtractModal from './LlmExtractModal.vue'

const props = defineProps<{ sessionId: number }>()
const rows = ref<any[]>([])
const page = ref(1)
const total = ref(0)
const PAGE_SIZE = 100
const ollamaOk = ref(false)
const llmOpen = ref(false)
const llmRow = ref<any>(null)

const headers = [
  { title: '#', key: 'pos', width: '50px' },
  { title: 'Наименование', key: 'name' },
  { title: 'Тип/Марка', key: 'type_mark' },
  { title: 'Артикул', key: 'article' },
  { title: 'Производитель', key: 'manufacturer' },
  { title: 'Ед.', key: 'unit' },
  { title: 'Кол-во', key: 'qty' },
  { title: 'Раздел', key: 'section' },
  { title: 'ИИ', key: 'llm', sortable: false },
  { title: '', key: 'delete', sortable: false },
]

const sectionItems = [
  { title: 'Оборудование', value: 'equipment' },
  { title: 'Изделия', value: 'products' },
  { title: 'Материалы', value: 'materials' },
]

onMounted(async () => {
  await loadRows()
  try {
    const health = await checkHealth()
    ollamaOk.value = health.status === 'ok' && health.model_loaded
  } catch {
    ollamaOk.value = false
  }
})

async function loadRows() {
  const data = await getRows(props.sessionId, page.value)
  rows.value = data.rows
  total.value = data.total
}

async function save(row: any) {
  await patchRow(props.sessionId, row.id, {
    name: row.name, type_mark: row.type_mark, article: row.article,
    manufacturer: row.manufacturer, unit: row.unit, qty: row.qty, section: row.section,
  })
}

async function removeRow(row: any) {
  await apiDeleteRow(props.sessionId, row.id)
  await loadRows()
}

function openLlm(row: any) {
  llmRow.value = row
  llmOpen.value = true
}

async function applyLlm(data: any) {
  Object.assign(llmRow.value, data)
  await save(llmRow.value)
  llmOpen.value = false
}
</script>
