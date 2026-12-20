# Phase 5 — Gitea Source Code Management

## Concept

Git is local version control. Gitea is a lightweight self-hosted Git service
that adds a remote repository, web UI, access control, and webhooks. ForgeOps
uses Gitea instead of GitHub/GitLab because the platform must be local only.

## Architecture

```text
Developer → Gitea (127.0.0.1:3001) → webhook → Jenkins (Phase 6)
```

| File | Purpose |
|---|---|
| `containers/gitea/compose.yml` | Rootless Gitea with SQLite and named volumes |
| `scripts/gitea-setup.sh` | Admin user, API token, repository, remote, push |

Remotes:

- `origin` → `https://github.com/udhaya-168/ForgeOps.git` (external portfolio copy)
- `gitea` → `http://127.0.0.1:3001/forgeopsadmin/ForgeOps.git` (local source of truth)

## Practical commands

The setup script requires `GITEA_ADMIN_PASSWORD` in the environment; it has no
built-in default. Export a strong value before running:

```bash
cd containers/gitea
podman-compose -f compose.yml up -d
curl -fsS http://127.0.0.1:3001/api/healthz

cd ../..
: "${GITEA_ADMIN_PASSWORD:?set GITEA_ADMIN_PASSWORD first}"
./scripts/gitea-setup.sh
git remote -v
git ls-remote --heads gitea
```

## Verification performed

- Gitea image `1.22.6-rootless` pulled and started with rootless Podman
- Health endpoint returned 200
- Admin user created and API token issued
- `ForgeOps` repository created in Gitea
- `main` pushed to Gitea at commit `fae9329`
- Two remotes configured: `origin` (GitHub) and `gitea` (local)

## Troubleshooting

| Symptom | Likely cause | Diagnosis |
|---|---|---|
| Port 3001 refused | Gitea still starting | `podman logs forgeops-gitea`, wait for healthz |
| `401` on API token | Expired/wrong token | Recreate token via setup script |
| Push needs password | Token not passed | Use `http.extraHeader`, do not store token in git config |
| Webhook not firing (Phase 6) | Wrong URL or service down | Check Gitea webhook delivery log |

## Interview preparation

**Beginner:** Is Gitea a replacement for Git?  
**Answer:** No. Gitea hosts Git repositories; Git is still the version control tool.

**Intermediate:** Why keep both GitHub and local Gitea remotes?  
**Answer:** GitHub serves as a public portfolio copy; Gitea is the self-hosted
source of truth that drives the local CI pipeline.

**Advanced:** Why avoid embedding tokens in remote URLs?  
**Answer:** URLs are stored in `.git/config` and appear in logs. Pass tokens
per-command instead and rotate them regularly.

**Scenario:** A push to Gitea succeeds but Jenkins does not build. What do you check?  
**Answer:** Pushed branch, webhook delivery status, Jenkins trigger configuration,
and network reachability between containers.
