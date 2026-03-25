# Vuetify UI Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace all raw HTML/CSS in the Vue 3 frontend with Vuetify 3 Material Design components across all 4 views and 6 components.

**Architecture:** Install Vuetify 3 with full component import (no tree-shaking — app is small), configure a custom purple theme with system dark-mode detection, then rewrite each view and component independently. No changes to API layer, stores, or router.

**Tech Stack:** Vue 3.5, TypeScript, Vuetify 3, @mdi/font, Vite 8, Pinia, Axios

**Spec:** `docs/superpowers/specs/2026-03-25-vuetify-ui-redesign-design.md`

---

## File Map

| Action | File | What changes |
|--------|------|-------------|
| Modify | `frontend/package.json` | Add vuetify, @mdi/font |
| Modify | `frontend/src/main.ts` | Add Vuetify plugin |
| Modify | `frontend/src/App.vue` | v-app + v-app-bar shell |
| Delete | `frontend/src/style.css` | Replaced by Vuetify theme |
| Delete | `frontend/src/components/HelloWorld.vue` | Unused scaffold |
| Delete | `frontend/src/components/WizardSteps.vue` | Replaced by v-stepper |
| Rewrite | `frontend/src/views/LoginView.vue` | v-card + v-text-field form |
| Rewrite | `frontend/src/views/SessionsView.vue` | v-file-input + v-data-table |
| Rewrite | `frontend/src/views/SessionDetailView.vue` | v-stepper wizard |
| Rewrite | `frontend/src/views/SettingsView.vue` | v-card form + v-snackbar |
| Rewrite | `frontend/src/components/OllamaStatus.vue` | v-chip |
| Rewrite | `frontend/src/components/MdViewer.vue` | v-sheet + pre |
| Rewrite | `frontend/src/components/MdEditor.vue` | v-textarea |
| Rewrite | `frontend/src/components/ConfirmDialog.vue` | v-dialog + v-model:open |
| Rewrite | `frontend/src/components/LlmExtractModal.vue` | v-dialog |
| Rewrite | `frontend/src/components/SpecRowsTable.vue` | v-data-table-server |

---

## Task 1: Install Vuetify and configure app shell

**Files:**
- Modify: `frontend/package.json`
- Modify: `frontend/src/main.ts`
- Modify: `frontend/src/App.vue`
- Delete: `frontend/src/style.css`
- Delete: `frontend/src/components/HelloWorld.vue`
- Delete: `frontend/src/components/WizardSteps.vue`
- Modify: `frontend/index.html` (remove style.css link if present)

- [ ] **Step 1: Install dependencies**

```bash
cd frontend
npm install vuetify @mdi/font
```

Expected: `node_modules/vuetify` and `node_modules/@mdi/font` appear.

- [ ] **Step 2: Rewrite `frontend/src/main.ts`**

```typescript
import { createApp } from 'vue'
import { createPinia } from 'pinia'
import 'vuetify/styles'
import '@mdi/font/css/materialdesignicons.css'
import { createVuetify } from 'vuetify'
import * as components from 'vuetify/components'
import * as directives from 'vuetify/directives'
import App from './App.vue'
import router from './router'

const isDark = window.matchMedia('(prefers-color-scheme: dark)').matches

const vuetify = createVuetify({
  components,
  directives,
  icons: { defaultSet: 'mdi' },
  theme: {
    defaultTheme: isDark ? 'dark' : 'light',
    themes: {
      light: {
        colors: {
          primary: '#aa3bff',
          background: '#ffffff',
          surface: '#f4f3ec',
        },
      },
      dark: {
        colors: {
          primary: '#c084fc',
          background: '#16171d',
          surface: '#1f2028',
        },
      },
    },
  },
})

createApp(App).use(createPinia()).use(router).use(vuetify).mount('#app')
```

- [ ] **Step 3: Rewrite `frontend/src/App.vue`**

```vue
<template>
  <v-app>
    <v-app-bar color="primary" elevation="2">
      <v-toolbar-title>SmartCalc v2</v-toolbar-title>
      <v-spacer />
      <v-btn variant="text" to="/sessions">Спецификации</v-btn>
      <v-btn variant="text" to="/settings">Настройки</v-btn>
      <v-btn variant="text" @click="auth.logout()">Выйти</v-btn>
    </v-app-bar>
    <v-main>
      <router-view />
    </v-main>
  </v-app>
</template>

<script setup lang="ts">
import { useAuthStore } from '@/stores/auth'
const auth = useAuthStore()
</script>
```

- [ ] **Step 4: Delete unused files**

```bash
rm frontend/src/style.css
rm frontend/src/components/HelloWorld.vue
rm frontend/src/components/WizardSteps.vue
```

