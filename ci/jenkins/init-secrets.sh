#!/usr/bin/env bash
# Creates the local Jenkins secrets (spec 002 design §2, AC-5) in the git-ignored
# ci/jenkins/secrets/ folder. Existing files are never overwritten, so it is safe to re-run.
# It creates the admin password (T1), the agent SSH key pair (T2) and the webhook secret (T3).
# Only the GitHub App's private key is added by hand, from docs/runbooks/jenkins-github-app.md.
set -euo pipefail

# Every file and directory this script creates is private to its owner from the moment it
# exists, so there is no window in which another local user could open a 0644 secret before a
# chmod (CWE-377).
umask 077

# The Jenkins container runs as uid 1000 (jenkins/jenkins image). Compose file-based secrets
# are bind mounts that keep host ownership and mode, so on a native Linux host (spec 003's EC2)
# a 0600 file owned by another uid would be unreadable inside the container. There, the file is
# handed to uid 1000 and stays 0600, so only that uid (and root) can read it. Docker Desktop on
# Windows and macOS shares files without host ownership, so nothing is needed there.
readonly CONTAINER_UID=1000

own_for_container() {
    local file="$1"
    [[ "$(uname -s)" == "Linux" ]] || return 0
    [[ "$(stat -c %u "${file}")" == "${CONTAINER_UID}" ]] && return 0
    if [[ "$(id -u)" == "0" ]]; then
        chown "${CONTAINER_UID}:${CONTAINER_UID}" "${file}"
    else
        echo "==> [init-secrets] Linux host: giving ${file##*/} to uid ${CONTAINER_UID} (needs sudo)"
        sudo chown "${CONTAINER_UID}:${CONTAINER_UID}" "${file}"
    fi
}

secrets_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/secrets"
mkdir -p "${secrets_dir}"

admin_password_file="${secrets_dir}/admin-password"
if [[ -f "${admin_password_file}" ]]; then
    echo "==> [init-secrets] admin-password exists, leaving it unchanged"
else
    # 32 random URL-safe characters, written without a trailing newline. umask 077 makes the
    # file 0600 as it is created; the chmod only guards against a pre-existing looser umask.
    head -c 48 /dev/urandom | base64 | tr -d '\n/+=' | head -c 32 > "${admin_password_file}"
    chmod 600 "${admin_password_file}"
    echo "==> [init-secrets] created admin-password (user: admin)"
fi
own_for_container "${admin_password_file}"

# SSH key pair the controller uses to start the agent (design §3, T2). The private key becomes
# the JCasC credential `agent-ssh`; the public key is authorised on the agent at start-up.
agent_key_file="${secrets_dir}/agent-ssh-key"
agent_pub_file="${agent_key_file}.pub"
# A pair counts as complete only if the public key is non-empty: an empty .pub (left by an
# older version of this script) is treated as missing and rebuilt.
if [[ -f "${agent_key_file}" && -s "${agent_pub_file}" ]]; then
    echo "==> [init-secrets] agent-ssh-key pair exists, leaving it unchanged"
elif [[ -f "${agent_key_file}" ]]; then
    # ssh-keygen writes the private key before the public one, so an interrupted first run can
    # leave only the private key. Re-derive the public key from it instead of skipping, or
    # compose could never supply the agent's required `agent-ssh-key.pub` secret.
    # On native Linux the private key may already belong to uid 1000 (own_for_container), so
    # reading it can need sudo.
    # Derive into a temporary file in the same directory and move it into place only on
    # success, so a failed or cancelled attempt (e.g. a declined sudo prompt) leaves no .pub
    # behind and the next run retries.
    pub_tmp="$(mktemp "${secrets_dir}/.agent-ssh-key.pub.XXXXXX")"
    trap 'rm -f "${pub_tmp}"' EXIT
    if [[ -r "${agent_key_file}" ]]; then
        derive=(ssh-keygen -y -f "${agent_key_file}")
    else
        echo "==> [init-secrets] reading agent-ssh-key needs sudo to rebuild the public key"
        derive=(sudo ssh-keygen -y -f "${agent_key_file}")
    fi
    if ! "${derive[@]}" > "${pub_tmp}" || [[ ! -s "${pub_tmp}" ]]; then
        echo "==> [init-secrets] could not rebuild agent-ssh-key.pub; nothing changed, re-run to retry" >&2
        exit 1
    fi
    mv -f "${pub_tmp}" "${agent_pub_file}"
    trap - EXIT
    echo "==> [init-secrets] agent-ssh-key.pub was missing: rebuilt it from agent-ssh-key"
else
    # A fresh pair. Any orphaned public key without its private key is replaced.
    rm -f "${agent_pub_file}"
    ssh-keygen -q -t ed25519 -N "" -C "senus-ci-controller" -f "${agent_key_file}"
    echo "==> [init-secrets] created agent-ssh-key and agent-ssh-key.pub (ed25519)"
fi
own_for_container "${agent_key_file}"
own_for_container "${agent_pub_file}"

# Webhook secret (T3): GitHub signs every delivery with it (X-Hub-Signature-256) and Jenkins
# drops any delivery that doesn't match (AC-7). It is generated here and pasted into the GitHub
# App's settings (docs/runbooks/jenkins-github-app.md), not the other way round.
webhook_secret_file="${secrets_dir}/webhook-secret"
if [[ -s "${webhook_secret_file}" ]]; then
    echo "==> [init-secrets] webhook-secret exists, leaving it unchanged"
else
    # 64 hex characters (256 bits), no trailing newline. Written to a temporary file and moved
    # into place only when complete, so an interrupted run never leaves a short secret.
    secret_tmp="$(mktemp "${secrets_dir}/.webhook-secret.XXXXXX")"
    trap 'rm -f "${secret_tmp}"' EXIT
    head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n' > "${secret_tmp}"
    if [[ "$(wc -c < "${secret_tmp}")" -ne 64 ]]; then
        echo "==> [init-secrets] could not generate webhook-secret; nothing changed, re-run to retry" >&2
        exit 1
    fi
    chmod 600 "${secret_tmp}"
    mv -f "${secret_tmp}" "${webhook_secret_file}"
    trap - EXIT
    echo "==> [init-secrets] created webhook-secret (paste it into the GitHub App, runbook step 3)"
fi
own_for_container "${webhook_secret_file}"

echo "==> [init-secrets] done: ${secrets_dir}"
if [[ "$(uname -s)" == "Linux" && "$(id -u)" != "${CONTAINER_UID}" ]]; then
    echo "==> [init-secrets] read the admin password with: sudo cat ${admin_password_file}"
else
    echo "==> [init-secrets] read the admin password with: cat ${admin_password_file}"
fi
