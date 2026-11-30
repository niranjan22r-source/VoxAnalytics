# VoxAnalytics

VoxAnalytics is a voice-first AI data analytics platform for non-technical users. Upload a CSV or Excel dataset, ask questions in plain English or by voice, and get computed answers, visualizations, and clear explanations.

## Problem Statement

Most analytics tools require SQL, spreadsheets formulas, or BI expertise. Non-technical users often know the question they want to ask but cannot translate it into queries or charts.

## Proposed Solution

VoxAnalytics provides a natural-language and voice-driven analytics workspace:

- Upload tabular datasets (CSV/XLSX/XLS)
- Profile data quality and structure automatically
- Ask questions by typing or speaking
- Convert questions into validated, structured analytics operations
- Execute safe Pandas computations (no arbitrary LLM-generated code execution)
- Generate charts and plain-language explanations
- Export results and reports

## Main Features

- **Dataset management**: Upload, list, preview, profile, select active dataset, delete.
- **Voice-first query input**: Browser Web Speech API microphone input with live transcript, plus normal text input.
- **Natural-language analytics**: Deterministic local interpreter for common analytics questions; optional OpenAI-compatible LLM planner for richer interpretation.
- **Safe execution**: LLM returns structured JSON validated by Pydantic; operations run through a whitelisted Pandas executor. No `eval`/`exec` on model output.
- **Automatic visualization**: Recharts-based bar, horizontal bar, line, area, pie, donut, histogram, scatter/metric views with chart-type switching where applicable.
- **AI insights**: Computed facts, AI interpretation, and caveats separated in responses.
- **Query history**: Persisted in SQLite, viewable and deletable.
- **Reports/exports**: Query result CSV, dataset summary CSV, PDF report, chart PNG export from analytics workspace.
- **Themes**: Light/dark theme toggle, local persistence, system preference on first visit.
- **Docker deployment**: Frontend + backend started via Docker Compose.

## Architecture

```
User (Browser)
  ├─ React + Vite UI (voice input, charts, tables)
  │    └─ /api requests
  └─ Nginx (Docker) proxies /api
        └─ FastAPI backend
             ├─ Dataset service (upload, parse, profile, preview)
             ├─ Analytics service (interpret -> validate -> execute -> chart -> explain)
             ├─ LLM service (OpenAI-compatible, optional)
             ├─ Report service (CSV/PDF export)
             └─ SQLite + file storage volume
```

### Analytics Flow

```
User question
  -> Query interpretation (LLM structured JSON or local deterministic parser)
  -> Pydantic schema validation
  -> Schema/column/operation validation
  -> Safe Pandas execution
  -> Chart recommendation
  -> Explanation generation
  -> Frontend visualization
```

## Technology Stack

**Frontend**
- React 18, Vite, JavaScript
- Tailwind CSS
- Lucide React
- Recharts
- Web Speech API (voice recognition) + SpeechSynthesis (optional read aloud)

**Backend**
- Python, FastAPI, Uvicorn
- Pandas, NumPy
- OpenPyXL / xlrd
- Pydantic / pydantic-settings
- SQLAlchemy + SQLite
- fpdf2 (PDF reports)
- pytest / httpx (tests)

## Folder Structure

```
VoxAnalytics/
├── backend/
│   ├── app/
│   │   ├── core/          # DB, models
│   │   ├── routes/        # API routes
│   │   ├── schemas/       # Pydantic schemas
│   │   ├── services/      # dataset, analytics, llm, report services
│   │   ├── utils/
│   │   ├── config.py
│   │   └── main.py
│   ├── tests/
│   ├── uploads/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   ├── context/
│   │   ├── hooks/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── utils/
│   │   ├── App.jsx
│   │   ├── main.jsx
│   │   └── index.css
│   ├── Dockerfile
│   ├── nginx.conf
│   ├── package.json
│   └── vite.config.js
├── data/samples/
│   └── sales_sample.csv
├── docker-compose.yml
├── .env.example
├── .gitignore
├── LICENSE
└── README.md
```

## Prerequisites

- Docker + Docker Compose (recommended)
- Or for local dev: Python 3.12+, Node.js 20+, npm

## Environment Configuration

Copy `.env.example` to `.env` and configure as needed. The app works without AI keys using the local deterministic analytics fallback.

