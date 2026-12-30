# Apartment Management System (`apartment_management`)

Custom Odoo 18 module in `addons/apartment_management` for managing apartment rooms, non-overlapping lease contracts, monthly electricity and water meter readings, per-month custom utility pricing, monthly rent-plus-utility customer invoices (`account.move`), Stripe/Odoo payment provider checkout (`account_payment` + `payment_stripe`), and tenant portal pages (`/my/apartment/bills` and `/my/apartment/payments`).

## Architecture Overview

- **Models & Enums (`addons/apartment_management/models/`):**
  - `apartment.room` (`apartment_room.py`): rooms with unique `code`, `room_type`, `monthly_rent`, baseline electricity/water meters, occupancy state (`RoomState`), and Leases/Bills smart buttons.
  - `apartment.lease` (`apartment_lease.py`): sequential contracts (`LEASE/YYYY/XXXX`), `start_date`/`end_date`/`termination_date`, `@api.constrains` non-overlap check per room using effective end dates, lifecycle actions (`draft`, `active`, `terminated`, `cancelled`), automatic room occupancy sync, and `create_monthly_bill(...)`.
  - `apartment.utility.rate` (`apartment_utility_rate.py`): optional per-month (`billing_year`, `billing_month`) electricity and water unit price overrides that propagate automatically to `draft` readings.
  - `apartment.meter.reading` (`apartment_meter_reading.py`): monthly `(room_id, billing_year, billing_month)` readings that carry over previous month `*_curr` values, resolve unit prices from `apartment.utility.rate` or Settings defaults, compute usage and fees, and lock prices on confirm (`draft` -> `confirmed` -> `billed`).
  - `account.move` (`account_move.py`): extends customer invoices with lease/room/reading/period links, duplicate-bill protection per `(lease, year, month)`, `apartment_payment_tx_state`, **Preview Portal Bill** action, and reading state rollback on cancel.
  - `res.config.settings` (`res_config_settings.py`): Settings under **Apartment** for default electricity/water unit prices, default due days, and service products (`Room Rent`, `Electricity Fee`, `Water Fee`).
- **Batch Wizard (`addons/apartment_management/wizards/`):**
  - `apartment.generate.bills.wizard`: creates monthly invoices for selected or all active leases overlapping `(billing_year, billing_month)`.
- **Security (`addons/apartment_management/security/`):**
  - `group_apartment_staff`: manage rooms, leases, readings, and generate bills.
  - `group_apartment_admin`: full management plus Settings, Monthly Utility Rates, and record deletion.
  - `base.group_portal`: scoped read-only rules so tenants only see their own bills, leases, and readings.
- **Tenant Portal (`addons/apartment_management/controllers/portal.py` & `views/portal_templates.xml`):**
  - `/my/apartment/bills` and `/my/apartment/bills/<id>`: lists posted apartment bills with meter breakdowns and a **Pay Now** button linking to Odoo's native `account_payment` Stripe checkout (`/my/invoices/<id>?access_token=...`).
  - `/my/apartment/payments`: unified, filterable payment history combining `payment.transaction` records and reconciled `account.payment` records.

## Setup in Local Odoo 18 (`odoo_dev`)

1. **Install `apartment_management` and `payment_stripe`:**

   ```bash
   docker compose exec -T odoo odoo -d odoo_dev -i apartment_management,payment_stripe --http-port=8070 --stop-after-init
   docker compose restart odoo
   ```

2. **Verify Chart of Accounts (`generic_coa`):**
   Posting `account.move` customer invoices requires an active Chart of Accounts on the company (`generic_coa` is loaded in `odoo_dev`).

3. **Configure Stripe Test Mode:**
   - Open `http://localhost:8069/odoo/action-payment.action_payment_provider` and click **Stripe**.
   - Set **State** to **Test Mode** (`test`), toggle **Published** on, and fill in `pk_test_...` and `sk_test_...` from `.env`.
   - Ensure the **Payment Journal** is set to your company bank journal (e.g. `Bank`) and **Card** is active under **Payment Methods**.

## Monthly Staff & Admin Workflow

1. **Configure Defaults (Admin):**
   Go to **Apartment > Configuration > Settings** to set default electricity price per unit (kWh), water price per unit (m3), and invoice due days.
2. **Customize Monthly Utility Prices (Optional, Admin):**
   Go to **Apartment > Configuration > Monthly Utility Rates** and create a rate for a specific `(year, month)` if that month uses custom unit prices.
3. **Manage Rooms & Leases (Staff):**
   - Create rooms in **Apartment > Rooms** (`initial_electricity_meter`, `initial_water_meter`, `monthly_rent`).
   - Create tenant leases in **Apartment > Leases** and click **Activate**. Overlapping dates on the same room raise a `ValidationError`; early termination (`termination_date`) frees subsequent dates cleanly.
4. **Record Monthly Meter Readings (Staff):**
   - Open **Apartment > Utilities > Meter Readings** and create a reading per room/month (previous readings auto-fill from the prior month or room initial meter).
   - Enter current electricity/water readings and click **Confirm** to lock the usage and unit price snapshot.
5. **Generate & Post Bills (Staff / Admin):**
   - Run **Apartment > Billing > Generate Monthly Bills** (or click **Create Monthly Bill** on an active lease), choose `auto_post` if ready, and inspect the generated 3-line invoice (Room Rent, Electricity Fee, Water Fee).

## Tenant Portal Walkthrough

1. Log in as a portal tenant user whose `res.partner` matches `lease.tenant_id`.
2. Open `http://localhost:8069/my` and click **Apartment Bills** (`/my/apartment/bills`).
3. Open an unpaid bill (`/my/apartment/bills/<id>`) to review the electricity/water meter breakdown and click **Pay Now**.
4. Complete checkout on `/my/invoices/<id>` with Stripe test card `4242 4242 4242 4242` (any future expiry and 3-digit CVC).
5. Check **Apartment Payments** (`http://localhost:8069/my/apartment/payments`) to confirm the payment entry appears with status **Confirmed** and the bill status shows **Paid**.

## Automated Tests

Run the full test suite (`TestApartmentRoom`, `TestApartmentLease`, `TestApartmentUtilities`, `TestApartmentBilling`, `TestApartmentPayment`, `TestApartmentPortal`):

```bash
docker compose exec -T odoo odoo -d odoo_dev --test-tags /apartment_management --http-port=8070 --stop-after-init
```
