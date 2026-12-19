# Phase 1 — Linux and Git Foundations

This document is the teaching reference for Phase 1 of ForgeOps.

It explains the Linux and Git concepts used throughout the project. Every topic
follows the same structure:

1. Simple explanation
2. Why it matters in DevOps
3. Practical commands
4. Real-world examples
5. Common troubleshooting scenarios
6. Interview questions and answers

All commands are examples. This documentation milestone did not install
software, change system configuration, or run destructive commands. Demo
commands that write files use `/tmp/opencode` so the project stays clean.

---

## 1. Linux architecture and Ubuntu fundamentals

### 1.1 Simple explanation

Linux has two main layers:

- **Kernel** — talks directly to hardware: CPU, memory, disk, network.
- **Userspace** — everything you use: shell, editor, Git, Podman, services.

Ubuntu is a Linux distribution. Ubuntu 22.04 LTS means Long-Term Support, with
security updates for years. Your laptop runs Ubuntu 22.04.5 LTS on the x86_64
architecture.

A simplified startup chain:

```text
Firmware → Bootloader → Linux kernel → systemd (PID 1) → services → login/app
```

`systemd` is the init system. It starts and supervises services such as SSH.

### 1.2 Why it matters in DevOps

DevOps work happens at the boundary between the OS and the application.

You need to know:

- which OS and kernel you are on,
- how much CPU/RAM/disk exists,
- what services are running,
- where logs are written,
- whether a failure is in the app or the host.

A deployment that works locally but fails on a server is often an OS
difference: kernel setting, file permission, missing package, or service state.

### 1.3 Practical commands

```bash
uname -a
cat /etc/os-release
hostnamectl
lscpu | grep -E 'Model name|CPU\(s\)|Thread|Core|Socket'
free -h
df -h /
uptime
```

What each does:

| Command | Purpose |
|---|---|
| `uname -a` | Kernel version, hostname, architecture |
| `/etc/os-release` | Reliable OS identity; better than guessing |
| `hostnamectl` | Hostname, OS, kernel, boot info |
| `lscpu` | CPU model, cores, threads |
| `free -h` | RAM and swap usage |
| `df -h /` | Disk usage on root filesystem |
| `uptime` | Load average and uptime |

Expected on this project: `x86_64`, 4 logical CPUs, 16 GiB RAM, ~77 GiB free.

### 1.4 Real-world examples

**IT support:** Before patching a Windows or Linux machine, you check OS build,
uptime, and installed updates. If the machine has not rebooted in 90 days, a
patch may be pending.

**DevOps:** Before starting Jenkins or Prometheus, you check CPU/RAM so a heavy
service does not starve the laptop. This is why ForgeOps uses
`./scripts/verify-environment.sh`.

### 1.5 Common troubleshooting scenarios

| Symptom | Likely cause | First checks |
|---|---|---|
| App slow after deploy | CPU saturation or swap | `uptime`, `free -h`, `top` |
| Tool behaves differently on server | OS/kernel version mismatch | `cat /etc/os-release`, `uname -a` |
| Disk full during build | Build artifacts/logs filled `/` | `df -h /`, `du -sh /var/log` |
| Wrong architecture image | x86_64 vs arm64 mismatch | `uname -m` |

Do not reboot or patch without approval. Diagnose first.

### 1.6 Interview questions and answers

**Beginner:** What is the difference between the Linux kernel and Ubuntu?  
**Answer:** The kernel is the core program managing hardware. Ubuntu is a
distribution that packages the kernel plus tools, libraries, and services.

**Intermediate:** What does load average `1.76, 1.51, 1.22` mean?  
**Answer:** Average number of runnable/waiting processes over 1, 5, and 15
minutes. On a 4-thread CPU, ~1.7 is moderate, not saturated.

**Advanced:** Why check `/etc/os-release` instead of `lsb_release`?  
**Answer:** `/etc/os-release` is a stable systemd-provided file present across
modern distributions. `lsb_release` may not be installed on minimal systems.

**Scenario:** A Jenkins build is slow only on your laptop. What do you inspect?  
**Answer:** `uptime`, `free -h`, `podman stats --no-stream`, and running
processes. Then reduce concurrent services, because the host has only 2 cores.

---

## 2. Linux filesystem hierarchy

### 2.1 Simple explanation

