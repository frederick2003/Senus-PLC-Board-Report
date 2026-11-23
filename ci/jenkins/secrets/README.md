# Local Jenkins secrets

Everything in this folder except this README is git-ignored, and must never be committed (spec 002 AC-5, NFR-1). Docker compose mounts the files into the controller at `/run/secrets/<name>`, and `casc.yaml` refers to them as `${name}`.

| File | Created by | Used for |
| --- | --- | --- |
| `admin-password` | `bash ci/jenkins/init-secrets.sh` | Password for the `admin` user |
| `agent-ssh-key`, `agent-ssh-key.pub` | `init-secrets.sh` (T2) | Controller → agent SSH connection |
| `github-app-key.pem` | `docs/runbooks/jenkins-github-app.md` (T3) | GitHub App private key (PKCS#8) |
| `webhook-secret` | the same runbook (T3) | Checking GitHub webhook signatures |

To read the admin password:

- **Docker Desktop (Windows, macOS), or Linux as uid 1000:** `cat ci/jenkins/secrets/admin-password`
- **Native Linux as any other user:** `sudo cat ci/jenkins/secrets/admin-password`. On native Linux, `init-secrets.sh` gives the secret files to uid 1000 (the Jenkins container user) with mode 0600, so the container can read them and other users can't, which includes your own login.
