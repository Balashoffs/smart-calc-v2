# SmartCalc v2 — Vuetify UI Redesign

**Date:** 2026-03-25
**Status:** Approved

## Overview

Full replacement of the current raw HTML + custom CSS frontend with Vuetify 3 (Material Design). All 4 screens redesigned. Russian language preserved throughout. Purple accent (`#aa3bff`) retained as primary color.

---

## Foundation

### Dependencies
- Install `vuetify` (v3) + `@mdi/font` (Material Design Icons)
- Remove dependency on custom `style.css` CSS variable theming

### Vuetify Configuration (`main.ts`)
- Create Vuetify instance with custom theme:
  - `primary: #aa3bff` (purple)
  - Light and dark theme variants matching current palette
  - Dark mode triggered via `prefers-color-scheme: dark`
- Register Vuetify plugin in Vue app

### App Shell (`App.vue`)
- Wrap entire app in `<v-app>`
- Replace custom nav bar with `<v-app-bar>`:
  - App title/logo on the left
  - Nav links (Спецификации, Настройки) as `v-btn` in center/right
  - Logout button (`v-btn`, outlined) on the far right
- `<v-main>` wraps `<router-view>`

---

## Views

### LoginView.vue
- Full-height centered layout using `v-container` with `align="center" justify="center"`
- `v-card` (max-width 420px, elevation=4):
  - `v-card-title`: "SmartCalc v2"
  - `v-card-text`:
    - `v-text-field` for email (outlined, label="Email", type=email, autocomplete=off)
    - `v-text-field` for password (outlined, label="Password", type=password, autocomplete=new-password)
    - `v-alert` (type=error, v-if=error) for error messages
  - `v-card-actions`:
    - `v-btn` (block, color=primary, type=submit, :loading=loading): "Войти"

### SessionsView.vue
- `v-container`:
  - `v-card` (upload section):
    - `v-card-title`: "Загрузить спецификацию"
    - `v-card-text`:
      - `v-file-input` (accept=".xlsx,.xls", outlined, label="Выберите файл")
      - `v-btn` (color=primary, :loading=uploading): "Загрузить"
  - `v-card` (sessions table):
    - `v-card-title`: "Сессии"
    - `v-data-table`:
      - Columns: #, Файл, Статус, Дата, Действие
      - Action column: `v-btn` (size=small, color=primary): "Открыть"
      - Status column: `v-chip` with color based on status value

### SessionDetailView.vue (Wizard)
- `v-container`:
  - `v-stepper` (v-model=currentStep, alt-labels):
    - Step 1 — "xlsx → MD": view raw markdown
    - Step 2 — "Очистка": edit cleaned markdown
    - Step 3 — "Нормализация ГОСТ": normalized rows table
  - Each step content in `v-stepper-window-item`:
    - Step 1: `v-sheet` (border, rounded, monospace) with `<pre>` content + download `v-btn` (mdi-download icon)
    - Step 2: `MdEditor` component (now using `v-textarea`) + download `v-btn`
    - Step 3: `SpecRowsTable` component + download `v-btn`
  - Navigation: `v-btn` "Назад" (outlined) and `v-btn` "Далее" (color=primary) in step actions
  - Re-run confirmation via `ConfirmDialog` (now `v-dialog`)

### SettingsView.vue
- `v-container`:
  - `v-card`:
    - `v-card-title`: "Настройки Ollama"
    - `v-card-text`:
      - `v-text-field` (outlined): URL
      - `v-text-field` (outlined): Порт
      - `v-text-field` (outlined): Модель
      - `OllamaStatus` component (now `v-chip`)
      - `v-btn` (outlined): "Проверить подключение"
    - `v-card-actions`:
      - `v-btn` (color=primary): "Сохранить"
  - `v-snackbar` (v-model=saved, timeout=2000, color=success): "Настройки сохранены"

---

## Components

### SpecRowsTable.vue
- Replace `<table>` with `v-data-table-server`:
  - Server-side pagination (100 rows/page)
  - Columns: #, Наименование, Тип/Марка, Артикул, Производитель, Ед., Кол-во, Раздел, ИИ, Удалить
- Inline editing: `v-text-field` (density=compact, variant=underlined) for text fields
- Section: `v-select` (density=compact) with options: equipment, products, materials
- LLM button: `v-btn` (icon, size=small) with `mdi-robot` icon, disabled if Ollama not available
- Delete button: `v-btn` (icon, size=small, color=error) with `mdi-delete` icon

### LlmExtractModal.vue
- Replace custom modal with `v-dialog` (max-width=500px):
  - `v-card`:
    - `v-card-title`: "Извлечение данных (ИИ)"
    - `v-card-text`:
      - Loading: `v-progress-circular` (color=primary)
      - Error: `v-alert` (type=error)
      - Fields: `v-text-field` (outlined) for article, manufacturer, type_mark
    - `v-card-actions`:
      - `v-btn` (color=primary): "Применить"
      - `v-btn` (variant=text): "Закрыть"

### ConfirmDialog.vue
- Replace custom dialog with `v-dialog` (max-width=400px, persistent):
  - `v-card`:
    - `v-card-title`: "Подтверждение"
    - `v-card-text`: message prop
    - `v-card-actions`:
      - `v-btn` (color=primary): "Да"
      - `v-btn` (variant=text): "Отмена"

### MdEditor.vue
- `v-textarea` (outlined, auto-grow, label="Редактировать Markdown") bound to modelValue
- `v-btn` (color=primary): "Сохранить" — emits `save` event

### MdViewer.vue
- `v-sheet` (border, rounded, color=surface):
  - `<pre>` tag with monospace font, padding, overflow-auto

### OllamaStatus.vue
- `v-chip` with dynamic color:
  - `ok` → color=success
  - `error` → color=error
  - `warning` → color=warning
  - `unknown` → color=default (grey)
- Prepend `mdi-circle` icon
- Displays status text + loaded model name if available

---

## Theme

```js
// Vuetify theme config
themes: {
  light: {
    colors: {
      primary: '#aa3bff',
      background: '#ffffff',
      surface: '#f4f3ec',
    }
  },
  dark: {
    colors: {
      primary: '#c084fc',
      background: '#16171d',
      surface: '#1f2028',
    }
  }
}
```

---

## Out of Scope

- No changes to API layer (`api/`, `stores/`)
- No changes to routing logic
- No language changes (Russian throughout)
- No new features
