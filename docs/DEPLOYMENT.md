# Deployment

## Configuration reference

All configuration comes from environment variables (see [`.env.example`](../.env.example)).

| Variable | Default | Purpose |
|---|---|---|
| `DJANGO_SECRET_KEY` | none (required in production) | at least 50 random characters; startup fails otherwise |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | comma-separated host names |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | none | e.g. `https://coursecore.example.com` (needed for the admin login) |
| `DJANGO_SECURE_COOKIES` | `true` | secure session and CSRF cookies; set `false` only for plain-HTTP local runs |
| `DJANGO_SECURE_SSL_REDIRECT` | `false` | let Django redirect HTTP to HTTPS (usually the proxy does this) |
| `DJANGO_SECURE_HSTS_SECONDS` | `0` | HSTS max-age once TLS is permanent |
| `DATABASE_URL` | local Postgres | `postgres://user:pass@host:5432/db` |
| `REDIS_URL` | none | cache, throttling and Celery broker |
| `AI_PROVIDER` / `AI_MODEL` | `offline` / provider default | `openai` or `anthropic` for real models |
| `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` | none | provider credentials |
| `AI_FALLBACK_ON_ERROR` | `true` | answer with the offline engine if the provider fails |
| `THROTTLE_ANON`, `THROTTLE_USER`, `THROTTLE_AUTH`, `THROTTLE_AI` | `60/min`, `1200/min`, `20/min`, `30/min` | rate limits |
| `GUNICORN_WORKERS`, `GUNICORN_THREADS`, `GUNICORN_TIMEOUT` | CPU-based, 4, 90 | web server tuning |
| `CELERY_CONCURRENCY` | `2` | worker processes |
| `RUN_MIGRATIONS` | `true` | the `web` entrypoint migrates before starting |
| `SEED_DEMO_DATA` | `false` | load demo data on boot (idempotent) |
| `LOG_FORMAT` / `LOG_LEVEL` | `json` / `INFO` | logging |
| `API_DOCS_PUBLIC` | `true` | serve Swagger and ReDoc without auth (otherwise staff only) |

## Option A: Docker Compose on one host

```bash
cp .env.example .env        # then edit secrets and hosts
docker compose up -d --build --wait
docker compose ps
docker compose logs -f backend worker
```

- Data lives in the `pgdata` and `redisdata` volumes. Back up with `docker compose exec db pg_dump -U coursecore coursecore > backup.sql`.
- Put TLS in front of port `8080` (Caddy, Traefik or a cloud load balancer), then set `DJANGO_SECURE_COOKIES=true` and the HSTS seconds.
- Upgrade with `git pull && docker compose up -d --build --wait`. Migrations run automatically.

## Option B: Kubernetes (Kustomize)

```
k8s/
├── base/                  namespace, config, postgres, redis, backend (+migrate initContainer),
│                          worker, beat, frontend, ingress, HPA, PDB, NetworkPolicies
└── overlays/production/   image tags, host, secretGenerator (secrets.env)
```

```bash
cd k8s/overlays/production
cp secrets.env.example secrets.env       # fill in, never commit
kustomize edit set image coursecore-backend=ghcr.io/<owner>/coursecore-backend:1.0.0 \
                         coursecore-frontend=ghcr.io/<owner>/coursecore-frontend:1.0.0
kubectl apply -k .
kubectl -n coursecore rollout status deploy/coursecore-backend
```

**Production checklist:**

- [ ] Use managed PostgreSQL and Redis: remove `postgres.yaml` and `redis.yaml` from the base resources and point `DATABASE_URL` and `REDIS_URL` at them.
- [ ] Set the real host in the ingress patch, and enable cert-manager (or bring your own TLS secret `coursecore-tls`).
- [ ] Make GHCR packages public or add an `imagePullSecret`.
- [ ] Label your monitoring namespace `coursecore.io/monitoring=true` so Prometheus can scrape `:8000/metrics` through the NetworkPolicy.
- [ ] Set `SEED_DEMO_DATA=false` (the default in k8s) and create an admin with `kubectl -n coursecore exec deploy/coursecore-backend -- python manage.py createsuperuser`.

**Hardening already in place:** restricted Pod Security Standard on the namespace, non-root UIDs, no privilege escalation, all capabilities dropped, read-only root filesystems with `emptyDir` for `/tmp`, seccomp `RuntimeDefault`, resource requests and limits, startup, readiness and liveness probes, topology spread, PDBs, and NetworkPolicies restricting database and Redis access to app pods.

## Option C: GitHub Actions CD

Tagging `vX.Y.Z` publishes images to GHCR and, when `KUBE_CONFIG` and `K8S_SECRETS_ENV` secrets exist, applies the production overlay with that tag and waits for rollouts.

Add both under a GitHub environment named `production`:

- `KUBE_CONFIG`: base64 of a kubeconfig that can apply to the cluster (`base64 -w0 ~/.kube/config`)
- `K8S_SECRETS_ENV`: the full contents of `k8s/overlays/production/secrets.env` (see `secrets.env.example`)

## Operations

| Task | Command |
|---|---|
| Health | `curl https://<host>/api/health/ready/` |
| Logs | JSON on stdout; filter by `request_id` to follow one request across services |
| Metrics | Prometheus scrape of `backend:8000/metrics` |
| Re-run a failed AI job | create a new job; failed jobs keep `error` and `trace` for debugging |
| Rotate `DJANGO_SECRET_KEY` | update the secret and restart; existing sessions and JWTs become invalid |
| Old AI jobs | purged nightly after `AI_JOB_RETENTION_DAYS` (30) |
