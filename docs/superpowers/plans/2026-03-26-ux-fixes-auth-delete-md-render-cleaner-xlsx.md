# UX Fixes: Auth Persist, Delete Session, MD Render, Cleaner, XLSX Export

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix five UX issues: persist login across page refresh, allow deleting sessions, render markdown as HTML tables, clean more junk patterns from MD (|-|, |Nan|, |Unnamed|), and let users download normalized rows as an XLSX file.

**Architecture:** Three backend endpoint additions (DELETE session, GET download/xlsx) plus one backend service improvement (md_cleaner); three frontend component changes (client.ts localStorage, SessionsView delete button, MdViewer HTML render, SessionDetailView XLSX button). No new dependencies except `marked` on the frontend (`openpyxl` already present via `markitdown[xlsx]`).

**Tech Stack:** FastAPI (Python), Vue 3 + Vuetify 4, Pinia, Axios, `marked` (markdown → HTML), `openpyxl` (XLSX generation)

---

## File Map

| File | Change |
|------|--------|
| `backend/app/config.py` | Default `access_token_expire_minutes` 15 → 10080 |
| `backend/app/api/specs.py` | Add `DELETE /sessions/{id}` and `GET /sessions/{id}/download/xlsx` |
| `backend/app/services/md_cleaner.py` | Extend `_cell_is_empty` to handle `-`, `—`, `Nan`, `---`, `Unnamed:*` |
| `frontend/src/api/client.ts` | Persist/load token in `localStorage` |
| `frontend/src/stores/auth.ts` | Seed `isAuthenticated` from `localStorage` on startup |
| `frontend/src/api/sessions.ts` | Add `deleteSession()` and `downloadXlsx()` |
| `frontend/src/views/SessionsView.vue` | Delete icon button + confirm dialog per session row |
| `frontend/src/components/MdViewer.vue` | Replace `<pre>` with `v-html` rendered by `marked` |
| `frontend/src/views/SessionDetailView.vue` | Add "Скачать XLSX" button in Step 3 actions |

---

## Task 1: Persist auth token across page refresh

**Files:**
- Modify: `frontend/src/api/client.ts`
- Modify: `frontend/src/stores/auth.ts`
- Modify: `backend/app/config.py`

**Problem:** `accessToken` lives in module memory — lost on every page refresh, forcing re-login every ~15 minutes.

- [ ] **Step 1: Write failing test (manual)**

  Open the app, log in, press F5. You are redirected to `/login`. This is the broken behavior to fix.

- [ ] **Step 2: Update `client.ts` to use localStorage**

  Replace the in-memory token block with:

  ```ts
  // frontend/src/api/client.ts
  const TOKEN_KEY = 'auth_token'

  // Load persisted token on startup
  let accessToken: string | null = localStorage.getItem(TOKEN_KEY)

  export function setToken(token: string) {
    accessToken = token
    localStorage.setItem(TOKEN_KEY, token)
  }
  export function clearToken() {
    accessToken = null
    localStorage.removeItem(TOKEN_KEY)
  }
  ```

- [ ] **Step 3: Seed `isAuthenticated` in auth store**

  ```ts
  // frontend/src/stores/auth.ts  — change the ref initializer
  const isAuthenticated = ref(!!localStorage.getItem('auth_token'))
  ```

  The key `'auth_token'` must match `TOKEN_KEY` in `client.ts`.

- [ ] **Step 4: Extend default token lifetime**

  ```python
  # backend/app/config.py
  access_token_expire_minutes: int = 10080  # 7 days; override via .env
  ```

  Without this, users must log in again after 15 minutes even with the persisted token.

- [ ] **Step 5: Verify**

  1. Start backend + frontend.
  2. Log in → navigate to `/sessions` → press F5.
  3. Page should reload on `/sessions` without redirect to `/login`.
  4. Open DevTools → Application → Local Storage → key `auth_token` should be present.
  5. Click logout → key should be removed.

