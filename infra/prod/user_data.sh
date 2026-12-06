#!/bin/bash
# First-boot setup for the Senus prod host (spec 003 Design §2). Runs once, as root, via cloud-init.
# Amazon Linux 2023 ships the SSM agent and the AWS CLI v2; this adds swap, Docker and Compose.
set -euxo pipefail

# Persistent 2 GB swap file: headroom for t3.small's 2 GB of RAM.
if [ ! -f /swapfile ]; then
  dd if=/dev/zero of=/swapfile bs=1M count=2048
  chmod 600 /swapfile
  mkswap /swapfile
fi
swapon --show=NAME --noheadings | grep -qx /swapfile || swapon /swapfile
grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap defaults 0 0' >> /etc/fstab

# Docker and the AWS CLI v2 from the AL2023 repositories.
dnf install -y docker awscli-2
systemctl enable --now docker

# Docker Compose v2 plugin (not packaged for AL2023): a pinned release, checksum-verified.
COMPOSE_VERSION=v2.32.4
PLUGIN_DIR=/usr/local/lib/docker/cli-plugins
mkdir -p "$PLUGIN_DIR"
cd "$PLUGIN_DIR"
curl -fsSLo docker-compose-linux-x86_64 \
  "https://github.com/docker/compose/releases/download/${COMPOSE_VERSION}/docker-compose-linux-x86_64"
curl -fsSLo docker-compose-linux-x86_64.sha256 \
  "https://github.com/docker/compose/releases/download/${COMPOSE_VERSION}/docker-compose-linux-x86_64.sha256"
sha256sum -c docker-compose-linux-x86_64.sha256
mv docker-compose-linux-x86_64 docker-compose
rm docker-compose-linux-x86_64.sha256
chmod 0755 docker-compose
docker compose version

# Release files and the 0600 env file live here (spec 003 Design §4). Root only.
install -d -m 0700 /opt/senus