Linux uses one tree starting at `/`. There are no drive letters like `C:\`.
Disks are mounted into directories.

Important directories:

| Path | Purpose |
|---|---|
| `/` | Root of the filesystem |
| `/bin`, `/sbin` | Essential commands (often symlinks to `/usr/bin`) |
| `/etc` | Configuration files |
| `/home` | User home directories |
| `/root` | Root user's home |
| `/var` | Variable data: logs, databases, caches |
| `/tmp` | Temporary files |
| `/usr` | Installed programs and libraries |
| `/opt` | Optional/third-party software |
| `/proc` | Virtual process/kernel information |
| `/sys` | Virtual device/kernel information |
| `/dev` | Device files |
| `/run` | Runtime data, often tmpfs |
| `/mnt`, `/media` | Mount points |
| `/srv` | Service data |

### 2.2 Why it matters in DevOps

Configuration lives in `/etc`, logs in `/var/log`, service data in `/var/lib`,
and process details in `/proc`.

When a container mounts a host directory, you must know what that path means.
When a service cannot start, you check its unit in `/etc/systemd/system` or
`/lib/systemd/system`.

### 2.3 Practical commands

```bash
ls -la /
find /etc -maxdepth 1 -type f | head -n 20
du -sh /var/log 2>/dev/null
df -hT
stat -c '%n : %F' /etc /var/log /proc /dev /run
ls -l /var/log | head -n 20
```

Expected observations:

- `/proc` is not a normal disk directory; it is generated by the kernel.
- `/var/log` grows over time.
- `df -hT` shows filesystem type (for example `ext4`).

### 2.4 Real-world examples

**IT support:** User profiles live under `C:\Users` on Windows; on Linux they
live under `/home/<user>`. User access problems often involve home directory
permissions.

**DevOps:** PostgreSQL data will live in a named Podman volume, conceptually
like `/var/lib/postgresql/data`. Never store durable data in `/tmp`.

### 2.5 Common troubleshooting scenarios

| Symptom | Likely cause | First checks |
|---|---|---|
| "No space left" during image build | `/var/lib/containers` or `/tmp` full | `df -hT`, `du -sh /var/lib/containers /tmp` |
| Service config ignored | Wrong config path or override | `ls -l /etc/<service>`, `systemctl cat <service>` |
| Logs missing | Looking in wrong directory or journald only | `journalctl -u <service>`, `ls /var/log` |
| Container cannot see host file | Wrong bind mount path | `ls -ld /path` and `podman run -v ...` |

### 2.6 Interview questions and answers

**Beginner:** Where are configuration files usually stored on Linux?  
**Answer:** `/etc`.

**Intermediate:** Why is `/proc` special?  
**Answer:** It is a virtual filesystem generated by the kernel. Files like
`/proc/cpuinfo` and `/proc/<pid>/status` expose runtime state, not disk data.

**Advanced:** Why should application data not be stored in `/tmp`?  
**Answer:** `/tmp` may be cleaned on reboot and may be tmpfs (RAM-backed).
Durable data belongs in `/var/lib` or a named volume.

**Scenario:** A service writes logs to `/var/log/app`, but the directory is
missing. What do you check?  
**Answer:** Whether the service unit creates it (`RuntimeDirectory`,
`ExecStartPre`), whether the service user can write there, and journald logs.

---

## 3. Essential terminal commands

### 3.1 Simple explanation

The shell is a command interpreter. You type a command; the shell starts a
process, connects input/output, and returns a prompt.

A command usually has:

```text
command [options] [arguments]
```

Example:

```bash
grep -R "TODO" docs
```

`grep` is the command, `-R` is recursive, and `"TODO" docs` are arguments.

### 3.2 Why it matters in DevOps

Most servers have no graphical interface. CI agents, containers, and cloud VMs
are operated through shells. Automation is built from commands chained into
scripts and pipelines.

A DevOps engineer must be comfortable reading command output, not just running
commands from memory.

### 3.3 Practical commands

Navigation and files:

```bash
pwd
cd /tmp/opencode
mkdir -p forgeops-demo
cd forgeops-demo
touch note.txt
echo "ForgeOps shell practice" > note.txt
cat note.txt
ls -la
```

Reading and filtering:

```bash
head -n 5 /etc/services
tail -n 5 /etc/services
grep -R "Phase" /home/udhayakumar/DevOps-AI-Lab/19-Projects/ForgeOps/docs | head
find /home/udhayakumar/DevOps-AI-Lab/19-Projects/ForgeOps/docs -name '*.md' -type f
awk '{print $1}' note.txt | sort | uniq -c
wc -l note.txt
```

Network and process inspection:

```bash
ss -tulpen
ping -c 3 127.0.0.1
curl -sI https://example.com
ps -ef | head -n 10
```

Caution:

```bash
# Destructive — only in the demo directory, never in the project root
rm /tmp/opencode/forgeops-demo/note.txt
```

### 3.4 Real-world examples

**IT support:** You troubleshoot a network print failure with `ping`,
`ip addr`, and service status. The same reasoning applies to a container that
cannot reach a database.

**DevOps:** A pipeline step runs `npm test` and exits non-zero. The shell exit
code tells Jenkins whether to continue or fail the build.

### 3.5 Common troubleshooting scenarios

| Symptom | Likely cause | First checks |
|---|---|---|
| `command not found` | Tool not installed or PATH wrong | `command -v <tool>`, `echo $PATH` |
| Permission denied | File/directory mode or owner | `ls -l`, `id` |
| `No such file or directory` | Wrong path or missing parent | `pwd`, `ls -la`, `find` |
| Pipeline passes locally but fails in CI | Different shell/env/tool version | Compare `env`, versions, exit codes |

### 3.6 Interview questions and answers

**Beginner:** What does `pwd` do?  
**Answer:** Prints the present working directory.

**Intermediate:** What is the difference between `grep` and `find`?  
**Answer:** `grep` searches file content; `find` searches filesystem paths and
metadata.

**Advanced:** Why is `grep -R` useful but potentially risky in a large tree?  
**Answer:** It scans every file recursively, including generated files. Use
`--exclude-dir=node_modules` or target specific paths to avoid noise.

**Scenario:** A script fails in Jenkins but works in your terminal. What do you
compare first?  
**Answer:** Working directory, environment variables, tool versions, permissions,
and exit codes. Add `set -uo pipefail` and explicit logging to scripts.

---

## 4. Users, groups and permissions

### 4.1 Simple explanation

Linux is multi-user. Each process runs as a user. Each file has an owner user
and an owner group.

Permission bits:

```text
-rwxrw-r--
 |  |  |
 |  |  others: read
 |  group: read/write
 owner: read/write/execute
