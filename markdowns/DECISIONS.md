# Justitay Technical Decisions

## Decision 1: Use React + Vite for the frontend

### Decision

The frontend uses React with Vite.

### Reason

React is suitable for building a search interface with result cards, detail pages, loading states, and user interactions. Vite provides a fast local development server.

### Current Status

Frontend runs locally on:

```text
http://localhost:5173
```

Current Windows command:

```powershell
npm.cmd run dev
```

### Notes

On Windows PowerShell, `npm` may be blocked because `npm.ps1` is treated as a script. The project should use `npm.cmd` when necessary.

---

## Decision 2: Use Flask for the backend

### Decision

The backend uses Flask.

### Reason

Flask is simple and sufficient for exposing REST endpoints for search and detail retrieval. It works well with Python-based NLP libraries.

### Current Status

Backend runs locally on:

```text
http://127.0.0.1:5050
```

Current Windows command:

```powershell
.\.venv\Scripts\python.exe app.py
```

### Notes

The backend should not require PowerShell venv activation. Running the venv Python directly is more reliable on Windows.

---

## Decision 3: Use PostgreSQL as the database

### Decision

PostgreSQL is used as the main database.

### Reason

PostgreSQL is reliable, widely used, and supports both relational metadata and advanced search extensions. It can later support pgvector for vector search.

### Current Status

Current database:

```text
Database: justitay
User: postgres
Password: root
Host: localhost
Port: 5432
```

Current PostgreSQL path:

```text
C:\pgsql\bin
```

Current PostgreSQL data directory:

```text
C:\Users\berka\Desktop\pgdata
```

Current startup command:

```powershell
& "C:\pgsql\bin\pg_ctl.exe" start -D "C:\Users\berka\Desktop\pgdata" -l "C:\Users\berka\Desktop\pgdata\postgres.log"
```

---

## Decision 4: Store both raw and cleaned text

### Decision

Each legal decision should store both raw text and cleaned text.

### Reason

Raw text is needed for transparency and legal traceability. Cleaned text is needed for better NLP processing and semantic search.

### Current Implementation

In the `cases` table:

```text
raw_text → full original decision text when available
content  → cleaned text used for search
```

### Consequence

The frontend can show short cleaned snippets in search results and full raw decision text in the detail page.

---

## Decision 5: Use metadata JSON for legal decision fields

### Decision

Decision metadata is stored in a JSONB column.

### Reason

Yargıtay decision metadata may be inconsistent. JSONB allows flexible storage without changing the schema each time a new metadata field is added.

### Current Metadata Fields

Typical fields:

```text
source
query
topic
court
case_no
decision_no
decision_date
row_text
raw_file
```

### Current Column

```sql
metadata JSONB DEFAULT '{}'::jsonb
```

---

## Decision 6: Temporarily avoid pgvector in the Windows working version

### Decision

The current local working version does not use pgvector.

### Reason

The local PostgreSQL setup returned:

```text
ERROR: extension "vector" is not available
Could not open extension control file "C:/pgsql/share/extension/vector.control"
```

This means pgvector is not installed.

### Current Workaround

Embeddings are stored as JSONB:

```sql
embedding JSONB
```

Cosine similarity is calculated in Python.

### Consequence

The project works locally without pgvector, but large-scale search performance will be limited.

### Future Decision

For the final scalable version, install pgvector and migrate to:

```sql
embedding VECTOR(384)
```

Then move similarity search into PostgreSQL.

---

## Decision 7: Use SentenceTransformer multilingual model

### Decision

Use:

```text
sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
```

### Reason

The project searches Turkish legal text, so a multilingual sentence embedding model is more appropriate than an English-only model.

### Current Usage

- `insert_data.py` generates embeddings for cleaned decision texts.
- `SearchService` generates query embeddings.
- Python calculates cosine similarity.

### Embedding Size

```text
384 dimensions
```

---

## Decision 8: Use Python 3.12 for backend development

### Decision

The backend should run with Python 3.12.

### Reason

Python 3.14 caused installation issues, especially with `psycopg2-binary`.

### Current Working Version

Python 3.12 works correctly.

Recommended setup:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe app.py
```

---

## Decision 9: Use `.env` for configuration

### Decision

Database settings, model name, Flask port, and frontend origin should be stored in `.env`.

### Reason

Hardcoded local usernames and passwords caused portability problems when moving from macOS to Windows.

### Current `.env` Example

```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=justitay
DB_USER=postgres
DB_PASSWORD=root
MODEL_NAME=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
FLASK_PORT=5050
FRONTEND_ORIGIN=http://localhost:5173
```

### Consequence

The project is easier to move between different machines.

---

## Decision 10: Keep Windows compatibility as a priority

### Decision

The current project should be runnable on Windows with clear commands.

### Reason

The active development environment is Windows:

```text
C:\Users\berka\Desktop\python_data\bitirme
```

### Current Windows Notes

Use:

```powershell
.\.venv\Scripts\python.exe app.py
```

instead of relying on:

```powershell
.\.venv\Scripts\Activate.ps1
```

Use:

```powershell
npm.cmd run dev
```

instead of relying on:

```powershell
npm run dev
```

when PowerShell blocks scripts.

---

## Decision 11: Start with 20 inserted sample decisions

### Decision

The current local demo uses 20 inserted decisions.

### Reason

A small sample dataset is enough to validate the frontend-backend-database-NLP pipeline before scaling.

### Current Result

Data insertion completed successfully:

```text
Eklenen karar sayısı: 20
Atlanan karar sayısı: 0
```

### Future Plan

After the pipeline is stable:

- Increase sample count to 50.
- Improve scraper reliability.
- Remove duplicates.
- Add chunking.
- Scale toward larger Yargıtay datasets.

---

## Decision 12: Keep current project structure instead of rewriting

### Decision

The project should be improved through targeted changes, not rewritten from scratch.

### Reason

The existing backend, frontend, data folders, and scripts are already connected. Rewriting everything would create unnecessary risk.

### Consequence

Future improvements should be made file by file:

- `app.py`
- `config.py`
- `insert_data.py`
- `services/search_service.py`
- frontend API/client files
- frontend UI components
- `schema.sql`

---

## Decision 13: Future hybrid search is still the target

### Decision

The final project should use hybrid search.

### Planned Search Design

```text
Semantic vector search
+ keyword/full-text search
+ metadata filters
+ reranking
```

### Reason

Legal search requires both semantic meaning and exact legal terms. A user may search conceptually, but legal decision retrieval also benefits from exact terms such as court, case number, chamber, and legal keywords.

### Current Status

Only Python-based semantic search is currently active.

### Future Work

- Install pgvector.
- Add PostgreSQL full-text search.
- Add ranking fusion.
- Add cross-encoder reranking.
- Add semantic highlighting.

