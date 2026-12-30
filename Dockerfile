# syntax=docker/dockerfile:1

# Stage 1: Base Odoo 18 runtime with config templating, auto-activation, and healthcheck tooling
FROM odoo:18 AS base

USER root

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
    curl \
    gettext-base \
    && rm -rf /var/lib/apt/lists/*

COPY --chmod=755 docker/entrypoint.sh /usr/local/bin/odoo-entrypoint.sh
COPY --chmod=755 docker/ensure_modules.sh /usr/local/bin/ensure-odoo-modules.sh
COPY --chmod=755 docker/check_modules_status.py /usr/local/bin/check-odoo-modules.py
COPY --chown=odoo:odoo config/odoo.conf.template /etc/odoo/odoo.conf.template

ENV ODOO_RC=/tmp/odoo.conf \
    ODOO_DB_NAME=apartment_prod \
    ODOO_AUTO_INIT=True \
    ODOO_AUTO_INSTALL_MODULES=apartment_management,payment_stripe \
    ODOO_WITHOUT_DEMO=all

USER odoo

EXPOSE 8069 8072

ENTRYPOINT ["/usr/local/bin/odoo-entrypoint.sh"]
CMD ["odoo"]

# Stage 2: Development runtime (bind-mounts ./addons from host)
FROM base AS dev

# Stage 3: Production runtime (immutable image with apartment_management baked in)
FROM base AS production

COPY --chown=odoo:odoo addons/apartment_management /mnt/extra-addons/apartment_management