- [ ] **Step 5: Remove style.css import from `frontend/index.html` (if present)**

Open `frontend/index.html`. If there is a `<link rel="stylesheet" href="/src/style.css">` tag, remove it. If not, skip.

- [ ] **Step 6: Verify build passes**

```bash
cd frontend
npm run build
```

Expected: Build completes without errors. TypeScript may warn about unused imports if any component still imports `WizardSteps` — fix those before committing.

- [ ] **Step 7: Commit**

```bash
git add frontend/package.json frontend/package-lock.json frontend/src/main.ts frontend/src/App.vue
git add -u frontend/src/style.css frontend/src/components/HelloWorld.vue frontend/src/components/WizardSteps.vue
git commit -m "feat: install Vuetify 3, configure theme, update app shell"
```

---

## Task 2: Redesign simple components — OllamaStatus, MdViewer, MdEditor

**Files:**
- Rewrite: `frontend/src/components/OllamaStatus.vue`
- Rewrite: `frontend/src/components/MdViewer.vue`
- Rewrite: `frontend/src/components/MdEditor.vue`

- [ ] **Step 1: Rewrite `OllamaStatus.vue`**

Prop interface unchanged: `health: { status: string; model_loaded: boolean; model: string } | null`

```vue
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
```

- [ ] **Step 2: Rewrite `MdViewer.vue`**

Prop name `content: string` preserved unchanged.

```vue
<template>
  <v-sheet border rounded color="surface" class="pa-3">
    <pre style="font-family: monospace; overflow: auto; white-space: pre-wrap; margin: 0;">{{ content }}</pre>
  </v-sheet>
</template>

<script setup lang="ts">
defineProps<{ content: string }>()
</script>
```

- [ ] **Step 3: Rewrite `MdEditor.vue`**

Prop interface unchanged: accepts `modelValue: string`, emits `update:modelValue` and `save`. Use a local `ref` kept in sync via `watch` — `save` emits the local value, not the prop directly, to avoid stale-value race conditions.

```vue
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
    <v-btn color="primary" @click="$emit('save', local.value)">Сохранить</v-btn>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
const props = defineProps<{ modelValue: string }>()
defineEmits<{ save: [string]; 'update:modelValue': [string] }>()
const local = ref(props.modelValue)
watch(() => props.modelValue, v => { local.value = v })
</script>
```

- [ ] **Step 4: Verify build**

```bash
cd frontend && npm run build
```

Expected: Clean build, no errors.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/OllamaStatus.vue frontend/src/components/MdViewer.vue frontend/src/components/MdEditor.vue
git commit -m "feat: migrate OllamaStatus, MdViewer, MdEditor to Vuetify"
```

---

## Task 3: Redesign ConfirmDialog

**Files:**
- Rewrite: `frontend/src/components/ConfirmDialog.vue`
- Modify: `frontend/src/views/SessionDetailView.vue` (update binding to v-model:open)

- [ ] **Step 1: Rewrite `ConfirmDialog.vue`**

The `open` prop migrates to a v-model binding. Parent uses `v-model:open="confirmOpen"`. Both confirm and cancel emit `update:open` with `false` to close.

```vue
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
```

- [ ] **Step 2: Skip — superseded by Task 8**

Task 8 completely rewrites `SessionDetailView.vue` from scratch and already includes the correct `v-model:open` binding for `ConfirmDialog`. No need to edit the existing file here — it will be fully replaced in Task 8.

- [ ] **Step 3: Verify build**

```bash
cd frontend && npm run build
```

- [ ] **Step 4: Commit**

```bash
git add frontend/src/components/ConfirmDialog.vue frontend/src/views/SessionDetailView.vue
git commit -m "feat: migrate ConfirmDialog to Vuetify v-dialog with v-model:open"
```

---

## Task 4: Redesign LlmExtractModal

**Files:**
- Rewrite: `frontend/src/components/LlmExtractModal.vue`

- [ ] **Step 1: Rewrite `LlmExtractModal.vue`**

Keep the same `open: boolean` prop and `watch(() => props.open)` pattern — just replace the template with `v-dialog`. Single `parseError` flag covers both network errors and parse errors.

```vue
<template>
  <v-dialog :model-value="open" max-width="500" @update:model-value="!$event && $emit('close')">
    <v-card>
      <v-card-title class="text-h6">Извлечение данных (ИИ)</v-card-title>
      <v-card-text>
        <div v-if="loading" class="d-flex justify-center pa-4">
          <v-progress-circular color="primary" indeterminate />
        </div>
        <template v-else-if="parseError">
          <v-alert type="warning" density="compact" class="mb-2">
            Не удалось разобрать ответ LLM
          </v-alert>
          <v-sheet border class="pa-2 mt-2">
            <pre style="font-family: monospace; white-space: pre-wrap; font-size: 13px;">{{ rawText }}</pre>
          </v-sheet>
        </template>
        <template v-else>
          <p class="mb-3"><strong>Наименование:</strong> {{ name }}</p>
          <v-text-field v-model="form.article" label="Артикул" variant="outlined" density="compact" class="mb-2" />
          <v-text-field v-model="form.manufacturer" label="Производитель" variant="outlined" density="compact" class="mb-2" />
          <v-text-field v-model="form.type_mark" label="Тип/Марка" variant="outlined" density="compact" />
        </template>
      </v-card-text>
      <v-card-actions>
        <v-spacer />
        <v-btn variant="text" @click="$emit('close')">Закрыть</v-btn>
        <v-btn color="primary" :disabled="parseError || loading" @click="$emit('apply', form)">Применить</v-btn>
      </v-card-actions>
    </v-card>
  </v-dialog>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { extract } from '@/api/ollama'

