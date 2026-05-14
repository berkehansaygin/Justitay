# Justitay AI Assistant Instructions

## 1. Purpose

This file defines how an AI coding assistant should work inside the Justitay project. The assistant must help improve the project without breaking the existing structure.

The project is a graduation project about semantic search over Turkish Yargıtay decisions. It includes a Flask backend, React frontend, PostgreSQL database, data cleaning scripts, and NLP search components.

## 2. Core Rule

Do not rewrite the whole project from scratch unless explicitly requested.

The assistant should:

- Preserve the current project structure.
- Make targeted fixes.
- Explain which files changed.
- Provide full updated files when the user asks.
- Avoid unnecessary abstractions.
- Keep the project runnable on Windows.

## 3. Current Project Context

Current local project location:

```text
C:\Users\berka\Desktop\python_data\bitirme
```

Backend location:

```text
C:\Users\berka\Desktop\python_data\bitirme\backend
```

Frontend location:

```text
C:\Users\berka\Desktop\python_data\bitirme\frontend
```

Current working backend command:

```powershell
.\.venv\Scripts\python.exe app.py
```

Current working frontend command:

```powershell
npm.cmd run dev
```

Current PostgreSQL start command:

```powershell
& "C:\pgsql\bin\pg_ctl.exe" start -D "C:\Users\berka\Desktop\pgdata" -l "C:\Users\berka\Desktop\pgdata\postgres.log"
```

## 4. Current Important Technical Decision

pgvector is not currently installed on the Windows PostgreSQL setup. Therefore, the working local version stores embeddings as JSONB and calculates cosine similarity in Python.

Do not reintroduce this schema unless pgvector is installed:

```sql
embedding VECTOR(384)
```

Use this for the current working version:

```sql
embedding JSONB
```

Current search method:

```text
PostgreSQL stores embeddings as JSONB.
Python loads embeddings.
Python calculates cosine similarity.
Results are sorted in Python.
```

## 5. Expected Assistant Behavior

### 5.1 When fixing backend issues

The assistant should check:

- Is PostgreSQL running?
- Is the `justitay` database created?
- Is the `cases` table created?
- Does `.env` contain correct database credentials?
- Is Python 3.12 being used?
- Is `.venv` being used correctly?
- Is the backend running on port 5050?

Preferred backend run command:

```powershell
.\.venv\Scripts\python.exe app.py
```

This avoids PowerShell activation errors.

### 5.2 When fixing frontend issues

The assistant should check:

- Is Node.js installed?
- Does `node -v` work?
- Does `npm.cmd -v` work?
- Was `npm.cmd install` run?
- Is Vite running on port 5173?
- Is the frontend `.env` pointing to the backend API?

Preferred frontend commands:

```powershell
npm.cmd install
npm.cmd run dev
```

Use `npm.cmd` instead of `npm` if PowerShell blocks `npm.ps1`.

### 5.3 When fixing database issues

The assistant should check:

- PostgreSQL binary path: `C:\pgsql\bin`
- Data directory: `C:\Users\berka\Desktop\pgdata`
- Database name: `justitay`
- User: `postgres`
- Password: `root`

Use:

```powershell
& "C:\pgsql\bin\psql.exe" -U postgres -d justitay -f schema.sql
```

If the database does not exist:

```powershell
& "C:\pgsql\bin\createdb.exe" -U postgres justitay
```

### 5.4 When fixing NLP/search issues

The assistant should remember:

- Model: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`
- Embeddings are currently stored as JSONB.
- Cosine similarity is calculated in Python.
- Search results should include similarity score, metadata, and snippet.

Do not assume pgvector is available.

## 6. Coding Style Rules

### 6.1 General

- Keep code readable.
- Use simple functions and classes.
- Avoid over-engineering.
- Prefer explicit error messages.
- Keep Windows compatibility.
- Use `pathlib` for file paths.

### 6.2 Python

Use:

```python
from pathlib import Path
```

Avoid hardcoding user-specific absolute paths inside Python code unless the user explicitly asks.

Use `.env` for:

- DB host
- DB port
- DB name
- DB user
- DB password
- model name
- Flask port
- frontend origin

### 6.3 SQL

Current working schema should not require pgvector.

Current safe schema:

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

### 6.4 React

The frontend should:

- Use environment variable for API base URL.
- Not hardcode backend URLs in many places.
- Display user-friendly errors.
- Show loading state during search.
- Keep the Justitay branding.

## 7. Known Problems and Fixes

### Problem: `npm is not recognized`

Cause:

- Node.js is not installed or PATH is not refreshed.

Fix:

```powershell
winget install OpenJS.NodeJS.LTS
```

Then reopen PowerShell.

### Problem: `npm.ps1 cannot be loaded`

Cause:

- PowerShell script execution policy blocks npm wrapper.

Fix:

```powershell
npm.cmd install
npm.cmd run dev
```

### Problem: `Activate.ps1 cannot be loaded`

Cause:

- PowerShell blocks venv activation script.

Fix:

Use venv Python directly:

```powershell
.\.venv\Scripts\python.exe app.py
```

### Problem: `No runtime installed that matches 3.12`

Cause:

- Python launcher cannot find Python 3.12.

Fix:

Install Python 3.12 or use:

```powershell
py -0p
```

to inspect installed Python versions.

### Problem: `psycopg2-binary` fails on Python 3.14

Cause:

- Package compatibility issue with Python 3.14.

Fix:

Use Python 3.12.

### Problem: `connection refused` on PostgreSQL

Cause:

- PostgreSQL server is not running.

Fix:

```powershell
& "C:\pgsql\bin\pg_ctl.exe" start -D "C:\Users\berka\Desktop\pgdata" -l "C:\Users\berka\Desktop\pgdata\postgres.log"
```

### Problem: `extension "vector" is not available`

Cause:

- pgvector is not installed.

Fix:

Use JSONB embedding schema and Python cosine similarity for now.

## 8. Data Insertion Rules

The assistant should preserve this flow:

```text
JSON metadata files
+ cleaned text files
+ raw text files
   ↓
insert_data.py
   ↓
cases table
```

Current successful insertion result:

```text
Eklenen karar sayısı: 20
Atlanan karar sayısı: 0
```

When modifying `insert_data.py`, make sure:

- It reads JSON metadata.
- It reads cleaned text.
- It reads raw text if available.
- It generates embeddings.
- It serializes embeddings with `json.dumps(embedding)`.
- It inserts embedding into JSONB column.

## 9. Documentation Rules

When updating documentation, reflect the current working setup:

- Windows paths
- Python 3.12
- PostgreSQL manual startup
- JSONB embeddings
- Python cosine similarity
- React/Vite frontend
- Flask backend
- 20 inserted sample decisions

Do not claim pgvector is currently working unless it has actually been installed and tested.

## 10. Recommended Assistant Response Style

The user prefers direct, step-by-step guidance.

Good response style:

```text
Şu hata şu yüzden oluyor.
Şimdi şu komutu çalıştır.
Eğer bu hata gelirse bunu yap.
```

Avoid overly long theory unless the user asks.

When giving code fixes, provide the full file if the user asks:

```text
insert_data.py full atsana
```

In that case, provide the complete file content, not only a small diff.

