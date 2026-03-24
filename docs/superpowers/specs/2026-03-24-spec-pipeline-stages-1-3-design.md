# Design: Specification Pipeline — Stages 1–3

**Date:** 2026-03-24
**Scope:** Stages 1–3 of the smart_calc_v2 pipeline (xlsx upload → MD conversion → cleaning → GOST normalization)
**Project:** Web application for analysis and normalization of engineering specifications (GOST 21.110-2013)

---

## Context

The application processes working documentation specifications (xlsx files) from different sections (ЭОМ, АИС, etc.), each with a different column structure. The pipeline normalizes them into a unified GOST 21.110-2013 format (sections: equipment / products / materials), enriched with supplier pricing in later stages (4–5).

---

## Tech Stack

| Component | Technology |
|---|---|
| Backend | FastAPI (Python, async) |
| Frontend | Vue 3 + TypeScript, Pinia, Axios |
| Database | PostgreSQL |
| LLM | Ollama (local, Windows, not Docker) |
| xlsx → MD | `markitdown` Python package |
| Auth | JWT (access 15min + refresh 7d, httpOnly cookie) |

---

## Architecture

### Backend structure

```
api/
  auth/              # JWT login/refresh
  specs/             # upload, pipeline stages, row editing
  ollama/            # proxy to Ollama + health check
  settings/          # Ollama connection settings per user

services/
  xlsx_to_md.py      # Stage 1: markitdown conversion
  md_cleaner.py      # Stage 2: MD analysis and cleaning
  gost_normalizer.py # Stage 3: GOST normalization + LLM extraction
```

### Database schema

```sql
users
  id, email, hashed_password

user_settings
  user_id PRIMARY KEY (FK users.id),
  ollama_url TEXT DEFAULT 'http://localhost',
  ollama_port INTEGER DEFAULT 11434,
  ollama_model TEXT DEFAULT 'llama3'

spec_sessions
  id, user_id (FK users.id), filename, file_path TEXT,
  status ENUM(pending, stage1, stage2, stage3, done, error),
  error_message TEXT NULL,
  created_at, updated_at

-- Status transitions:
--   pending   → created on upload start, file saved to disk
--   stage1    → markitdown completed, raw MD saved
--   stage2    → cleaning completed, clean MD saved; OR user saved edited MD
--   stage3    → normalization completed, rows saved
--   done      → user clicked Finish on Step 3
--   error     → any pipeline stage failed; error_message contains details
--
-- Stage 2 edge case: if no valid table found, session stays at stage1.
-- User edits MD in-app textarea and saves → session transitions to stage2.

spec_md_raw
  session_id PRIMARY KEY (FK spec_sessions.id),
  content TEXT              -- upsert on Stage 1 re-run

spec_md_clean
  session_id PRIMARY KEY (FK spec_sessions.id),
  content TEXT              -- upsert on Stage 2 re-run or user save

spec_rows
  id, session_id (FK spec_sessions.id),
  pos INTEGER NOT NULL,     -- sequential within session, 1-based, display order
  name TEXT NOT NULL, type_mark TEXT, article TEXT,
  manufacturer TEXT, unit TEXT NOT NULL, qty INTEGER NOT NULL,
  section ENUM(equipment, products, materials)
```

**File storage:** uploaded xlsx is saved directly on `spec_sessions.file_path` as `uploads/{session_id}/{filename}.xlsx` before markitdown is run. Retained for the session lifetime to allow Stage 1 re-runs. No separate table needed.

**Session ownership:** all endpoints that access session data verify `session.user_id == current_user.id`. Returns 404 (not 403) to avoid leaking session existence.

---

## Pipeline Stages

### Stage 1 — xlsx → Markdown

- User uploads an xlsx file via UI
- Backend runs `markitdown` on the file → produces Markdown text
- Result stored in `spec_md_raw`
- User can view raw MD and download it; clicks "Next" to proceed

**Error handling:** if markitdown fails, session status → `error`, user sees message.

---

### Stage 2 — MD Cleaning

Input: raw MD from Stage 1.

**Known markitdown output patterns to handle:**