const props = defineProps<{ open: boolean; name: string }>()
const emit = defineEmits<{
  apply: [{ article: string; manufacturer: string; type_mark: string }]
  close: []
}>()

const loading = ref(false)
const parseError = ref(false)
const rawText = ref('')
const form = ref({ article: '', manufacturer: '', type_mark: '' })

watch(() => props.open, async (val) => {
  if (!val) return
  loading.value = true
  parseError.value = false
  rawText.value = ''
  form.value = { article: '', manufacturer: '', type_mark: '' }
  try {
    const result = await extract(props.name)
    if (result.parsed) {
      form.value = {
        article: result.article ?? '',
        manufacturer: result.manufacturer ?? '',
        type_mark: result.type_mark ?? '',
      }
    } else {
      parseError.value = true
      rawText.value = result.raw_text
    }
  } catch {
    parseError.value = true
    rawText.value = 'Ollama недоступна'
  } finally {
    loading.value = false
  }
})
</script>
```

- [ ] **Step 2: Verify build**

```bash
cd frontend && npm run build
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/LlmExtractModal.vue
git commit -m "feat: migrate LlmExtractModal to Vuetify v-dialog"
```

---

## Task 5: Redesign LoginView

**Files:**
- Rewrite: `frontend/src/views/LoginView.vue`

- [ ] **Step 1: Rewrite `LoginView.vue`**

```vue
<template>
  <v-container class="fill-height d-flex align-center justify-center">
    <v-card max-width="420" width="100%" elevation="4">
      <v-card-title class="text-h5 pa-6 pb-2">SmartCalc v2</v-card-title>
      <v-card-text class="pa-6 pt-2">
        <form @submit.prevent="handleLogin" autocomplete="off">
          <v-text-field
            v-model="email"
            label="Email"
            type="email"
            variant="outlined"
            autocomplete="off"
            class="mb-3"
          />
          <v-text-field
            v-model="password"
            label="Пароль"
            type="password"
            variant="outlined"
            autocomplete="new-password"
            class="mb-3"
          />
          <v-alert
            v-if="error"
            type="error"
            density="compact"
            class="mb-3"
          >{{ error }}</v-alert>
          <v-btn block color="primary" type="submit" :loading="loading" size="large">
            Войти
          </v-btn>
        </form>
      </v-card-text>
    </v-card>
  </v-container>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const email = ref('')
const password = ref('')
const loading = ref(false)
const error = ref('')
const router = useRouter()
const auth = useAuthStore()

async function handleLogin() {
  loading.value = true
  error.value = ''
  try {
    await auth.login(email.value, password.value)
    router.push('/sessions')
  } catch (err: any) {
    if (err.response?.status === 401) {
      error.value = 'Неверный email или пароль'
    } else if (err.response) {
      error.value = `Ошибка сервера (${err.response.status})`
    } else {
      error.value = 'Не удалось подключиться к серверу'
    }
  } finally {
    loading.value = false
  }
}
</script>
```

- [ ] **Step 2: Verify build**

```bash
cd frontend && npm run build
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/views/LoginView.vue
git commit -m "feat: migrate LoginView to Vuetify v-card form"
```

---

## Task 6: Redesign SessionsView

**Files:**
- Rewrite: `frontend/src/views/SessionsView.vue`

- [ ] **Step 1: Rewrite `SessionsView.vue`**

Note: `v-file-input` with `v-model` returns `File[]` (array), not a single `File`. Access `file.value[0]`. `handleUpload` is refactored to read from the `file` ref instead of a DOM event.

```vue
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
const file = ref<File[]>([])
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
    sessions.value = await getSessions()
  } finally {
    loading.value = false
  }
})

