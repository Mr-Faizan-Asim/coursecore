# API reference

Interactive documentation is generated from the code: **Swagger UI** at `/api/docs/`, **ReDoc** at `/api/redoc/`, and the raw OpenAPI 3 schema at `/api/schema/`. Run `make schema` to export the schema to `backend/openapi.yml`.

## Conventions

- **Auth:** `Authorization: Bearer <access>`. Get tokens from `POST /api/auth/token/` (`{email, password}`), which returns `{access, refresh, user}`. Refresh with `POST /api/auth/token/refresh/`; refresh tokens rotate and old ones are blacklisted.
- **Pagination:** `?page=2&page_size=50` (max 200), returning `{count, next, previous, results}`
- **Filtering and search:** query parameters listed per endpoint, plus `?search=` and `?ordering=` where supported
- **Errors:** every error uses the same envelope:

```json
{
  "error": {"status": 400, "code": "invalid", "message": "email: This field is required.", "fields": {"email": ["This field is required."]}},
  "request_id": "6f1f0c2c3e7a4f0e9a0d4d0bb4a0b0f1"
}
```

- **Tracing:** send `X-Request-ID` to correlate your logs with ours. It is echoed on every response.

## Endpoints

### Auth and people
| Method | Path | Who | Notes |
|---|---|---|---|
| POST | `/api/auth/register/` | public | `{email, password, first_name, last_name, role: student\|instructor}`, returns tokens |
| POST | `/api/auth/token/`, `/api/auth/token/refresh/` | public | login and refresh (throttled) |
| POST | `/api/auth/logout/` | user | `{refresh}`, blacklists it |
| GET/PATCH | `/api/auth/me/` | user | profile (role is read-only) |
| POST | `/api/auth/change-password/` | user | `{current_password, new_password}` |
| GET/PATCH | `/api/auth/users/` | admin | `?role=&is_active=&search=`; change `role` / `is_active` |

### Courses
| Method | Path | Who | Notes |
|---|---|---|---|
| GET | `/api/courses/` | user | `?scope=catalog\|teaching\|enrolled&category=&level=&status=&tag=&search=` |
| POST | `/api/courses/` | instructor | slug generated from the title |
| GET/PATCH/DELETE | `/api/courses/{slug}/` | read: visible; write: staff | detail includes modules, lessons and your completion flags; delete is refused while learners are enrolled |
| POST | `/api/courses/{slug}/enroll/`, `/unenroll/` | learner | capacity-safe and idempotent |
| POST | `/api/courses/{slug}/publish/`, `/archive/` | staff | publishing needs at least one lesson |
| POST | `/api/courses/{slug}/apply-outline/` | staff | `{outline, replace?}` from the Course Designer |
| GET | `/api/courses/{slug}/students/` | staff | roster with progress |
| GET | `/api/my-learning/` | user | your active courses with progress |
| CRUD | `/api/categories/` | read: user; write: admin | |
| CRUD | `/api/modules/` | read: visible; write: staff | `?course=<slug>` |
| CRUD | `/api/lessons/` | read: enrolled, staff or preview; write: staff | `?course=<slug>`; detail includes previous and next lesson |
| POST | `/api/lessons/{id}/complete/`, `/uncomplete/` | learner | returns `{completed, progress, status}` |
| GET | `/api/enrollments/` | user | yours; staff also see their courses' rosters (`?course=&status=`) |
| CRUD | `/api/announcements/` | read: enrolled or staff; write: staff | notifies learners asynchronously |

### Assessments
| Method | Path | Who | Notes |
|---|---|---|---|
| CRUD | `/api/assignments/` | read: published to learners; write: staff | includes `my_submission` and submission counts |
| POST | `/api/assignments/{id}/submit/` | learner | `{content, link?}`; resubmission allowed until graded |
| GET | `/api/submissions/` | own or staff | `?status=submitted\|graded&course=&assignment=` |
| POST | `/api/submissions/{id}/grade/` | staff | `{score, feedback}`; notifies the learner |
| CRUD | `/api/quizzes/` | read: published to learners; write: staff | nested `questions` writable by staff; learners never receive `correct_index` |
| POST | `/api/quizzes/{id}/attempt/` | learner | `{answers: [int]}`, returns score and per-question review |
| GET | `/api/quizzes/{id}/attempts/` | own or staff | |

### Certificates
Issued automatically when a learner completes every lesson. Run `python manage.py issue_certificates` once after upgrading to cover courses finished earlier.

| Method | Path | Who | Notes |
|---|---|---|---|
| GET | `/api/certificates/`, `/api/certificates/{code}/` | own or staff | `?mine=true&course=` |
| POST | `/api/certificates/{code}/revoke/` | staff | `{reason}`; a revoked certificate is never reissued |
| GET | `/api/certificates/verify/{code}/` | public | name, course, date and validity; no email or revocation reason |

### Discussions
| Method | Path | Who | Notes |
|---|---|---|---|
| GET/POST | `/api/discussions/` | enrolled or staff | `?course=&lesson=&answered=true\|false&search=`; post `{course, lesson?, title, body}` |
| GET/PATCH/DELETE | `/api/discussions/{id}/` | enrolled or staff | detail includes replies; the author edits text, staff set `pinned` and `locked`, either can delete |
| POST | `/api/discussions/{id}/replies/` | enrolled or staff | `{body}`; only staff can reply when locked |
| PATCH/DELETE | `/api/discussion-replies/{id}/` | author (delete: also staff) | |
| POST | `/api/discussion-replies/{id}/accept/`, `/unaccept/` | person who asked or staff | one accepted answer per discussion |

### Notifications and analytics
| Method | Path | Notes |
|---|---|---|
| GET | `/api/notifications/` | `?unread=true&kind=` |
| POST | `/api/notifications/{id}/read/`, `/api/notifications/read-all/` | |
| GET | `/api/notifications/unread-count/` | `{count}` |
| GET | `/api/analytics/overview/` | role-aware dashboard payload (cards, activity series, lists) |
| GET | `/api/analytics/courses/{slug}/` | staff only: progress distribution, lesson completion, assignment and quiz stats, enrollment trend |

### AI
| Method | Path | Notes |
|---|---|---|
| GET | `/api/ai/status/` | active provider and model, list of agents |
| GET | `/api/ai/graphs/` | Mermaid diagrams of every agent graph |
| POST | `/api/ai/jobs/` | instructors and admins. `{kind, input}` returns **202** with `status: pending`. Kinds: `course_outline` `{topic, level, weeks, audience?, goals?, course?}`, `quiz` `{lesson, num_questions, save_as_draft}`, `grading` `{submission}` |
| GET | `/api/ai/jobs/`, `/api/ai/jobs/{id}/` | poll for `succeeded` or `failed`; includes `result`, `trace`, `duration_ms` |
| CRUD | `/api/ai/tutor/threads/` | `{course}`; needs enrollment or staff |
| POST | `/api/ai/tutor/threads/{id}/messages/` | `{content}` returns the assistant message with `citations` and `trace` (throttled as `ai`) |

### Operations
| Path | Notes |
|---|---|
| `/api/health/live/` | liveness (no dependencies) |
| `/api/health/ready/` | readiness: database and cache, with latency; 503 when degraded |
| `/metrics` | Prometheus (blocked at the public nginx) |
| `/admin/` | Django admin |
