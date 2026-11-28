# Deploying PaperTrail (hosted)

PLAN.md section 11 says what changes when PaperTrail is on the public internet. This is the how-to. Owner: P1.

Tested: the production `deploy/Caddyfile` in front of the production frontend build and a `DEPLOY_ENV=hosted` backend (one worker, proxy headers). Passwords, the login rate limit (a forged `X-Forwarded-For` is ignored), a scan with a photo from the phone page, alerts, legal holds, safe photo serving, and "redeploy then verify" all pass. A real VM, DNS and certificate need a server you own: steps below.

## What runs where

| Host | Runs | Compose file |
|---|---|---|
| Main VM (at least 4 GB RAM, 2 vCPU) | Postgres, backend (1 worker, scheduler inside), Caddy with the built frontend, nightly backup | `docker-compose.prod.yml` |
| A **different** small host | Witness (own disk) behind its own Caddy | `witness/docker-compose.yml` |

Caddy gets Let's Encrypt certificates automatically, so the phone `/scan` page has HTTPS and needs no tunnel.

## 1. Witness host (do this first)

```bash
git clone https://github.com/Peasac/PaperTrail.git && cd PaperTrail/witness
WITNESS_DOMAIN=witness.example.org docker compose up -d --build
```

After step 2, pin the backend's key so nobody else can post checkpoints:

```bash
# on the main VM
docker compose -f docker-compose.prod.yml exec backend python -m app.cli pubkey
# on the witness host
WITNESS_DOMAIN=witness.example.org WITNESS_TRUSTED_PUBKEY=<that key> docker compose up -d
```

## 2. Main VM

```bash
git clone https://github.com/Peasac/PaperTrail.git && cd PaperTrail
cp .env.example .env
```

Fill in `.env` (never commit it):

- `DOMAIN=papertrail.example.org` (DNS A record pointing at this VM)
- `POSTGRES_PASSWORD=` a long random string
- `JWT_SECRET`, `MASTER_KEY_B64`, `QR_HMAC_KEY_B64`, `LEDGER_ED25519_PRIVATE_B64`: generate once with `cd backend && python -m app.cli keys --write`, or copy from a trusted laptop. **Keep `LEDGER_ED25519_PRIVATE_B64` the same across redeploys**, or the existing chain can no longer be verified.
- `WITNESS_URL=https://witness.example.org`
- `DEMO_PASSWORDS=admin:...,official:...,investigator:...,controller:...` (one per role; share only with the team and judges)
- `DEMO_MODE=true` for the event; set `false` for a link left running afterwards (turns off the demo clock and the tamper button)

```bash
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml exec backend python -m app.cli seed
```

Telethon (P3): copy the session file to `.secrets/` on the VM; it is mounted read-only.

## 3. Check it (PLAN.md 11.5)

- [ ] `https://<DOMAIN>` loads with a valid certificate; each role logs in with its password; a wrong one is refused
- [ ] A phone opens `https://<DOMAIN>/scan`, scans a printed label (`scripts/print_labels.py`), and the alert shows on the Command Centre within 2 s
- [ ] Ledger Explorer: **Checkpoint now** shows "received" (the witness got it)
- [ ] Redeploy (`docker compose -f docker-compose.prod.yml up -d --build`), then Ledger Explorer still says **Chain verified** and earlier seal photos still open
- [ ] Post to our test Telegram channel; LeakWatch picks it up (P3)
- [ ] The tipline rejects a 50 MB file and a `.exe` (P3)

## Notes

- `/docs` is not served on the public site. Use `ssh -L 8000:localhost:8000` and open `http://localhost:8000/docs`, or run locally.
- Backups: the `backup` service writes `papertrail-YYYY-MM-DD.sql.gz` daily to the `backups` volume and keeps 7 days. For the event, `scripts/demo_reset.sh --docker` is the recovery plan.
- One backend worker only: the scheduler runs inside the API process. More workers would run every job several times.