| Pattern | Example | Action |
|---|---|---|
| `NaN` in cell | `\| NaN \|` | Treat as empty |
| `Unnamed: N` in header | `\| Unnamed: 1 \|` | Merged-cell artifact — ignore as unnamed column |
| Multiple tables in one MD | "О проекте" + "Спецификация" | Identify which table is the specification |
| Stamp / title block | Table with "Объект", "Шифр", "Название чертежа" | Remove entirely — not a specification |
| "NaN | Щитовое оборудование | NaN | NaN | NaN | NaN | NaN | NaN | NaN | NaN | NaN | NaN | NaN | NaN | NaN | NaN | NaN | NaN | NaN | NaN" | "NaN" or empty strings more than column in specicification |
| "NaN | NaN | NaN | NaN | NaN | NaN | NaN | NaN | NaN | NaN | NaN | 15-22-05.СУ.СО | NaN | NaN | NaN | NaN | NaN | NaN | NaN | NaN" | "NaN" or empty strings more than column in specicification |
| Section header row | `\| 1 \| Оборудование щитов УСО \| NaN \| NaN... \|` | Row with section name, no unit/qty — keep as section marker |
| Sub-header / descriptive row | `\| NaN \| NaN \| Кабель силовой с медными жилами... \| NaN \|` | No unit/qty — skip |
| Numeric header row | `\| 1 \| 2 \| 3 \| 4 \| 5 \|` | Technical markitdown artifact — remove |
| Quantities with `.0` suffix | `21.0`, `5404.0` | Leave as-is in MD text — normalization to integer happens in Stage 3 |

**Specification table identification:**
- Header contains keywords: наименование, ед, кол, количество → specification table
- OR: data rows contain unit-of-measure values (шт., м., упак., кг.) → specification table

**Row acceptance criteria (all three required):**
- `name` — non-empty, non-NaN
- `unit` — recognized unit of measure (list: шт., шт, м., м, м², м³, кг, т, упак., упак, компл., компл, л, пм, п.м.)
- `qty` — numeric value

Result stored in `spec_md_clean`. User can view, download MD, and click "Next".

**Error handling:** if no valid specification table is found, show warning. User can edit the cleaned MD directly in an in-app text editor (plain textarea), save the edited version, and proceed to Stage 3. This replaces the `spec_md_clean` content for that session.

---

### Stage 3 — GOST 21.110-2013 Normalization

Input: cleaned MD from Stage 2.

**Target row schema (`spec_rows`):**

| Field | Description |
|---|---|
| `pos` | Auto-generated sequential position number (never taken from source file) |
| `name` | Equipment/material name and technical description |
| `type_mark` | Type, marking, or model designation |
| `article` | Product article / catalog code |
| `manufacturer` | Manufacturer or supplier name |
| `unit` | Unit of measure |
| `qty` | Quantity (integer) |
| `section` | `equipment` / `products` / `materials` |

**Column mapping:**
- Source files have varying column counts (6, 9, 20+ columns)
- Mapping is determined heuristically from header keywords (e.g. column containing "наименование" → `name`, "ед" → `unit`, "кол" → `qty`, "артикул"/"код" → `article`, "производитель"/"поставщик" → `manufacturer`, "тип"/"марка" → `type_mark`)
- If no recognized header found, columns are matched by position based on order: name, type_mark, article, manufacturer, unit, qty
- LLM assistance for column mapping is NOT used — heuristics only; ambiguous cases fall back to positional mapping

**Section detection:**
- Section-marker rows from Stage 2 (e.g. "Оборудование...", "Изделия и материалы...", "Кабельная продукция...") are used to classify rows
- All rows following a marker until the next marker → assigned that section
- If no section markers found → all rows default to `equipment`

**LLM extraction (Ollama, on-demand per row):**
- Triggered by user clicking "LLM" button on a specific row
- Input: the `name` field value (e.g. `"Автовыключатель ABB S203-C32, арт. 2CDS253001R0324"`)
- Prompt template (sent to Ollama):
  ```
  Extract the article number, manufacturer, and type/marking from the following equipment name.
  Respond ONLY with valid JSON in this exact format: {"article": "...", "manufacturer": "...", "type_mark": "..."}
  Use null for fields that cannot be determined.
  Equipment name: {name}
  ```
