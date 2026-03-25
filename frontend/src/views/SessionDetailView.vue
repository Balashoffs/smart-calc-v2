<template>
  <div>
    <p v-if="stageError" class="error">{{ stageError }}</p>
    <ConfirmDialog
      :open="confirmOpen"
      message="Re-running this stage will delete all changes made in subsequent steps. Continue?"
      @confirm="doRerun"
      @cancel="confirmOpen = false"
    />

    <!-- Step 1 -->
    <div v-if="currentStep === 1">
      <h2>Шаг 1 — Исходный Markdown</h2>
      <MdViewer v-if="rawMd" :content="rawMd" />
      <button @click="downloadMdFile" :disabled="!rawMd">Скачать MD</button>
      <button @click="goToStep(2)" :disabled="completedStep < 1">Далее →</button>
    </div>

    <!-- Step 2 -->
    <div v-else-if="currentStep === 2">
      <h2>Шаг 2 — Очищенный Markdown</h2>
      <p v-if="noTableFound" class="warning">
        Таблица спецификации не найдена автоматически. Отредактируйте MD вручную.
      </p>
      <MdViewer v-if="cleanMd && !editing" :content="cleanMd" />
      <MdEditor v-if="editing || noTableFound" :modelValue="cleanMd" @save="saveEdited" />
      <div>
        <button @click="editing = !editing">{{ editing ? 'Отмена' : 'Редактировать' }}</button>
        <button @click="downloadMdFile" :disabled="!rawMd && !cleanMd">Скачать MD</button>
        <button @click="goToStep(1)">← Назад (Шаг 1)</button>
        <button @click="goToStep(3)" :disabled="completedStep < 2">Далее →</button>
      </div>
    </div>

    <!-- Step 3 -->
    <div v-else-if="currentStep === 3">
      <h2>Шаг 3 — Нормализованная спецификация</h2>
      <p v-if="session?.error_message" class="warning">{{ session.error_message }}</p>
      <SpecRowsTable :sessionId="sessionId" />
      <div>
        <button @click="downloadMdFile">Скачать MD</button>
        <button @click="goToStep(2)">← Назад (Шаг 2)</button>
        <button @click="handleFinish">Завершить</button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import MdViewer from '@/components/MdViewer.vue'
import MdEditor from '@/components/MdEditor.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import SpecRowsTable from '@/components/SpecRowsTable.vue'
import * as api from '@/api/sessions'
import client from '@/api/client'

const route = useRoute()
const router = useRouter()
const sessionId = Number(route.params.id)

const session = ref<any>(null)
const rawMd = ref('')
const cleanMd = ref('')
const currentStep = ref(1)
const editing = ref(false)
const noTableFound = ref(false)
const confirmOpen = ref(false)
const stageError = ref('')
let pendingStep = 1

const completedStep = computed(() => {
  const statusMap: Record<string, number> = { stage1: 1, stage2: 2, stage3: 3, done: 3 }
  return statusMap[session.value?.status] ?? 0
})

onMounted(async () => {
  await loadSession()
  if (completedStep.value >= 1) currentStep.value = completedStep.value
})

async function loadSession() {
  const resp = await client.get(`/specs/sessions/${sessionId}`)
  session.value = resp.data
  if (completedStep.value >= 1) {
    const raw = await client.get(`/specs/sessions/${sessionId}/md/raw`)
    rawMd.value = raw.data.content
  }
  if (completedStep.value >= 2) {
    const clean = await client.get(`/specs/sessions/${sessionId}/md/clean`)
    cleanMd.value = clean.data.content
    noTableFound.value = !cleanMd.value
  }
}

async function goToStep(step: number) {
  if (step < currentStep.value && step <= completedStep.value) {
    pendingStep = step
    confirmOpen.value = true
    return
  }
  if (step > completedStep.value) {
    // Run the stage
    stageError.value = ''
    const result = await api.runStage(sessionId, step)
    await loadSession()
    if (result.status === `stage${step}`) {
      currentStep.value = step
    } else {
      stageError.value = result.status === 'error'
        ? (session.value?.error_message || 'Ошибка при выполнении этапа')
        : 'Этап не завершён — проверьте данные предыдущего шага'
    }
  } else {
    currentStep.value = step
  }
}

async function doRerun() {
  confirmOpen.value = false
  await api.rerun(sessionId, pendingStep)
  await loadSession()
  currentStep.value = pendingStep
}

async function saveEdited(content: string) {
  await api.saveCleanMd(sessionId, content)
  cleanMd.value = content
  noTableFound.value = false
  editing.value = false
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

async function handleFinish() {
  await api.finishSession(sessionId)
  router.push('/sessions')
}
</script>
