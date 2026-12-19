# Phase 7 — Ansible Configuration Automation

## Concept

Ansible automates repeatable tasks without installing an agent on managed
hosts. A playbook declares the desired state, and an inventory says which hosts
to apply it to. Ansible is idempotent: running the same playbook twice should
leave the same result.

## Architecture

```text
scripts/run-ansible.sh
  → Ansible control container (Ubuntu 22.04 + ansible-core)
  → rootless Podman socket + shared repository path
  → playbooks: deploy.yml / verify.yml / stop.yml
```

| File | Purpose |
|---|---|
| `automation/ansible/Containerfile` | Control node image; no host install needed |
| `automation/ansible/inventory/hosts.ini` | Single local host with `ansible_connection=local` |
| `automation/ansible/playbooks/deploy.yml` | Ensures directories and starts the stack |
| `automation/ansible/playbooks/verify.yml` | HTTP assertions against `/ready`, `/health`, `/tasks` |
| `automation/ansible/playbooks/stop.yml` | Stops the stack, keeps the data volume |
| `scripts/run-ansible.sh` | Builds the image if needed and runs a playbook |

## Implementation details

Ansible runs in a container because the host has no Ansible installation and
this project avoids changing the host. The control container needs:

- the repository mounted at the **same absolute path** on host and container,
  because the remote Podman service resolves volume paths on the host;
- the rootless Podman socket mounted, with a PATH wrapper that adds `--remote`
  for Podman 3.4;
- `--network host`, so `127.0.0.1:8080` reaches the Nginx container.

## Practical commands

```bash
./scripts/run-ansible.sh automation/ansible/playbooks/deploy.yml
./scripts/run-ansible.sh automation/ansible/playbooks/verify.yml
./scripts/run-ansible.sh automation/ansible/playbooks/stop.yml
```

## Testing performed

- `verify.yml`: 5 tasks OK, all assertions passed, task list returned as JSON
- `deploy.yml`: ran successfully against an already-running stack; compose
  start was reported as `ok` (no redundant restart)
- `stop.yml`: containers stopped cleanly with no runtime ports left listening
- Host Ansible was not installed; all automation ran from the container

## Troubleshooting

| Symptom | Likely cause | Diagnosis |
|---|---|---|
| Connection refused to `127.0.0.1:8080` | Control container not on host network | Add `--network host` to `podman run` |
| Podman tries to pull images locally | Client not in remote mode | Check the `podman` PATH wrapper |
| `podman-compose: command not found` | Package missing in control image | Rebuild the Ansible image |
| Directory task always `changed` | Host/container view of mode differs | Harmless in local dev; verify with `podman ps` |

## Interview preparation

**Beginner:** What is idempotency in Ansible?  
**Answer:** Re-running a playbook does not change the outcome once the desired
state is reached.

**Intermediate:** Why use `ansible_connection=local` here?  
**Answer:** The target is the same machine that runs the control node; no SSH
daemon is needed for a local lab.

**Advanced:** Why mount the repository at the same path on both sides?  
**Answer:** The Podman API service runs on the host, so it resolves bind mount
sources from the host filesystem, not from inside the Ansible container.

**Scenario:** A playbook reports success but the endpoint still fails. What do
you check?  
**Answer:** Network namespace of the control container, actual container
health, and whether the assertion used the correct port and path.
