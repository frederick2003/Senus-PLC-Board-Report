#!/usr/bin/env bash
# Creates the local Jenkins secrets (spec 002 design §2, AC-5) in the git-ignored
# ci/jenkins/secrets/ folder. Existing files are never overwritten, so it is safe to re-run.
# T1 creates the admin password; T2 adds the agent SSH key pair. The GitHub App key and the
# webhook secret are added by hand from docs/runbooks/jenkins-github-app.md (T3).
set -euo pipefail

secrets_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/secrets"
mkdir -p "${secrets_dir}"

admin_password_file="${secrets_dir}/admin-password"
if [[ -f "${admin_password_file}" ]]; then
    echo "==> [init-secrets] admin-password exists, leaving it unchanged"
else
    # 32 random URL-safe characters; written without a trailing newline.
    head -c 48 /dev/urandom | base64 | tr -d '\n/+=' | head -c 32 > "${admin_password_file}"
    chmod 600 "${admin_password_file}"
    echo "==> [init-secrets] created admin-password (user: admin)"
fi

echo "==> [init-secrets] done: ${secrets_dir}"
