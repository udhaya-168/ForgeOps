# ForgeOps Git Workflow

Status: Active for all milestones.

## 1. Purpose

This document defines how changes enter the ForgeOps repository.

The goals are:

- keep `main` verified and usable,
- isolate each milestone in its own branch,
- make commits small and understandable,
- preserve history for learning, portfolio review, and troubleshooting,
- prevent secrets and generated artifacts from entering Git.

## 2. Branch model

### `main`

- Represents verified milestone baselines.
- Do not commit directly to `main`.
- Only updated by merging a completed feature branch.

### Feature branches

Pattern:

```text
feature/<milestone-slug>
```

Examples:

| Branch | Milestone |
|---|---|
| `feature/project-foundation` | Phase 1.1 repository foundation |
| `feature/git-workflow` | Phase 1.2 workflow and verification |
| `feature/task-api` | Phase 2 Task API scaffold |
| `feature/postgres-integration` | Phase 3 PostgreSQL integration |
| `feature/podman-containerization` | Phase 4 containerization |

Rules:

- One feature branch per milestone.
- Create the branch from the latest verified `main`.
- Do not start a new milestone inside an old feature branch.
- Do not delete branches without explicit approval. Branches are portfolio evidence.

## 3. Milestone lifecycle

1. Inspect repository and environment.
2. Propose the milestone and exact files.
3. Wait for approval.
4. Create or switch to the correct feature branch.
5. Implement the smallest verified change.
6. Test and document.
7. Commit with a conventional message.
8. Review the diff.
9. Merge into `main` only after approval.
10. Record what was learned.

## 4. Commit convention

Use Conventional Commits:

```text
<type>(<optional scope>): <short subject>
```

Types:

| Type | Use |
|---|---|
| `feat` | New functionality |
| `fix` | Bug fix |
| `docs` | Documentation only |
| `chore` | Maintenance, no behavior change |
| `test` | Tests only |
| `refactor` | Code restructure without behavior change |
| `ci` | CI/CD configuration |
| `build` | Build/container configuration |
| `security` | Security policy or scanning changes |

Examples:

```text
docs: establish ForgeOps foundation and architecture docs
docs: define git workflow and environment verification
feat(api): add task CRUD endpoints
test(api): add health endpoint tests
security: add gitleaks and trivy policies
```

Commit rules:

- One logical change per commit.
- Never commit secrets, `.env`, keys, tokens, or credentials.
- Never commit generated artifacts such as `node_modules/`, logs, or scan reports.
- Never use force-push or history rewriting without explicit approval.
- Do not claim a milestone complete unless its verification passed.

## 5. Solo pull-request simulation

Even without a remote pull request, simulate review:

```bash
git log main..feature/<branch>
git diff main...feature/<branch>
git status --short --branch
```

Only merge when the diff matches the approved scope.

## 6. Merge policy

Preferred command:

```bash
git merge --no-ff feature/<branch> -m "merge: <milestone>"
```

Why `--no-ff`:

- Preserves an explicit merge commit.
- Shows where a milestone started and ended.
- Keeps history readable for interviews and audits.

Rules:

- Merge only verified milestones.
- Keep the feature branch after merging unless deletion is explicitly approved.
- Never merge with uncommitted local changes.

## 7. Tag policy (future)

Tags are for released, versioned artifacts:

```text
v0.1.0
v0.2.0
v1.0.0
```

Do not create release tags until a real versioned build exists.

## 8. Commands reference

Create a feature branch:

```bash
git switch main
git switch -c feature/<milestone-slug>
```

Check current state:

```bash
git status --short --branch
git log --oneline -n 5
```

Review milestone changes:

```bash
git log main..feature/<milestone-slug>
git diff main...feature/<milestone-slug>
```

Merge a verified milestone:

```bash
git switch main
git merge --no-ff feature/<milestone-slug> -m "merge: <milestone>"
```
