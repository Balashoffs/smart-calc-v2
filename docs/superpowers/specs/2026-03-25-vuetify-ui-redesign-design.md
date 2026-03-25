# SmartCalc v2 — Vuetify UI Redesign

**Date:** 2026-03-25
**Status:** Approved

## Overview

Full replacement of the current raw HTML + custom CSS frontend with Vuetify 3 (Material Design). All 4 screens redesigned. Russian language preserved throughout. Purple accent (`#aa3bff`) retained as primary color.

---

## Foundation

### Dependencies
- Install `vuetify` (v3) + `@mdi/font` (Material Design Icons)
- Remove `style.css` CSS variable theming — Vuetify's theme system replaces it

### Vuetify Configuration (`main.ts`)
- Create Vuetify instance with a custom theme:
  ```js
  themes: {
    light: {
      colors: {
        primary: '#aa3bff',
        background: '#ffffff',
        surface: '#f4f3ec',
        // error, warning, success, info: keep Vuetify defaults
      }
    },
    dark: {
      colors: {
        primary: '#c084fc',
        background: '#16171d',
        surface: '#1f2028',
        // error, warning, success, info: keep Vuetify defaults
      }
    }
  }
  ```
- Dark mode: set `defaultTheme` dynamically from `window.matchMedia('(prefers-color-scheme: dark)')` on app init. No manual toggle button — system preference only.

### App Shell (`App.vue`)
- Wrap entire app in `<v-app>`
- Replace custom nav bar with `<v-app-bar color="primary" elevation="2">`:
  - App title "SmartCalc v2" as `v-toolbar-title` on the left
  - Nav `v-btn` components with `to` prop for active route highlighting (Vuetify handles `router-link-active` via `to`):
    - `v-btn(to="/sessions")`: "Спецификации"
    - `v-btn(to="/settings")`: "Настройки"
  - Logout `v-btn` (variant=text): "Выйти" — calls `auth.logout()`. All nav buttons use `variant=text` for visual consistency on the primary-colored bar.
- `<v-main>` wraps `<router-view>`

### Files to Delete
- `src/components/HelloWorld.vue` — unused scaffold artifact
- `src/components/WizardSteps.vue` — replaced by `v-stepper` built into `SessionDetailView`

---

## Views

### LoginView.vue
- Full-height centered layout using `v-container` with `align="center" justify="center" fill-height`
- `v-card` (max-width=420px, elevation=4):
  - `v-card-title`: "SmartCalc v2"
  - `v-card-text`:
    - `v-text-field` (outlined, label="Email", type=email, autocomplete=off)
    - `v-text-field` (outlined, label="Пароль", type=password, autocomplete=new-password)
    - `v-alert` (type=error, v-if=error, density=compact): shows error message
  - `v-card-actions`:
    - `v-btn` (block, color=primary, type=submit, :loading=loading): "Войти"

### SessionsView.vue
- `v-container`:
  - **Upload card** — `v-card` (class="mb-4"):
    - `v-card-title`: "Загрузить спецификацию"
    - `v-card-text`:
      - `v-file-input` (accept=".xlsx,.xls", outlined, label="Выберите файл", v-model=file) — `file` is a `ref<File | null>`
      - `v-alert` (type=error, v-if=uploadError, density=compact): shows upload error message
      - `v-btn` (color=primary, :loading=uploading, @click=handleUpload): "Загрузить"
      - **Note:** `handleUpload` must be refactored to read from `file.value` (the `v-file-input` v-model ref) instead of a DOM `Event` object. The existing `(e: Event)` signature is replaced with `() => { if (!file.value) return; ... uploadSpec(file.value) }`.
  - **Sessions card** — `v-card`:
    - `v-card-title`: "Сессии"
    - `v-data-table` (client-side, items=sessions, :loading=loading):
      - Columns: #, Файл, Статус, Дата, Действие
      - Status column: `v-chip` with color based on status value
      - Action column: `v-btn` (size=small, color=primary, :to="'/sessions/'+item.id"): "Открыть"
      - Empty state via `#no-data` slot: "Нет загруженных спецификаций."

### SessionDetailView.vue (Wizard)
- Remove import and usage of `WizardSteps` component
- Rename existing `completedStep` computed/ref to `completedUpTo` for clarity (was tracking the same concept)
- `v-container`:
  - `v-stepper` (v-model=currentStep, alt-labels):
    - `v-stepper-header`:
      - `v-stepper-item` (value=1, title="xlsx → MD", :complete=completedUpTo>=1)
      - `v-divider`
      - `v-stepper-item` (value=2, title="Очистка", :complete=completedUpTo>=2)
      - `v-divider`
      - `v-stepper-item` (value=3, title="Нормализация ГОСТ", :complete=completedUpTo>=3)
    - `v-stepper-window`:
      - **Step 1** `v-stepper-window-item` (value=1):
        - `MdViewer` component (wraps content in `v-sheet`)
        - `v-btn` (prepend-icon=mdi-download, variant=outlined): "Скачать MD"
        - `v-btn` (color=primary, @click=nextStep): "Далее"
      - **Step 2** `v-stepper-window-item` (value=2):
        - **Deliberate simplification:** Remove the viewer/editor toggle. Step 2 always renders `MdEditor` directly. The `editing` ref and the toggle button are removed.
        - `v-alert` (type=warning, v-if=noTableFound, density=compact): "Таблица не найдена в документе"
        - `MdEditor` component — prop interface unchanged: accepts `modelValue: string`, emits `save`
        - `v-btn` (prepend-icon=mdi-download, variant=outlined): "Скачать MD"
        - `v-btn` (variant=outlined, @click=prevStep): "Назад"
        - `v-btn` (color=primary, @click=nextStep): "Далее"
      - **Step 3** `v-stepper-window-item` (value=3):
        - `SpecRowsTable` component
        - `v-btn` (prepend-icon=mdi-download, variant=outlined): "Скачать MD"
        - `v-btn` (variant=outlined, @click=prevStep): "Назад"
        - `v-btn` (color=primary, @click=finishSession): "Завершить"
  - `ConfirmDialog` component (re-run confirmation, unchanged API)