async function handleUpload() {
  const chosen = file.value[0]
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
```

- [ ] **Step 2: Verify build**

```bash
cd frontend && npm run build
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/views/SessionsView.vue
git commit -m "feat: migrate SessionsView to Vuetify v-data-table"
```

---

## Task 7: Redesign SpecRowsTable

**Files:**
- Rewrite: `frontend/src/components/SpecRowsTable.vue`

- [ ] **Step 1: Rewrite `SpecRowsTable.vue`**

Uses `v-data-table-server` with `:items-length="total"` for server-side pagination. `ollamaOk` remains a local ref populated via `onMounted`.

```vue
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
import { ref, onMounted, computed } from 'vue'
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
```

- [ ] **Step 2: Verify build**

```bash
cd frontend && npm run build
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/SpecRowsTable.vue
git commit -m "feat: migrate SpecRowsTable to Vuetify v-data-table-server"
```

---

## Task 8: Redesign SessionDetailView (wizard)

**Files:**
- Rewrite: `frontend/src/views/SessionDetailView.vue`

- [ ] **Step 1: Rewrite `SessionDetailView.vue`**

Key changes:
- Remove `WizardSteps` import (component deleted in Task 1)
- Rename `completedStep` computed to `completedUpTo`
- Replace `v-if/v-else-if` step blocks with `v-stepper`
- Step 2 always shows `MdEditor` (no viewer/toggle — deliberate simplification)
- `ConfirmDialog` uses `v-model:open` (updated in Task 3)

```vue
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

async function handleFinish() {
  await api.finishSession(sessionId)
  router.push('/sessions')
}
</script>
```

- [ ] **Step 2: Verify build**

```bash
cd frontend && npm run build
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/views/SessionDetailView.vue
git commit -m "feat: migrate SessionDetailView to Vuetify v-stepper wizard"
```

---

## Task 9: Redesign SettingsView

**Files:**
- Rewrite: `frontend/src/views/SettingsView.vue`

- [ ] **Step 1: Rewrite `SettingsView.vue`**

```vue
<template>
  <v-container>
    <v-card max-width="600">
      <v-card-title>Настройки Ollama</v-card-title>
      <v-card-text>
        <div class="d-flex align-center mb-4 gap-3">
          <OllamaStatus :health="health" />
          <v-btn variant="outlined" size="small" @click="refreshHealth">
            Проверить подключение
          </v-btn>
        </div>
        <v-text-field
          v-model="form.ollama_url"
          label="URL"
          variant="outlined"
          class="mb-2"
        />
        <v-text-field
          v-model.number="form.ollama_port"
          label="Порт"
          type="number"
          variant="outlined"
          class="mb-2"
        />
        <v-text-field
          v-model="form.ollama_model"
          label="Модель"
          variant="outlined"
        />
      </v-card-text>
      <v-card-actions class="pa-4">
        <v-spacer />
        <v-btn color="primary" @click="save">Сохранить</v-btn>
      </v-card-actions>
    </v-card>

    <v-snackbar v-model="saved" :timeout="2000" color="success">
      Настройки сохранены
    </v-snackbar>
  </v-container>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { storeToRefs } from 'pinia'
import OllamaStatus from '@/components/OllamaStatus.vue'
import { getSettings, updateSettings } from '@/api/settings'
import { useSettingsStore } from '@/stores/settings'

const form = ref({ ollama_url: 'http://localhost', ollama_port: 11434, ollama_model: 'llama3' })
const saved = ref(false)
const settingsStore = useSettingsStore()
const { health } = storeToRefs(settingsStore)

onMounted(async () => {
  form.value = await getSettings()
  await settingsStore.checkHealth(true)
})

async function refreshHealth() {
  await settingsStore.checkHealth(true)
}

async function save() {
  await updateSettings(form.value)
  saved.value = true
}
</script>
```

- [ ] **Step 2: Final build verification**

```bash
cd frontend && npm run build
```

Expected: Clean build, zero TypeScript errors.

- [ ] **Step 3: Commit**

```bash
git add frontend/src/views/SettingsView.vue
git commit -m "feat: migrate SettingsView to Vuetify v-card + v-snackbar"
```

---

## Verification Checklist

After all tasks complete, manually verify in the browser (`npm run dev`):

- [ ] Login page renders centered card, shows error on bad credentials
- [ ] Sessions page shows file upload and table with chips
- [ ] Uploading an XLSX navigates to session detail
- [ ] Session detail shows 3-step stepper, steps advance correctly
- [ ] Step 2 shows warning when no table found
- [ ] Re-run confirmation dialog appears and works
- [ ] Step 3 table shows rows with inline editing and LLM button
- [ ] Settings page saves and shows snackbar
- [ ] Dark mode matches system preference
- [ ] Nav bar shows on all protected routes, logout works
