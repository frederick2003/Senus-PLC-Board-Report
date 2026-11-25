# Runbook: the GitHub App and webhook relay for local Jenkins

This runbook connects the local Jenkins (spec 002, ADR-0002) to GitHub. It covers AC-6: it creates a GitHub App that Jenkins uses to read the repo and report the `Jenkins` check, and a smee.io channel that relays GitHub's webhooks to Jenkins on `127.0.0.1`.

- **Who:** the founder. The App belongs to the repo owner's account, so this is done in the browser by hand.
- **When:** once per Jenkins host. Spec 003 (EC2) only changes the webhook URL (step 8).
- **Time:** about 15 minutes.
- **Needs:** Git Bash (it includes `openssl`), Docker Desktop, and the Jenkins stack from `ci/jenkins/`.

Nothing created here is ever committed. The secret files go in `ci/jenkins/secrets/` and the IDs in `ci/jenkins/.env`, and both are git-ignored (AC-5, `ci/jenkins/secrets/README.md`). Never paste the private key, the webhook secret or the smee URL into an issue, a PR or a chat.

Run the commands from the repo root in Git Bash.

## 1. Create the smee channel

1. Open <https://smee.io/new>. It redirects to a new channel, `https://smee.io/<random>`. Copy that URL.
2. Create the local env file, and set the URL in it:

   ```bash
   cp -n ci/jenkins/.env.example ci/jenkins/.env
   ```

   Edit `ci/jenkins/.env` and set `SMEE_URL=https://smee.io/<random>`.

The smee URL is treated as a secret. Anyone who has it can read the webhook payloads, which hold repo metadata but no code (ADR-0002, accepted risk). If it leaks, make a new channel and repeat steps 1 and 8.

## 2. Create the webhook secret

```bash
bash ci/jenkins/init-secrets.sh
```

`init-secrets.sh` creates `ci/jenkins/secrets/webhook-secret` (64 hex characters) if it doesn't exist, and leaves existing secrets unchanged.

Don't start the Jenkins stack yet. Since T4, Jenkins needs the App's ID and private key to start: compose refuses to start without the key file, and the controller exits with a message naming this runbook while `GITHUB_APP_ID` is empty. The stack starts in step 7. The ping GitHub sends when the App is created reaches the smee channel while no relay is listening, and smee.io doesn't replay it later, so step 7 redelivers it.

## 3. Create the GitHub App

Open GitHub → your avatar → **Settings** → **Developer settings** → **GitHub Apps** → **New GitHub App**, and fill in only the fields below. Leave everything else at its default.

| Field | Value |
| --- | --- |
| GitHub App name | `senus-ci-<your-github-username>` (names are global, so it must be unique) |
| Homepage URL | `https://github.com/frederick2003/Senus-PLC-Board-Report` |
| Callback URL, Setup URL, Device flow | leave empty or off. Jenkins never signs users in through the App |
| Webhook → Active | ticked |
| Webhook URL | the smee URL from step 1 |
| Webhook secret | the contents of `ci/jenkins/secrets/webhook-secret` |
| SSL verification | Enable (the default) |

To copy the webhook secret without printing it, run `clip < ci/jenkins/secrets/webhook-secret` in Git Bash, then paste it into the field.

**Repository permissions:** set exactly these four, and leave every other permission at *No access*.

| Permission | Access | Why |
| --- | --- | --- |
| Checks | Read and write | Report the `Jenkins` check run on each commit (AC-8) |
| Contents | Read-only | Clone the repo and discover branches |
| Metadata | Read-only | Mandatory for every App; GitHub sets it automatically |
| Pull requests | Read-only | Discover PRs and build their heads |

There is no **Commit statuses** permission: builds report through the Checks API only (spec 002 decision 7). Grant no organisation or account permissions.

**Subscribe to events:** tick **Push** and **Pull request**, and nothing else. They only appear once Contents and Pull requests are set above.

**Where can this GitHub App be installed?** Choose **Only on this account**.

Click **Create GitHub App**.

## 4. Record the App ID

On the App's **General** page, copy the numeric **App ID** (not the Client ID) into `ci/jenkins/.env`:

```bash
GITHUB_APP_ID=<numeric id>
```

The App ID isn't a secret. `casc.yaml` uses it from T4.

## 5. Generate the private key and convert it to PKCS#8

1. Open the App's settings (<https://github.com/settings/apps> → **Edit** next to the App), then the **Credentials** page in the left sidebar. Under **Key pairs**, click **Generate a private key**. The browser downloads `senus-ci-….private-key.pem`. GitHub issues it in PKCS#1 format (its first line names an *RSA* private key), and Jenkins needs PKCS#8 (spec 002 design §11).
2. Convert it straight into the secrets folder. The download's name ends in `.private-key.pem`. If you type it out instead of using the `*` below, keep the `.pem`:

   ```bash
   ( umask 077; openssl pkcs8 -topk8 -nocrypt \
       -in ~/Downloads/senus-ci-*.private-key.pem \
       -out ci/jenkins/secrets/github-app-key.pem )
   ```