- [ ] **Step 6: Commit**

  ```bash
  git add frontend/src/api/client.ts frontend/src/stores/auth.ts backend/app/config.py
  git commit -m "feat: persist JWT to localStorage so login survives page refresh"
  ```

---

## Task 2: Delete session from sessions list

**Files:**
- Modify: `backend/app/api/specs.py`
- Modify: `frontend/src/api/sessions.ts`
- Modify: `frontend/src/views/SessionsView.vue`

**Problem:** Sessions can never be removed from the list. Users accumulate stale entries with no way to clean up.

- [ ] **Step 1: Write backend test**

  Add to `backend/tests/test_specs.py`:

  ```python
  def test_delete_session(client, db_session, tmp_path, monkeypatch):
      """DELETE /specs/sessions/{id} removes session and associated data."""
      from app.config import settings
      monkeypatch.setattr(settings, "upload_dir", tmp_path)

      # Create a session via upload (reuse helper from existing tests)
      resp = client.post(
          "/api/specs/sessions",
          files={"file": ("test.xlsx", MINIMAL_XLSX_BYTES, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
      )
      assert resp.status_code == 201
      session_id = resp.json()["id"]

      # Delete it
      resp = client.delete(f"/api/specs/sessions/{session_id}")
      assert resp.status_code == 200
      assert resp.json()["status"] == "deleted"

      # Confirm it's gone
      resp = client.get(f"/api/specs/sessions/{session_id}")
      assert resp.status_code == 404
  ```

  Run: `cd backend && python -m pytest tests/test_specs.py::test_delete_session -v`
  Expected: **FAIL** — endpoint does not exist yet.

- [ ] **Step 2: Add DELETE endpoint to `specs.py`**

  Add before the `GET /sessions/{session_id}/md/raw` route:

  ```python
  @router.delete("/sessions/{session_id}", status_code=200)
  def delete_session(
      session_id: int,
      db: Session = Depends(get_db),
      current_user: models.User = Depends(get_current_user),
  ):
      session = _get_session(session_id, current_user, db)
      # Remove uploaded file and empty parent dir
      try:
          file_path = Path(session.file_path)
          file_path.unlink(missing_ok=True)
          upload_dir = file_path.parent
          if upload_dir.exists() and not any(upload_dir.iterdir()):
              upload_dir.rmdir()
      except OSError:
          pass
      db.query(models.SpecRow).filter(models.SpecRow.session_id == session_id).delete()
      if session.md_clean:
          db.delete(session.md_clean)
      if session.md_raw:
          db.delete(session.md_raw)
      db.delete(session)
      db.commit()
      return {"status": "deleted"}
  ```

- [ ] **Step 3: Run test — expect PASS**

  ```bash
  cd backend && python -m pytest tests/test_specs.py::test_delete_session -v
  ```

- [ ] **Step 4: Add `deleteSession()` to frontend API module**

  ```ts
  // frontend/src/api/sessions.ts — add before downloadMd
  export async function deleteSession(sessionId: number) {
    await client.delete(`/specs/sessions/${sessionId}`)
  }
  ```

- [ ] **Step 5: Add delete button + dialog to `SessionsView.vue`**

  **Imports / new refs** (inside `<script setup>`):

  ```ts
  import { getSessions, uploadSpec, deleteSession } from '@/api/sessions'

  const deleteDialog = ref(false)
  const deleting = ref(false)
  const pendingDelete = ref<any>(null)
  ```

  **New functions** (add after `handleUpload`):

  ```ts
  function confirmDelete(item: any) {
    pendingDelete.value = item
    deleteDialog.value = true
  }

  async function doDelete() {
    if (!pendingDelete.value) return
    deleting.value = true
    try {
      await deleteSession(pendingDelete.value.id)
      sessions.value = sessions.value.filter((s) => s.id !== pendingDelete.value.id)
      deleteDialog.value = false
    } finally {
      deleting.value = false
      pendingDelete.value = null
    }
  }
  ```

  **Actions column template** (replace the existing `#item.actions` slot):

  ```html
  <template #item.actions="{ item }">
    <v-btn size="small" color="primary" :to="`/sessions/${item.id}`" class="mr-2">Открыть</v-btn>
    <v-btn size="small" color="error" icon="mdi-delete" @click="confirmDelete(item)" />
  </template>
  ```

  **Confirmation dialog** (add inside `<v-container>` before closing tag):

  ```html
  <v-dialog v-model="deleteDialog" max-width="400">
    <v-card>
      <v-card-title>Удалить сессию?</v-card-title>
      <v-card-text>Файл и все данные будут удалены без возможности восстановления.</v-card-text>
      <v-card-actions>
        <v-spacer />
        <v-btn @click="deleteDialog = false">Отмена</v-btn>
        <v-btn color="error" :loading="deleting" @click="doDelete">Удалить</v-btn>
      </v-card-actions>
    </v-card>
  </v-dialog>
  ```