- Expected output: `{"article": "2CDS253001R0324", "manufacturer": "ABB", "type_mark": "S203-C32"}`
- Fallback: if response is not valid JSON or cannot be parsed → show raw LLM text to user in a read-only textarea, disable the "Apply" button, show parse error message
- User reviews the suggestion in a popup, edits fields if needed, and clicks "Apply" to update the row
- Used when article/manufacturer are embedded in the name string rather than in separate columns

Result stored as rows in `spec_rows`. User sees an editable table, can edit any field inline, trigger LLM per row, download the cleaned MD (spec_md_clean from Step 2), and click "Finish".

**Row editing API:**
- `PATCH /api/specs/sessions/{session_id}/rows/{row_id}` — partial update of editable fields: `name`, `type_mark`, `article`, `manufacturer`, `unit`, `qty`, `section`. Ownership verified before update.
- `DELETE /api/specs/sessions/{session_id}/rows/{row_id}` — deletes the row and re-numbers all remaining rows in that session sequentially, inside a single database transaction with row-level lock (`SELECT ... FOR UPDATE`) on all rows of the session to prevent race conditions.

**`pos` field:** sequential integer within the session, 1-based, assigned at row creation. Does not change on edit. Re-numbered on delete (transactionally). Frontend uses `pos` as display order.

**Wizard backward navigation — data loss warning:** if user navigates backward and re-runs a stage, all downstream results are overwritten. The UI shows a confirmation dialog: "Re-running this stage will delete all changes made in subsequent steps. Continue?" before proceeding.

**Re-run API:** `POST /api/specs/sessions/{session_id}/rerun` with body `{"stage": 1}` or `{"stage": 2}`. Backend deletes all data for stages ≥ the requested stage (`spec_rows` if stage ≤ 3, `spec_md_clean` if stage ≤ 2, `spec_md_raw` if stage = 1), resets `session.status` to `pending` (for stage 1) or `stage1` (for stage 2), then immediately re-runs the requested stage pipeline step.

**qty normalization:** quantities with `.0` suffix (e.g. `21.0`) are left as-is in `spec_md_clean` text. `gost_normalizer.py` (Stage 3) parses and coerces them to integer when inserting into `spec_rows.qty`.

**Wizard navigation:** backward navigation is allowed (Step 3 → Step 2 → Step 1). Re-running a stage overwrites prior results: `spec_md_raw`/`spec_md_clean` are upserted; `spec_rows` are deleted and re-inserted. Session status reverts to the re-run stage.

**Ollama health check:** checked on settings page open and cached for 30 seconds. Re-checked before each LLM call — if stale cache shows healthy but call fails, error toast is shown and buttons disabled until next check.

**Error handling:**
- Rows with no name after normalization → skipped with warning count shown
- Ollama unreachable → LLM buttons disabled, toast notification
- Ollama model not loaded → shown in `/settings`, LLM buttons disabled

---

## UI Structure (Vue 3)

```
/login                  — JWT login form
/sessions               — list of user's spec sessions
/sessions/:id           — session detail view with step wizard

Wizard steps:
  Step 1 — Raw MD viewer, Download MD button, Next button
  Step 2 — Cleaned MD viewer, Download MD button, Next button
  Step 3 — Editable spec_rows table, per-row LLM button,
            Download MD button, Finish button
```

**Step indicator:** shows current stage (1/2/3) and status of each completed step.

---

## Ollama / LLM Settings

- `/settings` page: configurable Ollama URL, port, model name — stored in `user_settings` per user
- Health check on page open: shows server status + model availability; cached 30 seconds
- Re-checked before each LLM call — if call fails despite cached healthy status, show error toast and disable LLM buttons until next check
- Errors displayed inline (server unreachable, model missing)
- Upload file size limit: 20 MB; MIME type validated (must be `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` or `.xls`); rejected files return HTTP 422 with message
- Step 3 table: paginated at 100 rows per page to handle large specs (500+ rows)

---

## Authentication

- JWT access token (15 min) + refresh token (7 days) in httpOnly cookie
- All `/api/*` endpoints protected except `/api/auth/login`
- Multi-user: each user sees only their own sessions

---

## Out of Scope (this spec)

- Stages 4–5 (local price database, supplier API integration, final spec output)
- Celery / Redis task queue (can be added later if LLM latency becomes a problem)
- OAuth / SSO
- Admin user management