3. Check it. This prints only the header line and a validity result, never the key:

   ```bash
   head -1 ci/jenkins/secrets/github-app-key.pem   # PKCS#8: the header names a plain PRIVATE KEY, without RSA
   openssl pkey -in ci/jenkins/secrets/github-app-key.pem -noout && echo "key OK"
   ```

4. Delete the PKCS#1 download, and empty the Recycle Bin if it went there:

   ```bash
   rm ~/Downloads/senus-ci-*.private-key.pem
   ```

On a **native Linux** host (spec 003's EC2), also give the file to the Jenkins container user, as `init-secrets.sh` does for the other secrets: `sudo chown 1000:1000 ci/jenkins/secrets/github-app-key.pem && sudo chmod 600 ci/jenkins/secrets/github-app-key.pem`. Docker Desktop needs neither.

> **Where the key is.** Private keys are on the App's **Credentials** page, under **Key pairs**, not on the **General** page. Older GitHub docs and the banner shown right after creating the App suggest otherwise. GitHub shows a key only once, as the download; if it is lost, generate another on the Credentials page and delete the old one there.

If the key is ever exposed, generate a new one under **Credentials → Key pairs**, delete the old one there, and repeat this step.

## 6. Install the App on this repository only

1. In the App's settings, open **Install App** and click **Install** next to your account.
2. Choose **Only select repositories**, and select **`Senus-PLC-Board-Report`** only. Never choose *All repositories*.
3. Click **Install**.

## 7. Start Jenkins and check it worked

Start the stack now that the App, its ID and its key exist:

```bash
docker compose -f ci/jenkins/docker-compose.yml up -d --build --wait
docker compose -f ci/jenkins/docker-compose.yml logs smee
```

- The smee log must show `Connected to https://smee.io/<redacted>` and `Forwarding https://smee.io/<redacted> to http://controller:8080/github-webhook/?`. The relay never logs the channel URL itself; check it against `.env` if in doubt. If it says `relay idle`, `SMEE_URL` isn't set: fix `.env` and run `docker compose -f ci/jenkins/docker-compose.yml up -d smee` again.
- Then, in the App's settings → **Advanced** → **Recent deliveries**, open the `ping` and click **Redeliver**, so it passes through the relay to Jenkins.

Then check:

1. **Installation scope.** GitHub → **Settings** → **Applications** → **Installed GitHub Apps** → the App → **Configure**. *Repository access* shows **Only select repositories**, with exactly one: `Senus-PLC-Board-Report`.
2. **Permissions.** The same page lists read access to metadata, contents and pull requests, and read and write access to checks. Nothing else.
3. **Delivery.** In **Recent deliveries**, the redelivered `ping` has a green tick and a response of **200**.
4. **Relay.** `docker compose -f ci/jenkins/docker-compose.yml logs smee` shows `POST http://controller:8080/github-webhook/ - 200`.
5. **Job.** Sign in at http://127.0.0.1:8080 as `admin`. The job **Senus PLC Board Report** exists, and its **Scan Repository Log** ends with `Finished: SUCCESS`, listing the branches that have a `Jenkinsfile`.
6. **Secrets stay local.** `git status --ignored ci/jenkins` lists `ci/jenkins/.env` and the files in `ci/jenkins/secrets/` as ignored, and nothing there as untracked.

Jenkins checks every delivery against the webhook secret and rejects one that doesn't match with a 400. GitHub's *Recent deliveries* only shows smee.io's response, which is always 200, so look at the smee log: if check 4 shows `- 400` instead of `- 200`, the App's webhook secret doesn't match `ci/jenkins/secrets/webhook-secret`.

## 8. Later changes

- **New smee channel:** update `SMEE_URL` in `.env`, run `docker compose -f ci/jenkins/docker-compose.yml up -d smee`, then change the App's **Webhook URL** (General page) to match.
- **Adding, removing or renaming a Jenkins job** (`ci/jenkins/controller/jobs/`): run `docker compose -f ci/jenkins/docker-compose.yml down -v`, then `docker compose -f ci/jenkins/docker-compose.yml up -d --build --wait`. job-dsl never deletes a removed job, and a job added to an existing `jenkins_home` is dropped at start-up (spec 002 design §4). `down -v` also deletes build history.
- **New webhook secret:** delete `ci/jenkins/secrets/webhook-secret`, rerun `init-secrets.sh`, paste the new value into the App's **Webhook secret**, and restart the controller.
- **Moving to EC2 (spec 003):** the App stays the same. Its Webhook URL changes to the EC2 endpoint, and the relay is removed.