- [ ] **Step 6: Verify in browser**

  1. Open `/sessions` — each row should show a red trash icon.
  2. Click trash → dialog appears.
  3. Click "Удалить" → row disappears; row is gone on reload.
  4. Click "Отмена" → dialog closes, nothing deleted.

- [ ] **Step 7: Commit**

  ```bash
  git add backend/app/api/specs.py backend/tests/test_specs.py \
          frontend/src/api/sessions.ts frontend/src/views/SessionsView.vue
  git commit -m "feat: add delete session with confirmation dialog"
  ```

---

## Task 3: Render markdown as HTML tables

**Files:**
- Modify: `frontend/src/components/MdViewer.vue`
- Modify: `frontend/package.json` (via npm)

**Problem:** `MdViewer` wraps content in a `<pre>` tag — pipe-delimited markdown tables show as raw ASCII, not rendered grids.

- [ ] **Step 1: Install `marked`**

  ```bash
  cd frontend && npm install marked
  ```

  Verify in `package.json` dependencies: `"marked": "^x.x.x"`.

- [ ] **Step 2: Rewrite `MdViewer.vue`**

  ```vue
  <!-- frontend/src/components/MdViewer.vue -->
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
  ```

  > `v-html` is safe here because the content is backend-generated markdown, not user-supplied HTML.

- [ ] **Step 3: Verify in browser**

  1. Open a session at Step 1 or Step 2.
  2. The MD content area should show rendered HTML — headers bold, table cells in bordered grid.
  3. No raw `|` pipe characters visible.

- [ ] **Step 4: Commit**

  ```bash
  git add frontend/src/components/MdViewer.vue frontend/package.json frontend/package-lock.json
  git commit -m "feat: render markdown as HTML in MdViewer using marked"
  ```

---

## Task 4: Improve MD cleaner — strip `|-|`, `|Nan|`, `|Unnamed|`

**Files:**
- Modify: `backend/app/services/md_cleaner.py`

**Problem:** `_cell_is_empty` only matches exact strings `""`, `"NaN"`, `"nan"`, `"None"`. Cells like `"-"`, `"---"`, `"Nan"`, `"Unnamed: 3"` slip through and appear as junk rows in the cleaned output.

- [ ] **Step 1: Write failing tests**

  Add to `backend/tests/test_md_cleaner.py`:

  ```python
  def test_removes_dash_only_rows():
      """Rows where all cells are '-' or '---' should be stripped."""
      md = (
          "| Наименование | Ед. | Кол. |\n"
          "| --- | --- | --- |\n"
          "| - | - | - |\n"
          "| Насос | шт. | 2 |\n"
      )
      result = clean_md(md)
      assert result is not None
      assert "| - | - | - |" not in result
      assert "Насос" in result

  def test_removes_nan_mixed_case():
      """'Nan' (mixed case) must be treated as empty."""
      md = (
          "| Наименование | Ед. | Кол. |\n"
          "| --- | --- | --- |\n"
          "| Nan | Nan | Nan |\n"
          "| Насос | шт. | 2 |\n"
      )
      result = clean_md(md)
      assert result is not None
      assert "Nan" not in result
      assert "Насос" in result

  def test_removes_unnamed_header_rows():
      """Rows where all cells are 'Unnamed: N' should be stripped."""
      md = (
          "| Наименование | Ед. | Кол. |\n"
          "| --- | --- | --- |\n"
          "| Unnamed: 0 | Unnamed: 1 | Unnamed: 2 |\n"
          "| Насос | шт. | 2 |\n"
      )
      result = clean_md(md)
      assert result is not None
      assert "Unnamed" not in result
      assert "Насос" in result
  ```

  Run: `cd backend && python -m pytest tests/test_md_cleaner.py::test_removes_dash_only_rows tests/test_md_cleaner.py::test_removes_nan_mixed_case tests/test_md_cleaner.py::test_removes_unnamed_header_rows -v`
  Expected: **FAIL** on all three.