### SettingsView.vue
- `v-container`:
  - `v-card`:
    - `v-card-title`: "Настройки Ollama"
    - `v-card-text`:
      - `v-text-field` (outlined, label="URL"): binds to settings.url
      - `v-text-field` (outlined, label="Порт", type="number"): binds to settings.port (preserves numeric type)
      - `v-text-field` (outlined, label="Модель"): binds to settings.model
      - `OllamaStatus` component — prop interface unchanged (receives `health` object as before)
      - `v-btn` (variant=outlined, @click=checkHealth): "Проверить подключение"
    - `v-card-actions`:
      - `v-btn` (color=primary, @click=saveSettings): "Сохранить"
  - `v-snackbar` (v-model=saved, timeout=2000, color=success): "Настройки сохранены"

---

## Components

### SpecRowsTable.vue
- Replace `<table>` with `v-data-table-server`:
  - Server-side pagination (100 rows/page), `v-model:page`, `items-per-page=100`, `:items-length="total"` (bound to existing `total` ref — required for pagination footer to render)
  - Columns: #, Наименование, Тип/Марка, Артикул, Производитель, Ед., Кол-во, Раздел, ИИ, Удалить
- Inline editing: `v-text-field` (density=compact, variant=underlined) for all text fields, save on blur
- Section: `v-select` (density=compact, variant=underlined) with options: equipment, products, materials
- LLM button: `v-btn` (icon, size=small, :disabled=!ollamaOk) with `mdi-robot` icon — `ollamaOk` is a local `ref<boolean>` populated via `checkHealth()` in `onMounted` (existing internal pattern, not a prop)
- Delete button: `v-btn` (icon, size=small, color=error) with `mdi-delete` icon
- Pagination: handled natively by `v-data-table-server` via `@update:page`

### LlmExtractModal.vue
- Replace custom modal with `v-dialog` (v-model=open, max-width=500px):
  - `v-card`:
    - `v-card-title`: "Извлечение данных (ИИ)"
    - `v-card-text`:
      - **Loading state** (`v-if=loading`): `v-progress-circular` (color=primary, indeterminate)
      - **Error / parse-error state** (`v-else-if=parseError`): The existing component uses a single `parseError` boolean — it is set to `true` for both network failures and unparseable responses, with `rawText` set to a human-readable message in both cases. Keep this single-flag approach. Render: `v-alert` (type=warning) + `v-sheet` (border, class="pa-2 mt-2") containing `<pre>` with `rawText`. No separate `error` flag is introduced.
      - **Success state** (`v-else`): `v-text-field` (outlined) for article, manufacturer, type_mark
    - `v-card-actions`:
      - `v-btn` (color=primary, :disabled=!canApply): "Применить" — emits `apply`
      - `v-btn` (variant=text): "Закрыть" — emits `close`

### ConfirmDialog.vue
- The `open` prop migrates to a `v-model` binding: change `defineProps` to include `open: boolean` and add `defineEmits(['update:open', 'confirm', 'cancel'])`. The parent binds with `v-model:open="confirmOpen"`. Both `confirm` and `cancel` handlers must also emit `update:open` with `false` to close the dialog.
- Replace custom dialog with `v-dialog` (v-model=open, max-width=400px, persistent):
  - `v-card`:
    - `v-card-title`: "Подтверждение"
    - `v-card-text`: `{{ message }}` prop
    - `v-card-actions`:
      - `v-spacer`
      - `v-btn` (variant=text, @click="emit('cancel'); emit('update:open', false)"): "Отмена"
      - `v-btn` (color=primary, @click="emit('confirm'); emit('update:open', false)"): "Да"

### MdEditor.vue
- Prop interface **unchanged**: accepts `modelValue: string`, emits `update:modelValue` and `save`
- `v-textarea` (outlined, auto-grow, label="Редактировать Markdown", :model-value=modelValue, @update:model-value="$emit('update:modelValue', $event)")
- `v-btn` (color=primary, @click=handleSave): "Сохранить" — emits `save` with current content

### MdViewer.vue
- Prop name `content: string` is preserved unchanged.
- `v-sheet` (border, rounded, color=surface, class="pa-3"):
  - `<pre>` tag with `font-family: monospace`, `overflow: auto`, full content

### OllamaStatus.vue
- Prop interface **unchanged**: accepts `health: { status: string; model_loaded: boolean; model: string } | null`
- Renders as `v-chip` with:
  - `ok` → color=success, icon=mdi-check-circle
  - `error` → color=error, icon=mdi-alert-circle
  - `warning` → color=warning, icon=mdi-alert
  - `unknown` / null → color=default, icon=mdi-help-circle
- Label: status text + model name if `health.model_loaded` is true

### WizardSteps.vue
- **Deleted.** Replaced by `v-stepper` in `SessionDetailView`.

---

## Out of Scope

- No changes to API layer (`src/api/`, `src/stores/`)
- No changes to routing logic (`src/router/`)
- No new features or business logic changes
- No language changes (Russian throughout)
- No manual dark mode toggle (system preference only)
