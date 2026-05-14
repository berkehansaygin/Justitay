# Justitay Technology Stack

## 1. Overview

Justitay is built as a full-stack legal search application. It uses a React frontend, Flask backend, PostgreSQL database, and NLP models for semantic search over Turkish Yargıtay decisions.

The current Windows-ready version is optimized for local development and demonstration. It avoids pgvector dependency for now because pgvector was not installed on the local PostgreSQL setup.

## 2. Frontend Technologies

### React

Used for building the user interface.

Responsibilities:

- Search page
- Result cards
- API communication
- Decision detail display

### Vite

Used as the frontend development server and build tool.

Local development command:

```powershell
npm.cmd run dev
```

Local frontend URL:

```text
http://localhost:5173
```

### Environment Configuration

Frontend uses `.env` for API configuration.

Example:

```env
VITE_API_BASE_URL=http://127.0.0.1:5050/api/v1/
```

### Node.js and npm

Node.js is required to run the React/Vite frontend.

On Windows PowerShell, `npm` may be blocked by execution policy because `npm.ps1` is treated as a script. In that case, use:

```powershell
npm.cmd install
npm.cmd run dev
```

## 3. Backend Technologies

### Python 3.12

The backend should run with Python 3.12.

Reason:

- Python 3.14 caused package installation issues with `psycopg2-binary`.
- Python 3.12 worked correctly with the project dependencies.

Recommended virtual environment creation:

```powershell
py -3.12 -m venv .venv
```

Recommended backend start command:

```powershell
.\.venv\Scripts\python.exe app.py
```

Using the venv Python directly avoids PowerShell `Activate.ps1` execution policy problems.

### Flask

Used as the backend web framework.

Responsibilities:

- Define REST API endpoints.
- Receive frontend requests.
- Call search services.
- Return JSON responses.

### Flask-CORS

Used to allow requests from the Vite frontend.

Expected frontend origin:

```text
http://localhost:5173
```

### python-dotenv

Used to read backend environment variables from `.env`.

Example backend `.env`:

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

### psycopg2-binary

Used for connecting Flask/Python code to PostgreSQL.

Current role:

- Insert legal cases into PostgreSQL.
- Fetch cases during semantic search.
- Fetch detail records for selected decisions.

## 4. Database Technologies

### PostgreSQL

Used as the main relational database.

Current local setup:

```text
PostgreSQL binary path: C:\pgsql\bin
Data directory: C:\Users\berka\Desktop\pgdata
Database: justitay
User: postgres
Password: root
Port: 5432
```

PostgreSQL is started manually with:

```powershell
& "C:\pgsql\bin\pg_ctl.exe" start -D "C:\Users\berka\Desktop\pgdata" -l "C:\Users\berka\Desktop\pgdata\postgres.log"
```

### Current Table Design

Because pgvector is not available in the current Windows setup, embeddings are stored as JSONB.

Current schema:

```sql
DROP TABLE IF EXISTS cases;

CREATE TABLE cases (
    id SERIAL PRIMARY KEY,
    title TEXT,
    content TEXT NOT NULL,
    raw_text TEXT,
    metadata JSONB DEFAULT '{}'::jsonb,
    embedding JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_cases_metadata
ON cases USING GIN (metadata);
```

### pgvector

pgvector is planned for the final scalable version but is not currently used in the working Windows setup.

Original target:

```sql
embedding VECTOR(384)
```

Current fallback:

```sql
embedding JSONB
```

Reason:

- PostgreSQL returned `extension "vector" is not available`.
- The local system did not have `vector.control` under PostgreSQL extension files.
- To keep the project running, embeddings are stored as JSONB and similarity is calculated in Python.

## 5. NLP and AI Technologies

### sentence-transformers

Used to generate semantic embeddings for both legal decisions and user queries.

Current model:

```text
sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
```

Embedding dimension:

```text
384
```

Current usage:

- `insert_data.py` generates embeddings for cleaned decision texts.
- `SearchService` generates embeddings for user queries.
- Python calculates cosine similarity between query and stored embeddings.

### Current Semantic Search Method

```text
Query text
   ↓
SentenceTransformer model
   ↓
Query embedding
   ↓
Load stored case embeddings from PostgreSQL
   ↓
Cosine similarity in Python
   ↓
Sorted results
```

### Future AI Improvements

Planned improvements:

- pgvector-based similarity search inside PostgreSQL.
- Chunk-based embeddings for long decisions.
- Cross-encoder reranking.
- Legal keyword extraction.
- Decision summarization.
- Semantic highlighting.

## 6. Data Processing Technologies

### Scraping

The project includes scraping-related code for Yargıtay decisions.

Current scraping concerns:

- Duplicate raw text problems.
- Metadata mismatch problems.
- Access limit pages from Yargıtay.
- Missing decision text in some rows.
- Need for careful delays and retry logic.

### Cleaning

Cleaned text is used for NLP and search.

Cleaning goals:

- Remove site/interface artifacts.
- Remove repeated metadata headers.
- Normalize spacing and line breaks.
- Preserve legal reasoning and decision substance.

### JSON Metadata

Each decision has related JSON metadata.

Typical fields:

- source
- query
- topic
- court
- case_no
- decision_no
- decision_date
- row_text
- raw_file

## 7. Windows Development Notes

### Python Version

Use Python 3.12:

```powershell
py -3.12 -m venv .venv
```

Avoid Python 3.14 for this project because package installation may fail.

### PowerShell Execution Policy

If PowerShell blocks `.ps1` scripts, either use:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

or run tools directly without activation:

```powershell
.\.venv\Scripts\python.exe app.py
```

For npm:

```powershell
npm.cmd run dev
```

### Required Running Processes

For the app to work, all three must be running:

```text
1. PostgreSQL server
2. Flask backend on port 5050
3. Vite frontend on port 5173
```

## 8. Current Working Commands

### Start PostgreSQL

```powershell
& "C:\pgsql\bin\pg_ctl.exe" start -D "C:\Users\berka\Desktop\pgdata" -l "C:\Users\berka\Desktop\pgdata\postgres.log"
```

### Load Schema

```powershell
cd "C:\Users\berka\Desktop\python_data\bitirme\backend"
& "C:\pgsql\bin\psql.exe" -U postgres -d justitay -f schema.sql
```

### Insert Data

```powershell
.\.venv\Scripts\python.exe insert_data.py
```

### Start Backend

```powershell
.\.venv\Scripts\python.exe app.py
```

### Start Frontend

```powershell
cd "C:\Users\berka\Desktop\python_data\bitirme\frontend"
npm.cmd run dev
```