- [ ] **Step 2: Update `_cell_is_empty` in `md_cleaner.py`**

  Replace:

  ```python
  def _cell_is_empty(cell: str) -> bool:
      return cell in ("", "NaN", "nan", "None")
  ```

  With:

  ```python
  def _cell_is_empty(cell: str) -> bool:
      c = cell.strip()
      if c in ("", "-", "\u2014", "NaN", "nan", "Nan", "None"):
          return True
      if re.match(r"^-+$", c):            # "---", "----" separator artifacts
          return True
      if c.lower().startswith("unnamed"):  # "Unnamed: 3", "Unnamed: 0_level_1"
          return True
      return False
  ```

- [ ] **Step 3: Run all cleaner tests — expect all PASS**

  ```bash
  cd backend && python -m pytest tests/test_md_cleaner.py -v
  ```

  Expected output ends with: `N passed`.

- [ ] **Step 4: Run full test suite to check for regressions**

  ```bash
  cd backend && python -m pytest tests/ -v
  ```

  Expected: **all green**.

- [ ] **Step 5: Commit**

  ```bash
  git add backend/app/services/md_cleaner.py backend/tests/test_md_cleaner.py
  git commit -m "fix: extend md_cleaner to strip dash/Nan/Unnamed junk cells"
  ```

---

## Task 5: Download normalized rows as XLSX

**Files:**
- Modify: `backend/app/api/specs.py`
- Modify: `frontend/src/api/sessions.ts`
- Modify: `frontend/src/views/SessionDetailView.vue`

**Problem:** After Stage 3 (GOST normalization) the user has no way to export the normalized rows as a file. They can only view them in the table or download the source markdown.

- [ ] **Step 1: Write backend test**

  Add to `backend/tests/test_specs.py`:

  ```python
  def test_download_xlsx_returns_workbook(client, db_session):
      """GET /specs/sessions/{id}/download/xlsx returns a valid xlsx file."""
      import openpyxl, io

      # Build a session at stage3 with one row
      from app import models
      session = models.SpecSession(
          user_id=1, filename="x.xlsx", file_path="", status=models.SessionStatus.stage3
      )
      db_session.add(session)
      db_session.flush()
      db_session.add(models.SpecRow(
          session_id=session.id, pos=1, name="Насос", type_mark="ЦН",
          article="123", manufacturer="Завод", unit="шт.", qty=2,
          section=models.SectionType.equipment,
      ))
      db_session.commit()

      resp = client.get(f"/api/specs/sessions/{session.id}/download/xlsx")
      assert resp.status_code == 200
      assert "spreadsheetml" in resp.headers["content-type"]

      wb = openpyxl.load_workbook(io.BytesIO(resp.content))
      ws = wb.active
      # Row 1 = headers, row 2 = data
      assert ws.cell(1, 1).value == "№"
      assert ws.cell(2, 2).value == "Насос"
  ```

  Run: `cd backend && python -m pytest tests/test_specs.py::test_download_xlsx_returns_workbook -v`
  Expected: **FAIL** — endpoint does not exist yet.

- [ ] **Step 2: Add imports to `specs.py`**

  At the top of `backend/app/api/specs.py`, add:

  ```python
  import io
  import openpyxl
  ```

