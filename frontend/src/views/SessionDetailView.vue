<template>
  <v-container>
    <v-alert v-if="stageError" type="error" density="compact" class="mb-4">
      {{ stageError }}
    </v-alert>

    <ConfirmDialog
      v-model:open="confirmOpen"
      message="Повторный запуск удалит все изменения в последующих шагах. Продолжить?"
      @confirm="doRerun"
    />

    <v-stepper v-model="currentStep" alt-labels>
      <v-stepper-header>
        <v-stepper-item :value="1" title="xlsx → MD" :complete="completedUpTo >= 1" :editable="false" />
        <v-divider />
        <v-stepper-item :value="2" title="Очистка" :complete="completedUpTo >= 2" :editable="false" />
        <v-divider />
        <v-stepper-item :value="3" title="Нормализация ГОСТ" :complete="completedUpTo >= 3" :editable="false" />
      </v-stepper-header>

      <v-stepper-window>
        <!-- Step 1 -->
        <v-stepper-window-item :value="1">
          <v-card flat>
            <v-card-text>
              <MdViewer v-if="rawMd" :content="rawMd" />
              <v-alert v-else type="info" density="compact">Запустите этап для получения Markdown.</v-alert>
            </v-card-text>
            <v-card-actions>
              <v-btn prepend-icon="mdi-download" variant="outlined" :disabled="!rawMd" @click="downloadMdFile">
                Скачать MD
              </v-btn>
              <v-spacer />
              <v-btn color="primary" :loading="running" @click="goToStep(2)">
                Далее
              </v-btn>
            </v-card-actions>
          </v-card>
        </v-stepper-window-item>

        <!-- Step 2 -->
        <v-stepper-window-item :value="2">
          <v-card flat>
            <v-card-text>
              <v-alert v-if="noTableFound" type="warning" density="compact" class="mb-3">
                Таблица спецификации не найдена автоматически. Отредактируйте MD вручную.
              </v-alert>
              <MdEditor :modelValue="cleanMd" @save="saveEdited" @update:modelValue="cleanMd = $event" />
              <div v-if="cleanMd" class="mt-4">
                <div class="text-caption text-medium-emphasis mb-1">Предпросмотр</div>
                <MdViewer :content="cleanMd" />
              </div>
            </v-card-text>
            <v-card-actions>
              <v-btn prepend-icon="mdi-download" variant="outlined" :disabled="!rawMd && !cleanMd" @click="downloadMdFile">
                Скачать MD
              </v-btn>
              <v-spacer />
              <v-btn variant="outlined" @click="goToStep(1)">Назад</v-btn>
              <v-btn color="primary" :loading="running" @click="goToStep(3)">Далее</v-btn>
            </v-card-actions>
          </v-card>
        </v-stepper-window-item>

        <!-- Step 3 -->
        <v-stepper-window-item :value="3">
          <v-card flat>
            <v-card-text>
              <v-alert v-if="session?.error_message" type="warning" density="compact" class="mb-3">
                {{ session.error_message }}
              </v-alert>
              <SpecRowsTable :sessionId="sessionId" />
            </v-card-text>
            <v-card-actions>
              <v-btn prepend-icon="mdi-download" variant="outlined" @click="downloadMdFile">
                Скачать MD
              </v-btn>
              <v-btn prepend-icon="mdi-microsoft-excel" variant="outlined" color="success" @click="downloadXlsxFile">
                Скачать XLSX
              </v-btn>
              <v-spacer />
              <v-btn variant="outlined" @click="goToStep(2)">Назад</v-btn>
              <v-btn color="primary" @click="handleFinish">Завершить</v-btn>
            </v-card-actions>
          </v-card>
        </v-stepper-window-item>
      </v-stepper-window>
    </v-stepper>
  </v-container>
</template>

<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import MdViewer from '@/components/MdViewer.vue'
import MdEditor from '@/components/MdEditor.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import SpecRowsTable from '@/components/SpecRowsTable.vue'
import * as api from '@/api/sessions'
import { downloadXlsx } from '@/api/sessions'
import client from '@/api/client'

const route = useRoute()
const router = useRouter()
const sessionId = Number(route.params.id)

const session = ref<any>(null)
const rawMd = ref('')
const cleanMd = ref('')
const currentStep = ref(1)
const noTableFound = ref(false)
const confirmOpen = ref(false)
const stageError = ref('')
const running = ref(false)
let pendingStep = 1

const completedUpTo = computed(() => {
  const statusMap: Record<string, number> = { stage1: 1, stage2: 2, stage3: 3, done: 3 }
  return statusMap[session.value?.status] ?? 0
})

onMounted(async () => {
  await loadSession()
  if (completedUpTo.value >= 1) currentStep.value = completedUpTo.value
})

async function loadSession() {
  const resp = await client.get(`/specs/sessions/${sessionId}`)
  session.value = resp.data
  if (completedUpTo.value >= 1) {
    const raw = await client.get(`/specs/sessions/${sessionId}/md/raw`)
    rawMd.value = raw.data.content
  }
  if (completedUpTo.value >= 2) {
    const clean = await client.get(`/specs/sessions/${sessionId}/md/clean`)
    cleanMd.value = clean.data.content
    noTableFound.value = !cleanMd.value
  }
}

async function goToStep(step: number) {
  if (step < currentStep.value && step <= completedUpTo.value) {
    pendingStep = step
    confirmOpen.value = true
    return
  }
  if (step > completedUpTo.value) {
    stageError.value = ''
    running.value = true
    try {
      const result = await api.runStage(sessionId, step)
      await loadSession()
      if (result.status === `stage${step}`) {
        currentStep.value = step
      } else {
        stageError.value = result.status === 'error'
          ? (session.value?.error_message || 'Ошибка при выполнении этапа')
          : 'Этап не завершён — проверьте данные предыдущего шага'
      }
    } finally {
      running.value = false
    }
  } else {
    currentStep.value = step
  }
}

async function doRerun() {
  try {
    await api.rerun(sessionId, pendingStep)
    await loadSession()
    currentStep.value = pendingStep
  } catch {
    stageError.value = 'Ошибка при повторном запуске этапа'
  }
}

async function saveEdited(content: string) {
  await api.saveCleanMd(sessionId, content)
  cleanMd.value = content
  noTableFound.value = false
  await loadSession()
}

async function downloadMdFile() {
  try {
    const resp = await api.downloadMd(sessionId)
    const url = URL.createObjectURL(resp.data)
    const a = document.createElement('a')
    a.href = url
    a.download = `spec_${sessionId}.md`
    a.click()
  } catch {
    stageError.value = 'Нет MD-контента для скачивания'
  }
}

async function downloadXlsxFile() {
  try {
    const resp = await downloadXlsx(sessionId)
    const url = URL.createObjectURL(resp.data)
    const a = document.createElement('a')
    a.href = url
    a.download = `spec_${sessionId}.xlsx`
    a.click()
  } catch {
    stageError.value = 'Нет данных для скачивания'
  }
}

async function handleFinish() {
  await api.finishSession(sessionId)
  router.push('/sessions')
}
</script>
