<template>
  <v-container>
    <v-card class="mb-4">
      <v-card-title>Загрузить спецификацию</v-card-title>
      <v-card-text>
        <v-file-input
          v-model="file"
          accept=".xlsx,.xls"
          label="Выберите файл"
          variant="outlined"
          class="mb-2"
        />
        <v-alert
          v-if="uploadError"
          type="error"
          density="compact"
          class="mb-2"
        >{{ uploadError }}</v-alert>
        <v-btn color="primary" :loading="uploading" @click="handleUpload">
          Загрузить
        </v-btn>
      </v-card-text>
    </v-card>

    <v-card>
      <v-card-title>Сессии</v-card-title>
      <v-data-table
        :headers="headers"
        :items="sessions"
        :loading="loading"
        item-value="id"
      >
        <template #item.status="{ item }">
          <v-chip :color="statusColor(item.status)" size="small">{{ item.status }}</v-chip>
        </template>
        <template #item.created_at="{ item }">
          {{ new Date(item.created_at).toLocaleDateString('ru-RU') }}
        </template>
        <template #item.actions="{ item }">
          <v-btn size="small" color="primary" :to="`/sessions/${item.id}`">Открыть</v-btn>
        </template>
        <template #no-data>
          Нет загруженных спецификаций.
        </template>
      </v-data-table>
    </v-card>
  </v-container>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { getSessions, uploadSpec } from '@/api/sessions'

const sessions = ref<any[]>([])
const file = ref<File | null>(null)
const uploading = ref(false)
const loading = ref(false)
const uploadError = ref('')
const router = useRouter()

const headers = [
  { title: '#', key: 'id', width: '60px' },
  { title: 'Файл', key: 'filename' },
  { title: 'Статус', key: 'status' },
  { title: 'Дата', key: 'created_at' },
  { title: '', key: 'actions', sortable: false },
]

function statusColor(status: string): string {
  const map: Record<string, string> = {
    done: 'success',
    error: 'error',
    stage1: 'info',
    stage2: 'info',
    stage3: 'info',
  }
  return map[status] ?? 'default'
}

onMounted(async () => {
  loading.value = true
  try {
    const data = await getSessions()
    sessions.value = data.sort(
      (a: any, b: any) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
    )
  } finally {
    loading.value = false
  }
})

async function handleUpload() {
  const chosen = file.value
  if (!chosen) return
  uploading.value = true
  uploadError.value = ''
  try {
    const session = await uploadSpec(chosen)
    router.push(`/sessions/${session.id}`)
  } catch (err: any) {
    uploadError.value = err.response?.data?.detail || 'Ошибка загрузки'
  } finally {
    uploading.value = false
  }
}
</script>
