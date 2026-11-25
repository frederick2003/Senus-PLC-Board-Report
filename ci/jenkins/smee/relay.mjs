// Starts smee-client the same way its CLI does (bin/smee.js: new Client({ source, target,
// queryForwarding }).start()), but with a logger that never prints the channel URL.
// The stock client logs "Connected to <url>" and "Forwarding <url> to …", and the channel URL
// is treated as a secret: anyone holding it can read the deliveries (ADR-0002, CWE-532).
// entrypoint.sh has already checked that SMEE_URL is set and is an https://smee.io/ URL.
import Client from "smee-client";

const source = process.env.SMEE_URL;
const target = process.env.SMEE_TARGET;

const REDACTED = "https://smee.io/<redacted>";
// Any smee channel URL, not only SMEE_URL itself, so a normalised or re-encoded copy of it in an
// error message is caught too.
const CHANNEL = /https?:\/\/smee\.io\/[^\s"'<>)]*/gi;

const redact = (value) => {
  if (value instanceof Error) {
    const text = value.stack ?? `${value.name}: ${value.message}`;
    return text.replace(CHANNEL, REDACTED);
  }
  if (typeof value === "string") {
    return value.replace(CHANNEL, REDACTED);
  }
  try {
    return JSON.stringify(value).replace(CHANNEL, REDACTED);
  } catch {
    return "[unloggable value]";
  }
};

const write =
  (stream) =>
  (...args) =>
    stream.write(`${args.map(redact).join(" ")}\n`);

const logger = {
  info: write(process.stdout),
  warn: write(process.stderr),
  error: write(process.stderr),
  debug: write(process.stdout),
};

new Client({ source, target, logger, queryForwarding: true }).start();
