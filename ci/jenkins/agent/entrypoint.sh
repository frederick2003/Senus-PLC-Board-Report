#!/usr/bin/env bash
# Agent entrypoint (spec 002 design §3): give the jenkins user access to the mounted Docker
# socket, record the socket's group ID for stage containers, then start the image's sshd.
# Runs as root (the base image's sshd needs it); builds run as jenkins (uid 1000).
set -euo pipefail

socket=/var/run/docker.sock
work_dir="${AGENT_WORKDIR:-/home/jenkins/agent}"

if [[ ! -S "${socket}" ]]; then
    echo "==> [agent] ${socket} is not mounted; builds that use Docker will fail" >&2
else
    gid="$(stat -c %g "${socket}")"
    # Reuse whatever group already has this ID (on Docker Desktop it is often 0, root);
    # otherwise create one. Then add jenkins to it.
    group="$(getent group "${gid}" | cut -d: -f1 || true)"
    if [[ -z "${group}" ]]; then
        group=docker-host
        groupadd --gid "${gid}" "${group}"
    fi
    usermod -aG "${group}" jenkins
    echo "==> [agent] jenkins added to group ${group} (gid ${gid}) for ${socket}"

    # The pipeline passes this to stage containers as `--group-add` (design §6.1), so they can
    # use the socket too.
    mkdir -p "${work_dir}"
    printf '%s\n' "${gid}" > "${work_dir}/docker-gid"
    chown -R jenkins:jenkins "${work_dir}"
fi

# The controller's public key arrives as a Docker secret; the base image's setup-sshd reads it
# from JENKINS_AGENT_SSH_PUBKEY and authorises it for the jenkins user.
pubkey_file=/run/secrets/agent-ssh-key.pub
if [[ -z "${JENKINS_AGENT_SSH_PUBKEY:-}" && -r "${pubkey_file}" ]]; then
    JENKINS_AGENT_SSH_PUBKEY="$(cat "${pubkey_file}")"
    export JENKINS_AGENT_SSH_PUBKEY
fi
if [[ -z "${JENKINS_AGENT_SSH_PUBKEY:-}" ]]; then
    echo "==> [agent] no controller public key (run ci/jenkins/init-secrets.sh)" >&2
    exit 1
fi

exec setup-sshd "$@"