- [ ] **Step 3: Add `GET /sessions/{session_id}/download/xlsx` endpoint**

  Add before the `GET /sessions/{session_id}` detail route (keep detail route last to avoid shadowing):

  ```python
  @router.get("/sessions/{session_id}/download/xlsx")
  def download_xlsx(
      session_id: int,
      db: Session = Depends(get_db),
      current_user: models.User = Depends(get_current_user),
  ):
      session = _get_session(session_id, current_user, db)
      rows = (
          db.query(models.SpecRow)
          .filter(models.SpecRow.session_id == session.id)
          .order_by(models.SpecRow.pos)
          .all()
      )
      if not rows:
          raise HTTPException(status_code=404, detail="No normalized rows available")

      wb = openpyxl.Workbook()
      ws = wb.active
      ws.title = "Спецификация"
      ws.append(["№", "Наименование", "Тип/марка", "Артикул",
                 "Производитель", "Ед.", "Кол.", "Раздел"])
      for r in rows:
          ws.append([r.pos, r.name, r.type_mark, r.article,
                     r.manufacturer, r.unit, r.qty, r.section])

      buf = io.BytesIO()
      wb.save(buf)
      buf.seek(0)

      base = (session.filename or f"session_{session_id}").rsplit(".", 1)[0]
      filename = base + "_spec.xlsx"
      encoded = quote(filename, safe="")
      return Response(
          content=buf.read(),
          media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
          headers={"Content-Disposition": f"attachment; filename*=UTF-8''{encoded}"},
      )
  ```

- [ ] **Step 4: Run test — expect PASS**

  ```bash
  cd backend && python -m pytest tests/test_specs.py::test_download_xlsx_returns_workbook -v
  ```

- [ ] **Step 5: Add `downloadXlsx()` to frontend API module**

  ```ts
  // frontend/src/api/sessions.ts — add after downloadMd
  export async function downloadXlsx(sessionId: number) {
    return client.get(`/specs/sessions/${sessionId}/download/xlsx`, { responseType: 'blob' })
  }
  ```

- [ ] **Step 6: Add import and download handler to `SessionDetailView.vue`**

  Add to imports:

  ```ts
  import { downloadXlsx } from '@/api/sessions'
  ```

  Add new function (alongside `downloadMdFile`):

  ```ts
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
  ```

- [ ] **Step 7: Add "Скачать XLSX" button in Step 3 card actions**

  Replace the Step 3 `v-card-actions` block:

  ```html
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
  ```

- [ ] **Step 8: Verify in browser**

  1. Complete Stage 3 on a session with rows.
  2. Two download buttons appear: "Скачать MD" and "Скачать XLSX".
  3. Click "Скачать XLSX" → browser saves `<name>_spec.xlsx`.
  4. Open file in Excel/LibreOffice → row 1 is header (`№`, `Наименование`, …), rows below are the normalized data.

- [ ] **Step 9: Run full test suite**

  ```bash
  cd backend && python -m pytest tests/ -v
  ```

  Expected: **all green**.

- [ ] **Step 10: Commit**

  ```bash
  git add backend/app/api/specs.py backend/tests/test_specs.py \
          frontend/src/api/sessions.ts frontend/src/views/SessionDetailView.vue
  git commit -m "feat: export normalized rows as XLSX from stage 3"
  ```

---

## Final verification

After all tasks are complete, do a full end-to-end smoke test:

1. **Auth persist** — log in → F5 → stays on `/sessions`.
2. **Delete** — trash icon → confirm → row gone → reload confirms it's gone.
3. **MD render** — open any session at Step 1 → markdown tables render as HTML grids.
4. **Cleaner** — run Stage 2 on a file with `|-|` / `|Nan|` / `|Unnamed:` rows → those rows absent from cleaned output.
5. **XLSX export** — reach Step 3 → "Скачать XLSX" → valid Excel file with correct headers and row data.

```bash
cd backend && python -m pytest tests/ -v   # all green
```
