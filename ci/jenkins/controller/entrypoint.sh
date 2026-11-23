#!/usr/bin/env bash
# Controller entrypoint (spec 002 design §3): run exactly the pinned plugins on every start.
#
# The jenkins_home volume persists $JENKINS_HOME/plugins. The image's own startup copies a
# reference plugin into it only when the reference copy is newer, so a plugin that is newer than
# its pin, or one removed from plugins.txt, would otherwise survive a rebuild (AC-1, AC-3).
# Clearing the plugins directory first makes the image's copy step reinstall exactly the
# versions baked in from plugins.txt. Build history and other state in jenkins_home are kept.
set -euo pipefail

plugins_dir="${JENKINS_HOME:?JENKINS_HOME is not set}/plugins"
if [[ -d "${plugins_dir}" ]]; then
    echo "==> [controller] resetting ${plugins_dir} to the pinned plugin set"
    find "${plugins_dir}" -mindepth 1 -delete
fi

exec /usr/bin/tini -- /usr/local/bin/jenkins.sh "$@"
