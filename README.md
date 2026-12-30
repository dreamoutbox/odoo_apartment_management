# Odoo Apartment Management

Standalone Odoo 18 deployment repository for the `apartment_management` module (rooms, non-overlapping leases, monthly electricity/water meter readings, custom monthly utility rates, rent-plus-utility customer invoices, Stripe/Odoo payment provider checkout, and tenant portal pages).

## Screenshots

### Rooms
![Rooms list](readme-images/rooms.png)
![Bulk Create Rooms wizard](readme-images/rooms-bulk-create.png)

### Leases
![Leases list](readme-images/leases.png)
![Lease contract detail](readme-images/leases-detail.png)

### Utility Meter Readings
![Meter readings list](readme-images/meter.png)
![Meter reading detail](readme-images/meter-detail.png)

### Monthly Bills
![Apartment bills list](readme-images/bills.png)
![Apartment bill invoice detail](readme-images/bills-detail.png)

### Settings
![Apartment settings](readme-images/settings.png)

## Repository Layout

```text
.
├── addons/
│   └── apartment_management/       # Odoo 18 custom addon
├── caddy/
│   └── Caddyfile                   # Reverse proxy with automatic HTTPS and /websocket routing
├── config/
│   └── odoo.conf.template          # Odoo 18 config rendered at container startup
├── docker/
│   ├── check_modules_status.py     # Checks PostgreSQL to see if required modules are active
│   ├── check_modules_status_test.py # Unit tests for check_modules_status.py
│   ├── ensure_modules.sh           # Idempotent first-boot activator (runs -i only if missing)
│   └── entrypoint.sh               # Renders odoo.conf, runs auto-activation, launches Odoo
├── docs/
│   ├── PLAN-apartment-system.md
│   └── TUTORIAL.md
├── scripts/
│   ├── shared/                     # Reusable shell helpers
│   ├── backup-db.sh                # Backup PostgreSQL DB + Odoo filestore
│   ├── build-image.sh              # Build production Docker image
│   ├── compose-dev-up.sh           # Start local dev stack (hot reload, port 8069)
│   ├── compose-down.sh             # Stop stack (--clean removes volumes)
│   ├── compose-up.sh               # Start production VPS stack
│   ├── test.sh                     # Run /apartment_management automated tests
│   └── upgrade-module.sh           # Upgrade apartment_management after pulling updates
├── Dockerfile                      # Multi-stage build (base, dev, production)
├── docker-compose.yml              # Production stack: PostgreSQL 18 + Odoo 18 + Caddy
├── docker-compose.dev.yml          # Local dev override (bind-mounted addons, no Caddy)
└── .env.example                    # Environment template
```

## VPS Deployment

### Prerequisites

- Docker Engine and Docker Compose v2 on the VPS
- DNS `A` (and optional `AAAA`) record pointing your domain to the VPS IP
- Ports `80/tcp`, `443/tcp`, and `443/udp` open in your firewall

### 1. Configure Environment

```bash
cp .env.example .env
```

Edit `.env` and set:

- `ODOO_DOMAIN`: your domain name (e.g. `apartment.example.com`), or `:80` for HTTP-only testing without a domain
- `POSTGRES_PASSWORD`: strong random password
- `ODOO_ADMIN_PASSWORD`: strong Odoo master password
- `ODOO_DB_NAME`: database name (default `apartment_prod`); when `ODOO_DB_FILTER` is blank it automatically locks to `^<ODOO_DB_NAME>$`

### 2. Build and Start the Stack

```bash
./scripts/compose-up.sh
```

This builds the multi-stage `production` image (baking `addons/apartment_management` and the startup scripts into the image), starts PostgreSQL 18 (`postgres:18` mounted on `/var/lib/postgresql`), automatically initializes `ODOO_DB_NAME` and activates `apartment_management` and `payment_stripe` if not yet installed (with `--without-demo=all`), and starts Caddy with automatic Let's Encrypt HTTPS.

On subsequent container restarts, `check-odoo-modules.py` detects that the modules are already `installed` and skips initialization immediately.

### 3. First Sign-In & Payment Setup

1. Open `https://<ODOO_DOMAIN>` and sign in as `admin` (default initial password is `admin` — change it immediately in **My Profile > Account Security**).
2. Verify a Chart of Accounts is installed under **Accounting > Configuration > Settings**.
3. Configure Stripe under **Invoicing/Accounting > Configuration > Payment Providers > Stripe** (publishable key, secret key, webhook secret, payment journal, and active Card method).

## Using the Built Image Directly

Other users can run the built image against any PostgreSQL instance without manual module activation:

```bash
docker run -d \
  -e POSTGRES_HOST=db \
  -e POSTGRES_USER=odoo \
  -e POSTGRES_PASSWORD=strong_password \
  -e ODOO_ADMIN_PASSWORD=strong_master_password \
  -e ODOO_DB_NAME=apartment_prod \
  -p 8069:8069 \
  odoo-apartment-management:latest
```

Set `ODOO_AUTO_INIT=False` to disable automatic activation, or override `ODOO_AUTO_INSTALL_MODULES` to customize the modules checked on boot.

## Deploying Updates

```bash
git pull
./scripts/compose-up.sh
./scripts/upgrade-module.sh
```

## Backups

Create a PostgreSQL custom-format dump and filestore archive under `./backups/`:

```bash
./scripts/backup-db.sh
```

## Local Development

```bash
cp .env.example .env
./scripts/compose-dev-up.sh
./scripts/test.sh
```

Odoo starts on `http://127.0.0.1:8069` with `./addons` bind-mounted, `--dev=reload,xml`, and automatic first-boot module activation.

See `docs/TUTORIAL.md` for full module workflows and `docs/PLAN-apartment-system.md` for architecture details.
