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
      <v-card-title class="d-flex align-center">
        Сессии
        <v-spacer />
        <v-btn
          v-if="selected.length > 0"
          color="error"
          variant="tonal"
          prepend-icon="mdi-delete-sweep"
          @click="confirmGroupDelete"
        >
          Удалить выбранные ({{ selected.length }})
        </v-btn>
      </v-card-title>
      <v-data-table
        v-model:selected="selected"
        :headers="headers"
        :items="sessions"
        :loading="loading"
        item-value="id"
        show-select
      >
        <template #item.status="{ item }">
          <v-chip :color="statusColor(item.status)" size="small">{{ item.status }}</v-chip>
        </template>
        <template #item.created_at="{ item }">
          {{ new Date(item.created_at).toLocaleDateString('ru-RU') }}
        </template>
        <template #item.actions="{ item }">
          <v-btn size="small" color="primary" :to="`/sessions/${item.id}`" class="mr-2">Открыть</v-btn>
          <v-btn size="small" color="error" icon="mdi-delete" @click="confirmDelete(item)" />
        </template>
        <template #no-data>
          Нет загруженных спецификаций.
        </template>
      </v-data-table>
    </v-card>

    <v-dialog v-model="deleteDialog" max-width="420">
      <v-card>
        <v-card-title>{{ groupDelete ? 'Удалить выбранные?' : 'Удалить сессию?' }}</v-card-title>
        <v-card-text>
          <span v-if="groupDelete">
            Будет удалено <strong>{{ selected.length }}</strong> сессий. Все файлы и данные будут удалены без возможности восстановления.
          </span>
          <span v-else>Файл и все данные будут удалены без возможности восстановления.</span>
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn @click="deleteDialog = false">Отмена</v-btn>
          <v-btn color="error" :loading="deleting" @click="doDelete">Удалить</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </v-container>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { getSessions, uploadSpec, deleteSession } from '@/api/sessions'

const sessions = ref<any[]>([])
const selected = ref<any[]>([])
const file = ref<File | null>(null)
const uploading = ref(false)
const loading = ref(false)
const uploadError = ref('')
const deleteDialog = ref(false)
const deleting = ref(false)
const pendingDelete = ref<any>(null)
const groupDelete = ref(false)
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

function confirmDelete(item: any) {
  pendingDelete.value = item
  groupDelete.value = false
  deleteDialog.value = true
}

function confirmGroupDelete() {
  pendingDelete.value = null
  groupDelete.value = true
  deleteDialog.value = true
}

async function doDelete() {
  deleting.value = true
  try {
    if (groupDelete.value) {
      const ids = selected.value.map((s: any) => s.id ?? s)
      await Promise.all(ids.map((id: number) => deleteSession(id)))
      sessions.value = sessions.value.filter((s) => !ids.includes(s.id))
      selected.value = []
    } else {
      await deleteSession(pendingDelete.value.id)
      sessions.value = sessions.value.filter((s) => s.id !== pendingDelete.value.id)
    }
    deleteDialog.value = false
  } finally {
    deleting.value = false
    pendingDelete.value = null
    groupDelete.value = false
  }
}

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
