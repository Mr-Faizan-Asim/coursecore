# Security policy

Please report vulnerabilities privately through GitHub's **Security → Report a vulnerability** on this repository, not in public issues. We aim to acknowledge reports within three working days.

## Built-in protections

- JWT access tokens (30 min) with rotating, blacklisted refresh tokens; a logout endpoint revokes refresh tokens
- Django password validators, rate-limited login and registration
- Role and object-level permissions on every endpoint, covered by tests
- Quiz answers are never sent to learners; the AI tutor refuses to complete graded work
- CSP, `X-Frame-Options`, `nosniff` and a referrer policy on the SPA; secure cookies and HSTS configurable for TLS deployments
- Non-root containers; Kubernetes manifests with restricted Pod Security, read-only filesystems and NetworkPolicies
- CodeQL and Dependabot enabled in CI

## Before going live

Rotate `DJANGO_SECRET_KEY` and the database password, disable demo data (`SEED_DEMO_DATA=false`, build the frontend with `VITE_SHOW_DEMO_ACCOUNTS=false`), and serve only over HTTPS.
