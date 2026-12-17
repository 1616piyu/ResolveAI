
# ResolveAI — Incident Operations Platform

ResolveAI is an incident management platform designed to help engineering and DevOps teams record, classify, investigate, and manage service incidents.

The current application provides a FastAPI backend, PostgreSQL persistence, deterministic incident classification, lifecycle management, and a React dashboard.

The long-term goal is to evolve ResolveAI into an AI-powered incident investigation platform with evidence-grounded root-cause hypotheses and remediation recommendations.

## Project Status

**Current stage:** Incident management platform with automated keyword-based classification.

Implemented:
- Incident creation and retrieval.
- PostgreSQL persistence using SQLAlchemy.
- Incident severity and category classification.
- Classification evidence and matched keyword tracking.
- Incident lifecycle management with validated status transitions.
- Application health and database readiness endpoints.
- React dashboard with incident search and filtering.
- Incident statistics and detailed incident inspection.
- Automated backend tests.

Planned:
- Linux and WSL2 development workflow.
- Docker and Docker Compose.
- Kubernetes deployment.
- CI/CD with GitHub Actions.
- Hybrid retrieval-augmented generation (RAG).
- Semantic search using pgvector.
- LangGraph-based AI investigation workflows.
- Evidence-grounded root-cause analysis and remediation suggestions.

The AI investigation engine is not yet implemented.

## Architecture

```mermaid
flowchart TD
    A[Engineer] --> B[React Dashboard]
    B --> C[FastAPI Backend]
    C --> D[Incident API]
    D --> E[Incident Service]
    E --> F[Keyword Classifier]
    E --> G[SQLAlchemy]
    G --> H[(PostgreSQL)]
```

### Technology Stack

| Component | Technology |
|---|---|
| Frontend | React 19 |
| Frontend tooling | Vite |
| Backend | Python 3.11, FastAPI |
| Database | PostgreSQL 18 |
| ORM | SQLAlchemy |
| Database driver | Psycopg |
| Validation and testing | Pytest, HTTPX |
| Frontend linting | Oxlint |
| Future AI workflow | LangGraph (planned) |
| Future vector search | pgvector (planned) |

## Current Features

### 1. Incident Management

Create incidents with:
- Title
- Description
- Affected service
- Severity

Incident records are stored in PostgreSQL and can be retrieved through the API.

### 2. Automatic Classification

The current classifier uses deterministic keyword matching.

Supported categories:
- Authentication
- Database
- Network
- Deployment
- Infrastructure
- Application

Classification results include:
- Predicted category
- Matched keywords
- Category scores
- Explanation
- Tied categories when classification is ambiguous

This is a rule-based classifier, not an LLM-based classification system.

### 3. Incident Lifecycle

Supported transitions:

| Current status | Available next status |
|---|---|
| received | investigating |
| investigating | identified |
| identified | mitigating, investigating |
| mitigating | resolved, investigating |
| resolved | None |

Invalid transitions are rejected by the backend.

### 4. Operations Dashboard

The React dashboard provides:
- Total incident statistics
- Active and resolved incident counts
- Critical incident count
- Incident search
- Status and severity filters
- Incident details
- Classification evidence
- Lifecycle status updates
- Incident creation and refresh

### 5. Health and Readiness

- `/health` checks whether the application is running.
- `/ready` checks whether PostgreSQL is reachable.

## Project Structure

```text
resolveai/
│
├── app/
│   ├── agents/
│   │   ├── __init__.py
│   │   └── state.py
│   │
│   ├── models/
│   │   ├── __init__.py
│   │   └── incident.py
│   │
│   ├── routes/
│   │   └── incidents.py
│   │
│   ├── schemas/
│   │   └── incident.py
│   │
│   ├── services/
│   │   ├── incident_classifier.py
│   │   └── incident_service.py
│   │
│   ├── create_tables.py
│   ├── database.py
│   └── main.py
│
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── services/
│   │   │   └── api.js
│   │   ├── App.jsx
│   │   ├── App.css
│   │   ├── index.css
│   │   └── main.jsx
│   ├── package.json
│   └── vite.config.js
│
├── tests/
│   ├── test_health.py
│   ├── test_incident_classifier.py
│   ├── test_incident_service.py
│   └── test_incidents.py
│
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Getting Started

### Prerequisites

Install the following:

- Python 3.11+
- PostgreSQL
- Node.js and npm
- Git

### 1. Clone the repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd resolveai
```

Replace the URL with your actual GitHub repository URL.

### 2. Set up the Python environment

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
pip install -r requirements.txt
```

### 3. Configure PostgreSQL

Create a PostgreSQL database named `resolveai`.

Create a root `.env` file using `.env.example` as a template.

Example:

```env
DB_USER=postgres
DB_PASSWORD=your_local_database_password
DB_HOST=localhost
DB_PORT=5432
DB_NAME=resolveai
```

Use your own local database credentials. Never commit `.env` or real credentials.

### 4. Create database tables

From the project root:

```powershell
python -m app.create_tables
```

The current implementation creates tables through SQLAlchemy metadata.

### 5. Start the backend

```powershell
uvicorn app.main:app --reload
```

Backend:

```text
http://127.0.0.1:8000
```

API documentation:

```text
http://127.0.0.1:8000/docs
```

### 6. Configure the frontend

Create `frontend/.env`:

```env
VITE_API_BASE_URL=http://127.0.0.1:8000
```

Install frontend dependencies:

```powershell
cd frontend
npm ci
```

Start the frontend:

```powershell
npm run dev
```

Dashboard:

```text
http://localhost:5173
```

Keep the backend and frontend running in separate terminals.

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Application health |
| GET | `/ready` | Database readiness |
| POST | `/incidents` | Create an incident |
| GET | `/incidents` | List incidents |
| GET | `/incidents/{incident_id}` | Retrieve one incident |
| PATCH | `/incidents/{incident_id}/status` | Update incident status |

Interactive API documentation is available at `/docs`.

## Testing

### Backend tests

From the project root:

```powershell
python -m pytest -q
```

### Frontend lint

From the frontend directory:

```powershell
npm run lint
```

### Frontend production build

```powershell
npm run build
```

## Development Roadmap

| Phase | Planned work |
|---|---|
| 0 | Working application, documentation and GitHub publication |
| 1 | WSL2, Linux and Bash fundamentals |
| 2 | Docker containerization |
| 3 | Docker Compose |
| 4 | Local Kubernetes |
| 5 | Monitoring and troubleshooting |
| 6 | GitHub Actions CI/CD |
| 7 | LangGraph, hybrid RAG and AI investigation |
| 8 | Final documentation, deployment and portfolio release |

## Engineering Goals

ResolveAI is being developed as a practical engineering project to explore:

- REST API design
- Backend architecture
- Database integration
- Incident lifecycle management
- Classification explainability
- Frontend/backend integration
- Automated testing
- Linux and DevOps workflows
- Containerization and orchestration
- AI-assisted incident investigation

## License

This project is currently a personal development project. A license can be added when the repository's distribution terms are decided.