```

Common octal modes:

| Mode | Meaning |
|---|---|
| `600` | Owner read/write only — good for secrets |
| `644` | Owner write, everyone read — normal files |
| `755` | Owner full, others read/execute — scripts/directories |
| `700` | Owner only — private directories |

Root (UID 0) bypasses normal restrictions. Rootless Podman maps container root
to an unprivileged host user.

### 4.2 Why it matters in DevOps

Your background includes user access management. In DevOps the same principle
applies to:

- SSH keys,
- CI credentials,
- `.env` files,
- container bind mounts,
- database data directories.

A leaked `.env` is an incident. `chmod 600` and `.gitignore` are basic controls.

### 4.3 Practical commands

```bash
id
whoami
groups
getent passwd "$(whoami)"
getent group sudo
ls -ld /home/$USER
stat -c '%a %U %G %n' AGENTS.md .gitignore
umask
sudo -l -n
```

Example for a safe demo file:

```bash
touch /tmp/opencode/forgeops-demo/secret-demo
chmod 600 /tmp/opencode/forgeops-demo/secret-demo
stat -c '%a %n' /tmp/opencode/forgeops-demo/secret-demo
```

### 4.4 Real-world examples

**IT support:** A user cannot edit a shared folder. You add them to the correct
group and verify with `id` and `ls -l`.

**DevOps:** A Jenkins job cannot write to a workspace because the Podman
container runs as UID 1000 but the host directory is owned by root. Fix the
ownership mapping, not by using `chmod 777`.

### 4.5 Common troubleshooting scenarios

| Symptom | Likely cause | First checks |
|---|---|---|
| `Permission denied` writing a file | Owner/mode wrong | `ls -l`, `stat`, `id` |
| Cannot execute a script | Missing execute bit | `chmod +x script.sh` |
| Secret readable by others | Mode too open | `stat -c '%a' .env`, fix to `600` |
| Rootless container cannot write bind mount | UID mapping mismatch | Check host UID and container user |

Avoid `chmod 777`. It destroys access control and can expose credentials.

### 4.6 Interview questions and answers

**Beginner:** What does `drwxr-xr-x` mean?  
**Answer:** Directory; owner has read/write/execute; group and others have
read/execute.

**Intermediate:** What is the difference between `chmod` and `chown`?  
**Answer:** `chmod` changes permissions; `chown` changes owner/group.

**Advanced:** Why are rootless containers safer than running containers as root
on the host?  
**Answer:** Container root is mapped to an unprivileged host UID. A container
breakout does not immediately give root on the host.

**Scenario:** `.env` is committed with mode `644`. What do you do?  
**Answer:** Treat contents as exposed, rotate secrets, change mode to `600`,
ensure `.gitignore` covers it, and scan history with Gitleaks later.

---

## 5. Processes and services

### 5.1 Simple explanation

A process is a running program. It has a PID (process ID), owner, memory, CPU
usage, and open files.

A service is a process managed by `systemd` that can start at boot, restart on
failure, and be controlled with `systemctl`.

PID 1 is `systemd` on modern Ubuntu.

Signals:

| Signal | Meaning |
|---|---|
| `SIGTERM` (15) | Polite stop request |
| `SIGINT` (2) | Interrupt, usually Ctrl+C |
| `SIGKILL` (9) | Force kill; cannot be trapped |

### 5.2 Why it matters in DevOps

Applications are processes. Deployments stop old processes and start new ones.
Graceful shutdown uses `SIGTERM` so in-flight requests finish before exit.

ForgeOps `app/src/server.js` handles `SIGTERM` and `SIGINT` by closing the HTTP
server cleanly.

### 5.3 Practical commands

```bash
ps -ef | head -n 15
ps aux --sort=-%cpu | head -n 10
pgrep -a node
top -b -n 1 | head -n 15
systemctl status ssh --no-pager
systemctl list-units --type=service --state=running | head -n 20
journalctl -u ssh -n 20 --no-pager
```

Graceful signal example:

```bash
# Replace <PID> with a process you own
kill -TERM <PID>
```

Avoid `kill -9` unless the process is unresponsive.

### 5.4 Real-world examples

**IT support:** A printer spooler is stuck. You restart the service and check
event logs. In Linux you would run `systemctl restart cups` and `journalctl -u cups`.

**DevOps:** During a rolling release, Jenkins sends `SIGTERM` to the old API
container. The API drains requests before exiting, preventing 502 errors.

### 5.5 Common troubleshooting scenarios

| Symptom | Likely cause | First checks |
|---|---|---|
| Service failed to start | Bad config, port conflict, permission | `systemctl status`, `journalctl -u` |
| High CPU | Runaway process | `ps aux --sort=-%cpu`, `top` |
| Port already in use | Another process listening | `ss -tulpen` |
| Process ignores stop | Missing signal handler or stuck I/O | Send `SIGTERM`, wait, inspect logs |

### 5.6 Interview questions and answers

**Beginner:** What is a PID?  
**Answer:** A unique process identifier assigned by the kernel.

**Intermediate:** Difference between `SIGTERM` and `SIGKILL`?  
**Answer:** `SIGTERM` can be caught and allows cleanup. `SIGKILL` cannot be
caught and terminates immediately.

**Advanced:** Why does a container need a PID 1-like init process?  
**Answer:** PID 1 reaps orphaned zombie processes and forwards signals. Without
it, containers can accumulate zombies or fail to shut down cleanly.

**Scenario:** A deploy leaves the old API listening on port 3000. What do you do?  
**Answer:** Identify with `ss -tulpen`, confirm the PID, send `SIGTERM`, verify
with `ps`, then re-run health checks.

---

## 6. System monitoring and logs

### 6.1 Simple explanation

Monitoring answers “what is happening now?” Logs answer “what happened exactly?”

- **Metrics** — numeric time series: CPU, RAM, request count, latency.
- **Logs** — timestamped events: startup, errors, requests.
- **Traces** — request flow across services (introduced conceptually later).

Ubuntu uses `systemd-journald` for service logs and `/var/log` for traditional
log files. `rsyslog` may forward logs.

### 6.2 Why it matters in DevOps

You cannot operate what you cannot observe. SRE work depends on SLIs/SLOs,
metrics, logs, and alerts.

ForgeOps uses:

- app `/metrics` → Prometheus,
- Node Exporter → host metrics,
- Grafana → dashboards,
- Pino JSON logs → troubleshooting.

### 6.3 Practical commands

```bash
free -h
uptime
vmstat 1 5
ss -tulpen
journalctl --since "10 min ago" --no-pager
journalctl -u ssh -n 30 --no-pager
journalctl --disk-usage
du -sh /var/log
tail -n 50 /var/log/syslog 2>/dev/null
dmesg | tail -n 20 2>/dev/null
```

Follow a log live:

```bash
journalctl -f
```

### 6.4 Real-world examples

**IT support:** A user reports intermittent outage. You check Event Viewer,
network logs, and timestamps. In SRE you correlate the same window with metrics
and deploy history.

**DevOps:** After a bad release, 5xx rate rises. You check `/version` to confirm
the running image, then logs by `X-Request-Id`.

### 6.5 Common troubleshooting scenarios

| Symptom | Likely cause | First checks |
|---|---|---|
| Disk full due to logs | Missing log rotation | `du -sh /var/log`, `journalctl --disk-usage` |
| No logs for a service | Journald vs file logging mismatch | `journalctl -u <svc>`, app log config |
| Metrics look stale | Scrape target down or wrong interval | Prometheus target page, app `/metrics` |
| Time confusion across systems | Clock drift/timezone | `date`, `timedatectl` |

### 6.6 Interview questions and answers

**Beginner:** What is the difference between a log and a metric?  
**Answer:** A log is an event record; a metric is a numeric measurement over time.

**Intermediate:** Why are structured JSON logs better than plain text?  
**Answer:** They can be parsed, indexed, filtered, and correlated by fields such
as `request_id`.

**Advanced:** What is the value of `X-Request-Id`?  
**Answer:** It correlates one request across logs, metrics, and services during
incident investigation.

**Scenario:** Error rate spikes after a deploy but no errors are logged. What do
you check?  
**Answer:** Log level, log destination, upstream proxy errors, health/version
endpoints, and whether the new build actually replaced the old one.

---

## 7. Git fundamentals

### 7.1 Simple explanation

Git is a distributed version control system. It stores snapshots of your files.
Each commit records:

- a snapshot of the tree,
- author and timestamp,
- message,
- parent commit.

Git has three areas:

```text
Working directory → Staging area (index) → Repository (.git)
```

You edit files, stage chosen changes, then commit them.

### 7.2 Why it matters in DevOps

Git is the source of truth. CI starts from a commit. Rollbacks return to a known
commit. Incident reviews ask “which commit caused this?”

Clean Git history is operational evidence.

### 7.3 Practical commands

Use a throwaway demo directory:

```bash
git --version
mkdir -p /tmp/opencode/git-demo
cd /tmp/opencode/git-demo
git init
git status --short --branch
echo "ForgeOps Git demo" > demo.txt
git add demo.txt
git commit -m "docs: demo commit"
git log --oneline -n 3
git show --stat HEAD
```

Inspect the real repository:

```bash
cd /home/udhayakumar/DevOps-AI-Lab/19-Projects/ForgeOps
git status --short --branch
git log --oneline -n 5
```

### 7.4 Real-world examples

**IT support:** An incident ticket records what changed and who approved it.
Git does the same for code and docs.

**DevOps:** Jenkins checks out commit `abc123`. If the release fails, rollback
deploys the previous tagged commit, not “whatever is on the server”.

### 7.5 Common troubleshooting scenarios

| Symptom | Likely cause | First checks |
|---|---|---|
| `nothing to commit` | Changes not staged or already committed | `git status` |
| File not committed | Not added or ignored | `git status`, `git check-ignore -v <file>` |
| Secrets committed | Secret not ignored before add | Rotate secret; use Gitleaks |
| Detached HEAD | Checked out a tag/commit directly | `git switch -` or create a branch |

### 7.6 Interview questions and answers

**Beginner:** What does `git add` do?  
**Answer:** Stages changes into the index so the next commit includes them.

**Intermediate:** What is the difference between `git diff` and `git diff --cached`?  
**Answer:** `git diff` shows unstaged changes; `git diff --cached` shows staged changes.

**Advanced:** Why does Git use snapshots rather than only diffs?  
**Answer:** Snapshots make checkouts and branching fast; unchanged files are
stored as references, not duplicated.

**Scenario:** You commit a `.env` file. What is the correct response?  
**Answer:** Rotate the secrets immediately, remove from future commits via
`.gitignore`, then decide with approval whether to rewrite history.

---

## 8. Git repositories, commits and branches

### 8.1 Simple explanation

A repository is a directory containing a `.git` database. A commit is an object
with a parent. A branch is a movable pointer to a commit. `HEAD` points to the
current branch.

Merging combines histories. `--no-ff` forces a merge commit even when Git could
fast-forward, preserving a visible milestone boundary.

### 8.2 Why it matters in DevOps

Feature branches isolate work. Protected `main` represents verified state. Tags
mark releases. This enables review, audit, and rollback.

ForgeOps uses:

- `main` — verified milestone baselines,
- `feature/<milestone>` — isolated work,
- merge commits — milestone evidence,
- `vX.Y.Z` tags — future releases.

### 8.3 Practical commands

```bash
git rev-parse HEAD
git cat-file -t HEAD
git cat-file -p HEAD | head -n 12
git branch -vv
git log --graph --oneline --all --decorate -n 10
git switch -c feature/demo-branch
git tag -a v0.0.1 -m "demo tag"
git show v0.0.1 --stat
```

ForgeOps history today:

```text
3348d9e feat(api): scaffold Express service with health and metrics
9641d6c merge: phase 1.2 workflow
d59c370 docs: define git workflow and environment verification
1dea96b merge: phase 1.1 foundation
d4268ef docs: establish ForgeOps foundation and architecture docs
728de63 Initial ForgeOps repository setup
```

### 8.4 Real-world examples

**IT support:** Change records mark when a patch was approved and applied.
Git merge commits mark when a milestone was promoted to `main`.

**DevOps:** A release tag `v1.2.0` points to the exact commit used for a
production image. If it fails, you rebuild from that commit or roll back to
`v1.1.0`.

### 8.5 Common troubleshooting scenarios

| Symptom | Likely cause | First checks |
|---|---|---|
| Merge conflict | Same lines changed in both branches | `git status`, open conflicted files |
| Branch based on old main | Stale local branch | `git switch main`, `git log --oneline` |
| Tag points to wrong commit | Tag created before final commit | `git show <tag>`, recreate with approval |
| Lost commit | Force-push or reset | `git reflog` (recover with approval) |

### 8.6 Interview questions and answers

**Beginner:** What is a branch?  
**Answer:** A lightweight pointer to a commit that moves when you commit.

**Intermediate:** Why use `git merge --no-ff`?  
**Answer:** It preserves a merge commit, making the milestone boundary visible
in history.

**Advanced:** How does Git history support incident response?  
**Answer:** It identifies exact changes, authors, timestamps, and release
points, allowing correlation with metrics and precise rollback.

**Scenario:** Two developers changed the same line. What do you do?  
**Answer:** Inspect both versions, discuss intent, resolve deliberately, run
tests, and commit the resolution with a clear message.

---

## 9. Git vs GitHub vs Gitea

### 9.1 Simple explanation

| Tool | What it is |
|---|---|
| Git | Version control software installed locally |
| GitHub | Cloud-hosted Git service (not used in ForgeOps) |
| Gitea | Lightweight self-hosted Git service (planned Phase 5) |

Git works without any service. GitHub/Gitea add remote repositories, web UI,
access control, issues, and webhooks.

ForgeOps uses Gitea because the project is strictly local/self-hosted.

### 9.2 Why it matters in DevOps

CI needs a place to watch for changes. That is the remote SCM. Understanding
the difference prevents confusion such as “Git is down” when actually the Gitea
container is down.

### 9.3 Practical commands

Current repository state:

```bash
git remote -v
git config --get remote.origin.url || echo "no remote configured"
git config --list --show-origin | head -n 20
```

Future Gitea workflow:

```bash
git clone http://gitea.local/forgeops/task-api.git
git remote -v
git push -u origin feature/task-api
git pull --ff-only
```

No remote is configured yet. Gitea comes in Phase 5.

### 9.4 Real-world examples

**IT support:** A shared network drive is not version control; overwriting a
file loses history. Git preserves every commit.

**DevOps:** A developer pushes to Gitea. A webhook triggers Jenkins. Jenkins
checks out the exact commit and starts the pipeline.

### 9.5 Common troubleshooting scenarios

| Symptom | Likely cause | First checks |
|---|---|---|
| `repository not found` | Wrong URL or permissions | `git remote -v`, Gitea UI |
| Authentication failed | Wrong token/SSH key | `ssh -T git@gitea.local`, credentials |
| Push rejected | Non-fast-forward history | `git log --graph --all`, `git pull --rebase` with care |
| Webhook not triggering | URL/firewall/service down | Gitea webhook delivery log, `curl` test |

### 9.6 Interview questions and answers

**Beginner:** Is GitHub the same as Git?  
**Answer:** No. Git is the tool; GitHub is a hosted service that uses Git.

**Intermediate:** Why choose Gitea over GitHub for this project?  
**Answer:** ForgeOps must be fully self-hosted with no cloud dependency. Gitea
is lightweight enough for the laptop.

**Advanced:** What does a webhook provide that polling does not?  
**Answer:** Event-driven notification. Jenkins reacts immediately to a push
instead of repeatedly checking for changes.

**Scenario:** A push succeeds but Jenkins does not build. What do you inspect?  
**Answer:** Remote branch, webhook delivery status, Jenkins job trigger config,
network reachability, and Jenkins logs.

---

## 10. Rootless Podman fundamentals

### 10.1 Simple explanation

Podman runs OCI containers without a root daemon. In rootless mode, the
container's root user maps to an unprivileged user on the host using user
namespaces.

Key differences from Docker:

| Docker | Rootless Podman |
|---|---|
| Root daemon | No daemon, user process |
| `sudo` often needed | Normal user |
| Container root ≈ host root risk | Container root maps to host UID 1000 |
| Central daemon | Fork/exec model |

Verified environment:

- Podman `3.4.4`
- podman-compose `1.6.0`
- Rootless: `true`

UID/GID mapping usually comes from `/etc/subuid` and `/etc/subgid`.

### 10.2 Why it matters in DevOps

Rootless containers reduce privilege escalation risk. This aligns with DevSecOps
and your existing infrastructure-security experience.

ForgeOps must use Podman, not Docker. We also validate older compose features
before relying on them.

### 10.3 Practical commands

```bash
podman --version
podman-compose --version
podman info --format '{{.Host.Security.Rootless}}'
podman info --format '{{.Host.IDMappings}}'
podman images
podman ps -a
podman stats --no-stream
podman network ls
podman volume ls
```

Example of running a container later (not done during Phase 1):

```bash
podman run --rm hello-world
```

Expected for Phase 1: no ForgeOps containers running, rootless `true`.

### 10.4 Real-world examples

**IT support:** You apply patches without giving every application administrator
root access. Rootless Podman follows the same least-privilege principle.

**DevOps:** CI builds an image as your normal user. If the container is
compromised, the attacker does not get root on the host.

### 10.5 Common troubleshooting scenarios

| Symptom | Likely cause | First checks |
|---|---|---|
| Container cannot write bind mount | Host UID/GID mapping mismatch | `podman unshare id`, `ls -ld <path>` |
| Cannot bind port 80/443 | Rootless users cannot bind <1024 by default | Use 8080/3000 or adjust sysctl with approval |
| Image pull fails | Registry/auth/network issue | `podman pull`, check connectivity |
| `podman-compose` feature unsupported | Old compose version 1.6.0 | Test feature in isolation |
| Container starts then exits | Bad command or missing config | `podman logs <container>`, `podman ps -a` |

### 10.6 Interview questions and answers

**Beginner:** What does rootless Podman mean?  
**Answer:** Containers run as a normal user; container root maps to an
unprivileged host user.

**Intermediate:** Why is there no Podman daemon?  
**Answer:** Podman forks container processes directly instead of talking to a
central root service.

**Advanced:** What is the most common rootless volume problem?  
**Answer:** UID mapping. A file owned by host UID 1000 may appear as a different
user inside the container unless mappings are handled.

**Scenario:** Your API container cannot write to a mounted log directory. How do
you diagnose it?  
**Answer:** Check `podman unshare id`, host ownership, container user, and use a
named volume or correct UID mapping instead of `chmod 777`.

---

## Phase 1 completion checklist

- [x] Repository foundation documented
- [x] Architecture and environment baseline documented
- [x] Git workflow and verification script created
- [x] Phase 1.1 and 1.2 merged to `main`
- [x] All 10 Linux/Git topics documented here
- [ ] README phase tracker updated to Completed
- [ ] This milestone committed after approval

Next: Phase 2 — Node.js application development.
