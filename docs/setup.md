# ForgeOps Setup and Environment Baseline

This document records the verified local environment and the commands used to
inspect it. No software is installed by this document.

## 1. Host platform

Verified:

- OS: Ubuntu 22.04.5 LTS
- Kernel: Linux 6.8.0-149-generic (x86_64)
- CPU: Intel Core i5-5300U, 2 cores / 4 threads
- RAM: 16 GiB total
- Disk: 94 GiB root filesystem, 77 GiB free at baseline

## 2. Installed software (verified)

| Software | Version |
|---|---|
| Git | 2.34.1 |
| Java OpenJDK | 17.0.21.1 |
| Podman | 3.4.4 |
| Podman Compose | 1.6.0 |
| Python | 3.10.12 |
| Node.js | v22.24.0 |
| npm | 10.9.9 |
| OpenCode | 2.6.4 |

## 3. Not installed (verified at baseline)

- Ansible
- Terraform
- kubectl
- k3s
- Jenkins
- Gitea
- Trivy
- Gitleaks

These tools are introduced only in later phases and only after approval.

## 4. Baseline resource snapshot

At the time of the baseline check:

- Memory: ~4.0 GiB used, ~10 GiB available
- Swap: 16 GiB available, unused
- Root filesystem: 12 GiB used of 94 GiB

## 5. Verification commands

Use these to inspect the environment.

### Git branch and history

```bash
git status --short --branch
git log --oneline -n 5
```

Expected: current milestone feature branch, clean tree, initial commit present.

### Software versions

```bash
git --version
java -version
podman --version
podman-compose --version
python3 --version
node --version
npm --version
opencode --version
```

Expected: versions listed in section 2.

### Host resources

```bash
free -h
uptime
lscpu | grep -E 'Model name|CPU\(s\)|Thread|Core|Socket'
df -h /
```

Expected: 2 cores / 4 threads, 16 GiB RAM, adequate free disk.

### Listening ports

```bash
ss -tulpen
```

Expected: only current local services. We will record port allocations before
starting ForgeOps services.

### Podman resource usage (when containers are running)

```bash
podman stats --no-stream
```

Expected: no ForgeOps containers during Phase 1; later this shows CPU/RAM per
container.

## 6. Rootless Podman check

Podman should be used as the current user without `sudo`.

```bash
podman info --format '{{.Host.Security.Rootless}}'
```

Expected: `true`.

If this returns an error or `false`, stop and troubleshoot before container work.

## 7. Rules for environment changes

- No software installation without explicit approval.
- No system configuration changes without explicit approval.
- No privileged commands without explicit approval.
- Record new tool versions here when introduced.

## 8. Automated baseline verification

The manual commands above are kept for learning. For a repeatable read-only
check, run:

```bash
./scripts/verify-environment.sh
```

The script:

- reports the current Git state,
- reports installed and missing tools,
- captures CPU, memory, disk, ports, and rootless Podman status,
- does not install software,
- does not start services,
- does not write files.

Expected baseline highlights:

- Rootless: `true`
- Later-phase tools reported as `not installed`
- No ForgeOps containers running during Phase 1
- Clean Git working tree after each committed milestone
