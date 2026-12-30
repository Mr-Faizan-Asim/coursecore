# CourseCore

[![CI](https://github.com/Mr-Faizan-Asim/coursecore/actions/workflows/ci.yml/badge.svg)](https://github.com/Mr-Faizan-Asim/coursecore/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A full-stack **course management platform** with **LangGraph AI agents**: Django REST API, React frontend, PostgreSQL, Redis and Celery, shipped with Docker, GitHub Actions CI/CD and Kubernetes manifests.

Instructors build courses (by hand or from an AI-drafted outline), run assignments and quizzes, and grade with an AI assistant. Learners work through lessons, track progress and ask a course tutor that answers from the course's own material, with the source lessons cited.

---

## Features

| Role | What they can do |
|---|---|
| **Learner** | Browse the catalogue, enroll, read lessons, mark them complete (progress is tracked per lesson), hand in assignments, take quizzes with instant feedback, ask the AI tutor, discuss lessons with classmates, earn a shareable certificate for each finished course, get notified about announcements, grades and deadlines |
| **Instructor** | Create and publish courses, organise modules and lessons (Markdown), co-teach, post announcements, create assignments with grading criteria, grade with AI suggestions, generate quizzes from lessons, draft whole course outlines with AI, moderate discussions, revoke certificates, see per-course analytics and rosters |
| **Administrator** | Everything above, plus platform analytics and people management (roles, deactivation) |

**AI agents (LangGraph):**

- **Course Designer:** draft → quality review → revise loop that produces a complete outline you can add to a course in one click
- **Tutor:** RAG over the course's lessons using PostgreSQL full-text search, with guardrails, intent routing and citations
- **Quiz Generator:** extract concepts → write questions → validate → repair loop
- **Grading Assistant:** scores each rubric criterion and drafts feedback; the instructor decides the final grade

The agents run on **OpenAI** or **Anthropic** when you set an API key. Without a key they fall back to a built-in **offline engine**, so the whole product works (and CI tests it) with no keys. See [docs/AI_AGENTS.md](docs/AI_AGENTS.md).

## Tech stack

| Layer | Technology |
|---|---|
| API | Python 3.12, Django 5.2 LTS, Django REST Framework, SimpleJWT (rotating refresh tokens + blacklist), drf-spectacular (OpenAPI 3) |
| AI | LangGraph 1.x, LangChain Core, langchain-openai / langchain-anthropic, Pydantic structured output |
| Data | PostgreSQL 16 (GIN full-text index for retrieval), Redis 7 (cache, rate limits, Celery broker) |
| Async | Celery worker (AI jobs, notification fan-out) + Celery beat (hourly due-date reminders, nightly cleanup) |
| Frontend | React 19, TypeScript, Vite, Tailwind CSS 4, TanStack Query, React Router, Recharts |
| Ops | Multi-stage non-root Docker images, nginx, docker-compose, GitHub Actions (CI, CD to GHCR, CodeQL, Dependabot), Kubernetes + Kustomize (HPA, PDB, NetworkPolicy, probes), Prometheus metrics, JSON logs with request IDs |

## Quick start (Docker)

```bash
git clone https://github.com/Mr-Faizan-Asim/coursecore.git && cd coursecore
cp .env.example .env          # defaults work for a local demo
docker compose up -d --build  # or: make up
open http://localhost:8080
```

The first boot runs migrations and loads demo data (`SEED_DEMO_DATA=true`). Every demo account uses the password **`LearnTeach!2026`**, and the sign-in page has buttons that fill them in.

| Role | Email |
|---|---|
| Administrator | `admin@coursecore.dev` |
| Instructor | `maya.chen@coursecore.dev` (also `daniel.okafor@…`, `sofia.rossi@…`) |
| Learner | `student@coursecore.dev` |

Useful URLs: API docs at `/api/docs/` (Swagger) and `/api/redoc/`, Django admin at `/admin/`, health checks at `/api/health/live/` and `/api/health/ready/`.

To use a real language model, set `AI_PROVIDER=openai` with `OPENAI_API_KEY`, or `AI_PROVIDER=anthropic` with `ANTHROPIC_API_KEY`, in `.env`, then run `docker compose up -d`.

## Local development

**With Docker (hot reload):** `make dev` serves the UI with HMR on http://localhost:5173 and the API on http://localhost:8000.

**Without Docker** (needs PostgreSQL 16; Redis optional, since tasks run inline without it):

```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements/dev.txt
export DATABASE_URL=postgres://coursecore:coursecore@localhost:5432/coursecore
python manage.py migrate && python manage.py seed_demo
python manage.py runserver              # http://localhost:8000

# Frontend (second terminal)
cd frontend && npm ci && npm run dev    # http://localhost:5173, proxies /api to :8000
```

## Project structure

```
coursecore/
├── backend/                  Django project
│   ├── config/               settings (base/local/production/test), urls, celery
│   ├── apps/
│   │   ├── core/             health probes, request-id + access-log middleware, error envelope
│   │   ├── accounts/         email-based user model, roles, JWT auth, admin user management
│   │   ├── courses/          categories, courses, modules, lessons, enrollments, progress, announcements
│   │   ├── assessments/      assignments, submissions, grading, quizzes, attempts
│   │   ├── certificates/     completion certificates, public verification, revocation
│   │   ├── discussions/      course and lesson discussions, replies, accepted answers
│   │   ├── notifications/    in-app notifications + Celery fan-out and reminders
│   │   ├── analytics/        role-aware dashboards, per-course analytics
│   │   └── ai/               LangGraph agents, LLM provider layer, offline engine, retrieval, jobs, tutor
│   ├── Dockerfile            multi-stage (runtime / dev), non-root, healthcheck
│   └── scripts/entrypoint.sh web | worker | beat | migrate
├── frontend/                 React + TypeScript + Vite
│   ├── src/{api,auth,components,pages,lib}
│   ├── nginx/                SPA serving, API reverse proxy, security headers/CSP
│   └── Dockerfile
├── k8s/                      Kustomize base + production overlay
├── .github/                  CI, CD, CodeQL, Dependabot
├── e2e/                      Playwright browser smoke test
├── docs/                     architecture, API, AI agents, deployment
├── docker-compose.yml        production-like stack
├── docker-compose.dev.yml    hot-reload overrides
└── Makefile                  `make help`
```

## Architecture

```mermaid
flowchart LR
    U[Browser] --> N[nginx<br/>React SPA + reverse proxy]
    N -->|/api, /admin| A[Django API<br/>gunicorn]
    A --> P[(PostgreSQL)]
    A --> R[(Redis)]
    A -- enqueue AI jobs and<br/>notifications --> R
    R --> W[Celery worker<br/>LangGraph agents]
    B[Celery beat] --> R
    W --> P
    W -. optional .-> L[OpenAI / Anthropic]
    A -. tutor .-> L
```

More detail is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Quality

```bash
make test     # backend pytest (140 tests, ~95% coverage, real PostgreSQL) + frontend Vitest
make lint     # ruff, ruff format, migration drift check, ESLint, TypeScript
make e2e      # Playwright journeys for learner, instructor and admin against a running stack
```

**CI** (`.github/workflows/ci.yml`) runs on every push and PR:

1. Backend lint, migration check, production `check`, OpenAPI validation and tests against PostgreSQL and Redis service containers
2. Frontend lint, typecheck, tests and build
3. Infrastructure lint: hadolint, compose validation, kustomize render and kubeconform
4. Builds both images, starts the full stack with `docker compose --wait`, and smoke-tests login, the catalogue and an async AI job end to end through nginx

**CD** (`cd.yml`) publishes multi-arch images (with SBOM and provenance) to GHCR on every push to `main` and on `v*` tags. On tags it also deploys to Kubernetes when a cluster secret is configured.

## Deployment

- **Single VM:** `docker compose up -d` with a real `.env` (strong `DJANGO_SECRET_KEY`, `DJANGO_SECURE_COOKIES=true` behind TLS)
- **Kubernetes:** `kubectl apply -k k8s/overlays/production` after filling in `secrets.env`. Migrations run in an initContainer. The manifests include an HPA for the API and worker, PodDisruptionBudgets, NetworkPolicies, restricted pod security and read-only root filesystems.

The step-by-step guide is [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## License

MIT. See [LICENSE](LICENSE).
