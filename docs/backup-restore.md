# Backup and Disaster Recovery

## Concept

A backup is only a backup once it has been restored successfully. This module
creates timestamped, integrity-checked backups and a tested restore path for
every piece of ForgeOps state that is not rebuildable from Git.

## What is backed up

| Component | Method | File |
|---|---|---|
| PostgreSQL (`forgeops` DB) | `pg_dump` (plain SQL, gzip) | `postgres-forgeops.sql.gz` |
| Gitea data volume | `podman unshare tar` (consistent: container stopped) | `gitea-data.tar.gz` |
| Gitea configuration volume | `podman unshare tar` | `gitea-config.tar.gz` |
| Jenkins configuration | tar of `JENKINS_HOME` without `workspace/`, `war/`, `plugins/`, `updates/`, `caches/`, logs | `jenkins-home.tar.gz` |
| Git repository | `git bundle --all` (full history, all refs) | `forgeops-repo.bundle` |
| Integrity | `sha256sum` of every file | `SHA256SUMS` |
| Metadata | Host, git HEAD/branch, contents | `manifest.txt` |

Not backed up on purpose (rebuildable or data-only): container images, build
workspaces, Jenkins plugins/war, Prometheus metric data, Grafana state (the
dashboard and datasource are provisioned from Git).

## RPO and RTO

| Objective | Value | Notes |
|---|---|---|
| RPO (max data loss) | 24 h when scheduled daily; 0 for an on-demand run | Run `backup.sh` before risky changes |
| RTO (time to recover) | ~10–15 min for the database, ~15–30 min for Jenkins/Gitea | Measured on this host during testing |

## Commands

```bash
# Create a backup (stops Gitea/Jenkins for a few seconds for consistency)
./scripts/backup.sh

# Faster, crash-consistent backup while everything keeps running
./scripts/backup.sh --no-quiesce

# Check a backup without touching anything
./scripts/restore.sh verify backups/<timestamp>

# Restore the DB into a scratch database and compare it with live (safe)
./scripts/restore.sh test-db backups/<timestamp>

# Destructive restores (require --yes)
./scripts/restore.sh restore-db backups/<timestamp> --yes
./scripts/restore.sh restore-gitea backups/<timestamp> --yes
./scripts/restore.sh restore-jenkins backups/<timestamp> --yes
```

Location: `backups/<timestamp>/` (gitignored). Override with
`FORGEOPS_BACKUP_DIR`; change retention with `BACKUP_RETENTION` (default 7).

## Portal visibility (read-only)

The developer portal's **Backup & Recovery** page calls
`GET /api/v1/backup/runs` to show timestamped runs, completeness
(`manifest.txt` and `SHA256SUMS`), quiesce state, git branch/commit, and file
names/counts/sizes. It never creates backups or restores data; keep using the
commands above. Compose mounts `backups/` read-only into the platform API, and
`backups/.gitkeep` keeps the directory present in clean clones while backup
contents remain gitignored.

## Safety rules

- Backups are timestamped: an existing backup is never overwritten.
- Retention only deletes backups beyond the configured count.
- Every archive is integrity-checked before a run is reported successful.
- A failed run leaves a partial directory for inspection and exits non-zero.
- `test-db` never touches the live database; it creates and drops a scratch DB.
- Destructive restores refuse to run without `--yes`.
- Backup files and directories are mode `600`/`700`.
- No credentials are stored in the scripts; commands use local container auth.

## Scheduling

Not installed automatically (that would be a system configuration change).
To schedule daily backups with a user cron entry:

```cron
15 2 * * * /home/udhayakumar/DevOps-AI-Lab/19-Projects/ForgeOps/scripts/backup.sh >> /home/udhayakumar/DevOps-AI-Lab/19-Projects/ForgeOps/backups/cron.log 2>&1
```

Ask before installing it.

## Testing performed

- `backup.sh` completed: PostgreSQL dump, Gitea data/config, Jenkins config and
  Git bundle, 584K total, all archives verified.
- `verify`: checksums, tars and dump passed.
- Canary row inserted, backed up, then restored into a scratch DB:
  `tables: live=1 restored=1` and `tasks: live=1 restored=1`.
- Scratch database was dropped after the test; live data was unchanged.
- Canary row removed from the live database afterward.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `Permission denied` while tarring Gitea | Files owned by mapped sub-UIDs | Use `podman unshare tar` (already done in the script) |
| `pg_dump` fails | Postgres container stopped | Start the stack first |
| Checksum mismatch | Backup copied/corrupted | Create a new backup; do not restore the broken one |
| Restore test count mismatch | Live data changed after the backup | Expected; restore the backup to see the older state |
| Jenkins slow to stop | Java shutdown | Wait; the script restarts it via the EXIT trap |

## Interview preparation

**Beginner:** Why is a backup without a restore test unreliable?
**Answer:** The files may be corrupt or incomplete; only an actual restore proves they are usable.

**Intermediate:** Why dump PostgreSQL logically instead of copying its data directory?
**Answer:** A live data directory copy can be inconsistent, and rootless volume files are owned by mapped UIDs; `pg_dump` gives a consistent, restorable logical snapshot.

**Advanced:** What do RPO and RTO mean here?
**Answer:** RPO is the maximum acceptable data loss (backup frequency), RTO is the target time to restore service.

**Scenario:** A restore test fails with a checksum error. What do you do?
**Answer:** Do not restore; investigate the backup storage, recreate the backup, and verify again before relying on it.
