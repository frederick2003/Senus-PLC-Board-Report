#!/usr/bin/env bash
# Controller entrypoint (spec 002 design §3): run exactly the pinned plugins on every start.
#
# The jenkins_home volume persists $JENKINS_HOME/plugins. The image's own startup copies a
# reference plugin into it only when the reference copy is newer, so a plugin that is newer than
# its pin, or one removed from plugins.txt, would otherwise survive a rebuild (AC-1, AC-3).
# Clearing the plugins directory first makes the image's copy step reinstall exactly the
# versions baked in from plugins.txt. Build history and other state in jenkins_home are kept.
set -euo pipefail

# The github-app credential in casc.yaml needs the App ID (T4). Checked here rather than in
# docker-compose.yml, where a required variable would also break `down`, `logs` and `ps`.
if [[ ! "${GITHUB_APP_ID:-}" =~ ^[0-9]+$ ]]; then
    echo "==> [controller] GITHUB_APP_ID is empty or not numeric. Set it in ci/jenkins/.env:" >&2
    echo "    see docs/runbooks/jenkins-github-app.md steps 4 and 7." >&2
    exit 1
fi

plugins_dir="${JENKINS_HOME:?JENKINS_HOME is not set}/plugins"
if [[ -d "${plugins_dir}" ]]; then
    echo "==> [controller] resetting ${plugins_dir} to the pinned plugin set"
    find "${plugins_dir}" -mindepth 1 -delete
fi

exec /usr/bin/tini -- /usr/local/bin/jenkins.sh "$@"
