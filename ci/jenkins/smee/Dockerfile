# Webhook relay for spec 002 (design §3, ADR-0002 §5): smee-client forwards GitHub deliveries
# from the smee.io channel to the controller's /github-webhook/. Requests are relayed unchanged,
# headers included, so X-Hub-Signature-256 reaches Jenkins intact (AC-7).
# There is no maintained official image, so this builds one. Every version is exact (NFR-2):
# the base by tag and digest, smee-client and its dependencies by package-lock.json.
FROM node:22.23.5-alpine@sha256:1314fb30ec37592d5845e5a160d522c0e680972aa534549940b8d73bde88481a

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev --ignore-scripts --no-audit --no-fund && npm cache clean --force
COPY --chmod=0755 entrypoint.sh /usr/local/bin/smee-entrypoint.sh
COPY relay.mjs ./

# The image's unprivileged `node` user (uid 1000); the relay needs no privileges.
USER node

# SMEE_URL comes from ci/jenkins/.env (git-ignored: the channel URL is treated as a secret,
# ADR-0002 accepted risk). The entrypoint relays to the controller on the compose network.
ENTRYPOINT ["/usr/local/bin/smee-entrypoint.sh"]
