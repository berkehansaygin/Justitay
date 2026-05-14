# Justitay Architecture

## 1. Project Overview

Justitay is a legal decision search system designed to help users search Turkish Yargıtay decisions more meaningfully. The project combines a React frontend, a Flask backend, PostgreSQL database storage, and NLP-based semantic search.

The current Windows-ready version focuses on a working local development setup with approximately 20 sample Yargıtay decisions. The architecture is prepared so that the system can later be expanded to larger datasets and pgvector-based database-level vector search.

## 2. Current Local Architecture

```text
User
 │
 ▼
React + Vite Frontend
http://localhost:5173
 │
 │ REST API requests
 ▼
Flask Backend
http://127.0.0.1:5050/api/v1
 │
 │ psycopg2 connection
 ▼
PostgreSQL Database
Database: justitay
Table: cases
 │
 ▼
Stored Yargıtay Decisions
raw text + cleaned text + metadata + embedding
```

## 3. Main Components

### 3.1 Frontend

The frontend is built with React and Vite. It provides the search interface for users.

Current responsibilities:

- Display the Justitay landing/search page.
- Send user search queries to the backend.
- Show result cards with metadata, snippets, and similarity scores.
- Use `.env` configuration for the backend API base URL.

Frontend local URL:

```text
http://localhost:5173
```

API base URL used by the frontend:

```text
http://127.0.0.1:5050/api/v1/
```

### 3.2 Backend

The backend is built with Flask. It receives search requests from the frontend, calls the search service, and returns matching legal decisions.

Current responsibilities:

- Expose REST API endpoints.
- Load the sentence-transformers embedding model.
- Connect to PostgreSQL.
- Search stored legal decisions.
- Return ranked results to the frontend.
- Allow CORS requests from the frontend port.

Backend local URL:

```text
http://127.0.0.1:5050
```

Main expected endpoints:

```text
POST /api/v1/search
GET  /api/v1/cases/{id}
```

### 3.3 Database

The system uses PostgreSQL as the main database.

Current database:

```text
Database name: justitay
User: postgres
Host: localhost
Port: 5432
```

Current table:

```text
cases
```

Current `cases` table stores:

- `id`
- `title`
- `content`
- `raw_text`
- `metadata`
- `embedding`
- `created_at`

Because pgvector was not installed on the current Windows machine, the current working version stores embeddings as JSONB instead of PostgreSQL `vector` type.

### 3.4 Data Layer

The backend keeps project data under backend directories such as:

```text
backend/data/json
backend/data/raw
backend/data/cleaned
```

The data flow is:

```text
Raw decision files
    ↓
Cleaned decision files
    ↓
Metadata JSON files
    ↓
insert_data.py
    ↓
PostgreSQL cases table
```

### 3.5 NLP Search Layer

The system uses `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`.

Current flow:

```text
User query
   ↓
SentenceTransformer encodes query
   ↓
Backend loads stored embeddings from PostgreSQL
   ↓
Python computes cosine similarity
   ↓
Results are sorted by similarity score
   ↓
Top results returned to frontend
```

This is the current local fallback design because pgvector is not installed. In the final scalable architecture, vector similarity should be moved back into PostgreSQL using pgvector.

## 4. Current Windows Runtime Architecture

The current local Windows setup uses three running processes:

```text
1. PostgreSQL server
2. Flask backend server
3. Vite frontend server
```

### 4.1 PostgreSQL

Started manually with:

```powershell
& "C:\pgsql\bin\pg_ctl.exe" start -D "C:\Users\berka\Desktop\pgdata" -l "C:\Users\berka\Desktop\pgdata\postgres.log"
```

### 4.2 Backend

Started from:

```text
C:\Users\berka\Desktop\python_data\bitirme\backend
```

Using:

```powershell
.\.venv\Scripts\python.exe app.py
```

### 4.3 Frontend

Started from:

```text
C:\Users\berka\Desktop\python_data\bitirme\frontend
```

Using:

```powershell
npm.cmd run dev
```

## 5. Search Request Flow

```text
1. User writes a legal query in the frontend.
2. Frontend sends POST request to /api/v1/search.
3. Flask backend receives the query.
4. SearchService embeds the query using SentenceTransformer.
5. SearchService fetches all stored cases and embeddings from PostgreSQL.
6. Cosine similarity is calculated in Python.
7. Results are sorted by similarity score.
8. Backend returns ranked results as JSON.
9. Frontend displays result cards.
```

## 6. Detail Page Flow

```text
1. User clicks a search result.
2. Frontend requests GET /api/v1/cases/{id}.
3. Backend fetches the selected case from PostgreSQL.
4. Backend returns full raw text, cleaned text, and metadata.
5. Frontend displays full decision detail.
```

## 7. Future Scalable Architecture

For a larger dataset, the architecture should evolve into:

```text
Yargıtay Scraper
   ↓
Raw Text Storage
   ↓
Cleaning Pipeline
   ↓
Chunking Pipeline
   ↓
Embedding Generation
   ↓
PostgreSQL + pgvector
   ↓
Hybrid Search
   ↓
Cross-Encoder Reranking
   ↓
React Frontend
```

Planned improvements:

- Install pgvector and store embeddings as `VECTOR(384)`.
- Use chunk-level indexing for long decisions.
- Add full-text search using PostgreSQL text search.
- Combine semantic search and keyword search through hybrid search.
- Use reranking with a cross-encoder.
- Add better filtering by court, date, chamber, case number, and decision number.
- Add semantic highlighting on the detail page.

## 8. Current Status

Current working state:

- PostgreSQL starts manually through `pg_ctl`.
- Database `justitay` is available.
- Table `cases` is created without pgvector.
- 20 decisions were inserted successfully.
- Backend runs on port 5050.
- Frontend runs on port 5173.
- Search works through Python-based cosine similarity.

