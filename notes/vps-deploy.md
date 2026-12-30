# VPS Deployment Commands

**Date:** 2026-12-30

## Summary
Deploy the Odoo Apartment Management stack to a remote VPS over SSH using
`scripts/deploy-vps.sh`. The script clones or fast-forward pulls `main` on the
VPS, initializes or preserves `.env`, pulls the latest Docker Hub image via
`scripts/compose-up.sh`, and optionally upgrades the Odoo module.

## Key points
- Requires `<user>`, `<host>`, and `<ssh-key>` as positional arguments.
- Fresh VPS setup without `--env-file` auto-creates `.env` from `.env.example`
  with randomly generated `POSTGRES_PASSWORD` and `ODOO_ADMIN_PASSWORD`
  (mode `600`) and defaults `ODOO_DOMAIN` to `:80` (override with `--domain`).
- Pass `--no-random-password` on fresh setup to keep static passwords from
  `.env.example` (for demo deployments).
- Subsequent deploys leave an existing VPS `.env` untouched unless
  `--env-file` is passed explicitly.
- Default remote directory is `odoo_apartment_management` in the remote user's
  home directory (override with `--dir`).
- Pass `--upgrade` to run `scripts/upgrade-module.sh` after the stack starts.
- Pass `--show-credentials` to display URL, initial web login (`admin`/`admin`),
  Odoo master password, and PostgreSQL credentials after deploy.

## Code / commands
```bash
# Fresh deploy (auto-generates .env with random passwords, HTTP on :80)
./scripts/deploy-vps.sh ubuntu 203.0.113.10 ~/.ssh/vps_key

# Fresh demo deploy (keeps static passwords from .env.example and prints credentials)
./scripts/deploy-vps.sh ubuntu 203.0.113.10 ~/.ssh/vps_key \
  --no-random-password --show-credentials

# Fresh deploy with custom domain (auto-HTTPS via Caddy)
./scripts/deploy-vps.sh ubuntu 203.0.113.10 ~/.ssh/vps_key \
  --domain apartment.example.com

# First deploy uploading a prepared production .env
./scripts/deploy-vps.sh ubuntu 203.0.113.10 ~/.ssh/vps_key \
  --env-file .env.prod

# Subsequent deploys (keeps VPS .env untouched)
./scripts/deploy-vps.sh ubuntu 203.0.113.10 ~/.ssh/vps_key

# Deploy and upgrade apartment_management module
./scripts/deploy-vps.sh ubuntu 203.0.113.10 ~/.ssh/vps_key --upgrade
```

## Open questions / next steps
- Ensure Docker Engine, Docker Compose v2, and `git` are installed on the VPS
  before first deploy.
- Configure `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` in GitHub Actions
  secrets so tagged releases publish to
  `docker.io/dreamoutbox/odoo_apartment_management`.