```bash
cp .env.example .env
```

### AI Provider Configuration (Optional)

VoxAnalytics supports any OpenAI-compatible chat completions API.

```env
AI_API_KEY=your_api_key_here
AI_BASE_URL=https://integrate.api.nvidia.com/v1
AI_MODEL=meta/llama-3.1-70b-instruct
AI_PROVIDER=openai-compatible
```

For NVIDIA: create an API key in NVIDIA NIM/build platform, set `AI_BASE_URL=https://integrate.api.nvidia.com/v1`, and choose a compatible model.

**Security:** API keys are loaded only by the backend from environment variables and are never exposed to the frontend.

## Run with Docker Compose (Recommended)

```bash
docker compose up --build
```

Services:
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- API docs (Swagger): http://localhost:8000/docs

Docker Compose starts both services, configures frontend-to-backend proxying through Nginx, and persists SQLite/uploads in Docker volumes.

## Run Locally (Development)

### Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # optional
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Vite dev server runs on http://localhost:5173 and proxies `/api` to `http://localhost:8000`.

## API Documentation

FastAPI Swagger UI: `http://localhost:8000/docs`

### Main Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/health` | Health check |
| GET | `/api/settings` | Public app/AI settings info |
| POST | `/api/datasets/upload` | Upload CSV/XLSX/XLS |
| GET | `/api/datasets` | List datasets |
| GET | `/api/datasets/{dataset_id}` | Dataset details |
| GET | `/api/datasets/{dataset_id}/profile` | Dataset profile |
| GET | `/api/datasets/{dataset_id}/preview` | Dataset preview rows |
| DELETE | `/api/datasets/{dataset_id}` | Delete dataset |
| POST | `/api/analytics/query` | Natural-language analytics query |
| GET | `/api/analytics/history` | Query history |
| GET | `/api/analytics/history/{query_id}` | Query history item |
| DELETE | `/api/analytics/history/{query_id}` | Delete history item |
| POST | `/api/reports/export` | Export CSV/PDF/dataset summary |

## Supported Analytics Operations

Whitelisted operations executed by the safe Pandas engine:

- `describe` - dataset summary/statistics
- `count` - row/column count
- `sum`, `mean`, `median`, `min`, `max` - numeric aggregations
- `group_by` - group and aggregate
- `sort` - sort rows
- `filter` - filter rows
- `top_n` - top/bottom N rows by value
- `value_counts` - categorical counts
- `correlation` - numeric correlation matrix/pairs
- `missing_values` - missing value analysis
- `duplicates` - duplicate row detection
- `time_series` - trend over time (day/week/month/quarter/year)
- `histogram` - numeric distribution

## Example Dataset & Questions

Sample dataset: `data/samples/sales_sample.csv`

Example questions:
- "What is the total sales?"
- "Which region has the highest sales?"
- "Show monthly sales trends."
- "What are the top 5 products by revenue?"
- "Find missing values in the dataset."
- "Show duplicate records."
- "Compare revenue by category."
- "Show the distribution of revenue."

## Testing

### Backend Tests

```bash
cd backend
.venv/bin/python -m pytest tests -q
```

Covered areas include health, upload (CSV/XLSX), invalid file handling, profiling, missing/duplicate detection, aggregations, group-by, query execution/history, deletion.

### Frontend Build

```bash
cd frontend
npm run build
```

## Known Limitations

- Voice recognition depends on browser support (Web Speech API); best in Chromium-based browsers. Text input always works.
- The local NL interpreter handles common analytics patterns; complex/ambiguous questions may require LLM configuration or clearer phrasing.
- LLM-generated explanations/interpretations are grounded to computed results where possible, but users should treat interpretations as assistive.
- PDF reports include tables and key facts; chart image embedding is supported when chart image data is provided by the client.
- Docker Compose execution could not be validated in this sandbox because Docker socket access was denied (`/var/run/docker.sock` permission denied). Docker files are provided and configured.

## Future Improvements

- Authentication and multi-user workspaces
- Richer semantic parsing with query clarification UI
- More chart types (heatmaps, box plots) and dashboard pinning
- Background processing for very large datasets
- Column-level data cleaning/transformation tools
- Export full multi-chart report packages
- Observability and production deployment hardening
