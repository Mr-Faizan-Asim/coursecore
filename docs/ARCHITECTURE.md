# Architecture

## Runtime topology

```mermaid
flowchart TB
    subgraph Edge
      I[Ingress / TLS proxy]
    end
    subgraph Web tier
      N[nginx · coursecore-frontend<br/>SPA + reverse proxy + CSP]
    end
    subgraph App tier
      A[Django API · gunicorn gthread<br/>coursecore-backend]
      W[Celery worker<br/>AI jobs, notifications]
      B[Celery beat<br/>schedules]
    end
    subgraph Data tier
      P[(PostgreSQL 16)]
      R[(Redis 7)]
    end
    I --> N --> A
    A --> P & R
    W --> P & R
    B --> R
    W -. HTTPS .-> LLM[OpenAI / Anthropic<br/>optional]
```

| Component | Responsibility | Scales by |
|---|---|---|
| nginx | Serves the hashed React build, proxies `/api`, `/admin`, `/static`; sets the CSP and security headers; blocks `/metrics` | replicas |
| Django API | REST API, auth, permissions, synchronous tutor replies, enqueues jobs | HPA on CPU |
| Celery worker | Runs LangGraph agent jobs and notification fan-out with retries | HPA on CPU |
| Celery beat | Hourly due-date reminders, nightly purge of old AI jobs | exactly 1 |
| PostgreSQL | System of record; GIN `tsvector` index powers tutor retrieval | managed service recommended |
| Redis | Celery broker and results, Django cache, DRF throttling | managed service recommended |

## Backend layering

Each Django app follows the same split:

```
models.py       data + invariants (DB constraints: unique enrollment, progress 0-100, date order)
selectors.py    read-side query helpers (annotations without join explosion)
services.py     business rules (enroll, complete lesson, grade, publish, apply outline)
serializers.py  validation + representation only
views.py        HTTP: permissions, filtering, pagination; delegates to services
tasks.py        Celery entry points; thin wrappers around services
```

Business rules live in services so the API, Celery tasks, AI agents and management commands share them. Examples: enrolling locks the course row (`SELECT … FOR UPDATE`) to respect capacity, and progress is recomputed from `LessonProgress` rows.

### Authorisation model

- **Roles** on the user: `admin`, `instructor`, `student`
- **Course staff** are the owner, co-instructors or an admin (`Course.is_managed_by`). Staff can edit a course, see its roster and analytics, grade its submissions and run AI tools on it.
- **Visibility** (`Course.objects.visible_to`): published courses for everyone; drafts for staff; archived courses for staff and enrolled learners
- **Content access** (lessons, announcements, tutor) requires staff or an active enrollment. `is_preview` lessons are open to any signed-in user.
- Learner actions (enroll, complete lesson, submit, attempt quiz) pass the staff-only object permission, and the service layer authorises them.

### Cross-cutting concerns

| Concern | Implementation |
|---|---|
| Errors | One envelope for every error: `{"error": {status, code, message, fields}, "request_id"}` |
| Tracing | `X-Request-ID` accepted or generated, echoed in responses and attached to every log line |
| Logging | JSON (python-json-logger) in production, one structured access-log line per request |
| Metrics | `django-prometheus` at `/metrics` (requests, latencies, DB and cache) |
| Health | `/api/health/live/` (process) and `/api/health/ready/` (DB + cache), used by Docker and k8s probes |
| Rate limits | DRF throttles backed by Redis: anon, user, `auth` (login/register), `ai` (agent calls) |
| Security | JWT with rotation + blacklist, strict password validation, secure cookies/HSTS via env, non-root images, read-only root FS in k8s, NetworkPolicies, CSP on the SPA |

## Request flows

**Tutor question (synchronous).** `POST /api/ai/tutor/threads/{id}/messages/` stores the question, then runs the tutor graph (guardrail → intent → retrieval or course facts → answer). It stores the reply with citations and the run trace, then returns it. The database transaction is not held open during the model call.

**AI job (asynchronous).** `POST /api/ai/jobs/` validates input and course ownership, creates an `AIJob` (status `pending`) and enqueues `run_ai_job` on commit, then returns `202`. The worker runs the graph and stores the `result`, `trace`, timings and any error, then notifies the user. The UI polls `GET /api/ai/jobs/{id}/` once a second until it finishes.

**Announcement.** The API creates the announcement, and on commit `fan_out_announcement` creates notifications for every active learner. A `dedupe_key` keeps retries idempotent.

## Data model

```mermaid
erDiagram
    User ||--o{ Course : owns
    User }o--o{ Course : co-teaches
    Category ||--o{ Course : groups
    Course ||--o{ Module : has
    Module ||--o{ Lesson : has
    User ||--o{ Enrollment : has
    Course ||--o{ Enrollment : has
    Enrollment ||--o{ LessonProgress : records
    Lesson ||--o{ LessonProgress : completed-in
    Course ||--o{ Announcement : has
    Course ||--o{ Assignment : has
    Assignment ||--o{ Submission : receives
    User ||--o{ Submission : submits
    Course ||--o{ Quiz : has
    Quiz ||--o{ Question : has
    Quiz ||--o{ QuizAttempt : has
    User ||--o{ Notification : receives
    User ||--o{ AIJob : runs
    User ||--o{ TutorThread : opens
    TutorThread ||--o{ TutorMessage : contains
```

## Frontend

- **Routing:** React Router with an authenticated shell, role guards (`RequireRole`) and code-split heavy pages
- **Server state:** TanStack Query with hooks per domain in `src/api/*`, invalidated after mutations, optimistic tutor messages and polling for AI jobs
- **Auth:** access and refresh JWTs. One shared refresh runs on a 401, and failed refresh ends the session.
- **Design system:** "the working notebook". Desk-grey background, white sheets, Oxford-ink blue, one highlighter yellow reserved for progress and "you are here", a red notebook-margin rule. Atkinson Hyperlegible for UI and Literata for reading, both self-hosted.
- **Accessibility:** skip link, visible focus, labelled controls, ARIA progress bars, `prefers-reduced-motion` respected
