# Odoo Master Password vs Admin Web Login

**Date:** 2026-12-30

## Summary
`ODOO_ADMIN_PASSWORD` sets `admin_passwd` in `config/odoo.conf.template`, which
is Odoo's Database Master Password rather than the `/web/login` password for
the `admin` user. Fresh CLI-initialized databases use `admin` / `admin` for
initial web sign-in.

## Key points
- `ODOO_ADMIN_PASSWORD` (`admin_passwd`) is only for Database Manager actions
  (create, backup, restore, duplicate, or drop databases).
- `docker/ensure_modules.sh` initializes the database via `odoo -d <db> -i ...`,
  which creates the default superuser with login `admin` and password `admin`.
- Change the `admin` web password immediately after first login under
  **My Profile > Account Security**.
- Use `--show-credentials` on `scripts/deploy-vps.sh` to print the URL, initial
  web login, master password, and PostgreSQL credentials after deploy.

## Code / commands
```bash
# Show credentials after VPS deployment
./scripts/deploy-vps.sh ubuntu 203.0.113.10 ~/.ssh/vps_key --show-credentials

# Standalone credential lookup on an already deployed VPS
./scripts/subs/deploy/show-remote-credentials.sh \
  ubuntu 203.0.113.10 ~/.ssh/vps_key odoo_apartment_management
```

## Open questions / next steps
- Consider automating initial `admin` user password rotation during first boot
  if zero-touch non-default web login credentials are needed.
