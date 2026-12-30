# Plan: Odoo Apartment Management System (`apartment_management`)

Custom Odoo 18 addon in `addons/apartment_management` for managing apartment rooms, non-overlapping lease contracts, monthly electricity and water meter readings with customizable monthly unit pricing, monthly rent-plus-utility invoices via Odoo Accounting (`account.move`), online payment via Odoo Payment Providers (`account_payment` + `payment_stripe`), and tenant portal pages to view bills and payment history.

## Architecture Overview

- **Addon location & dependencies:** `addons/apartment_management`, depending on `["base", "mail", "portal", "account", "account_payment"]`. `payment_stripe` is installed alongside to test card checkout while keeping the module compatible with any Odoo payment provider.
- **Roles & security:** Three tiers modeled with security groups, ACLs, and record rules:
  - **Apartment Staff** (`group_apartment_staff`): manage rooms, leases, monthly meter readings, and bill generation.
  - **Apartment Admin** (`group_apartment_admin`, implies staff and `account.group_account_invoice`): full access including settings, monthly utility rates, invoice posting/cancellation, and payment provider configuration.
  - **Portal Tenants** (`base.group_portal`): read-only portal access to their own bills and payments via `/my/apartment/bills` and `/my/apartment/payments`.
- **Code structure:** One class/enum per file (`models/enums/`, `models/`, `wizards/`, `controllers/`), `StrEnum` for all Odoo `Selection` fields (no magic strings), and separate Odoo `TransactionCase` / `HttpCase` test modules under `tests/`.
- **Test & upgrade commands:**
  - Install/upgrade: `docker compose exec -T odoo odoo -d odoo_dev -u apartment_management --http-port=8070 --stop-after-init`
  - Test suite: `docker compose exec -T odoo odoo -d odoo_dev --test-tags /apartment_management --http-port=8070 --stop-after-init`

---

### Phase 1: Module Scaffold, Security Roles & Room Management [STATUS: DONE]
- Goal: Create the installable `addons/apartment_management` addon with role-based security and full CRUD for apartment rooms.
- Tasks:
  - [x] Initialize `addons/apartment_management` (`__manifest__.py`, `__init__.py`, package layout for `models/`, `models/enums/`, `wizards/`, `controllers/`, `security/`, `views/`, `data/`, `tests/`).
  - [x] Define `RoomState` (`available`, `occupied`, `maintenance`) and `RoomType` (`studio`, `one_bedroom`, `two_bedroom`, `other`) enums under `models/enums/`.
  - [x] Implement `apartment.room` (`models/apartment_room.py`) with unique `code`, `name`, `floor`, `room_type`, `monthly_rent`, `currency_id`, `state`, `initial_electricity_meter`, `initial_water_meter`, `notes`, and chatter (`mail.thread`).
  - [x] Configure `security/apartment_security.xml` (`group_apartment_staff`, `group_apartment_admin`, category) and `security/ir.model.access.csv`.
  - [x] Add room list, form, kanban, and search views plus the top-level **Apartment** app menu (`views/apartment_room_views.xml`, `views/apartment_menus.xml`).
  - [x] Add unit tests (`tests/test_apartment_room.py`) covering room creation, unique room code constraint, and staff/admin access rules.
- Done when: Module installs cleanly in `odoo_dev` with zero errors, Rooms can be created/edited/filtered in the Odoo UI, and `test_apartment_room` passes.

### Phase 2: Lease Contracts & Non-Overlap Validation [STATUS: DONE]
- Goal: Manage tenant lease contracts per room and enforce that leases on the same room can never overlap in date range.
- Tasks:
  - [x] Define `LeaseState` enum (`draft`, `active`, `expired`, `terminated`, `cancelled`) and sequence data (`data/ir_sequence_data.xml`, e.g., `LEASE/YYYY/XXXX`).
  - [x] Implement `apartment.lease` (`models/apartment_lease.py`) with `name`, `room_id`, `tenant_id` (`res.partner`), `start_date`, `end_date`, `termination_date`, `monthly_rent` (defaulted from room), `deposit_amount`, `currency_id`, `state`, and chatter.
  - [x] Implement `@api.constrains` validations: `end_date >= start_date`, `termination_date` within lease dates, and strict non-overlap assertion on `room_id` against all other non-`cancelled` leases using effective end date (`termination_date or end_date`) so overlapping ranges are blocked while adjacent dates (e.g., ends Jan 31, next starts Feb 1) and post-termination re-leasing are allowed.
  - [x] Add lifecycle actions (`action_activate`, `action_terminate`, `action_cancel`, `action_reset_draft`) and sync `apartment.room` occupancy state (`occupied` / `available`) plus a **Leases** smart button on `apartment.room`.
  - [x] Add lease views (`views/apartment_lease_views.xml`), menu entry, and ACLs.
  - [x] Add unit tests (`tests/test_apartment_lease.py`) covering partial overlap, full containment, exact-date collision, adjacent non-overlapping dates, cancelled/early-terminated room reuse, and room state transitions.
- Done when: Overlapping leases reliably raise `ValidationError` across create and write paths, adjacent and post-termination leases succeed, and `test_apartment_lease` passes.

### Phase 3: Module Settings, Monthly Utility Prices & Meter Readings [STATUS: DONE]
- Goal: Let admins configure default electricity/water unit prices, customize prices per billing month, and let staff record monthly room meter readings and usage.
- Tasks:
  - [x] Seed default service products (`Room Rent`, `Electricity Fee`, `Water Fee`) in `data/product_data.xml`.
  - [x] Extend `res.config.settings` (`models/res_config_settings.py`, `views/res_config_settings_views.xml`) to add **Settings > Apartment Management** with default electricity price per unit, default water price per unit, default invoice due days, and default service products stored via `ir.config_parameter`.
  - [x] Define `BillingMonth` (`01`..`12`) and `MeterReadingState` (`draft`, `confirmed`, `billed`) enums under `models/enums/`.
  - [x] Implement `apartment.utility.rate` (`models/apartment_utility_rate.py`) with unique `(billing_year, billing_month)`, `electricity_unit_price` and `water_unit_price` pre-filled from Settings defaults, allowing custom unit prices for any specific month.
  - [x] Implement `apartment.meter.reading` (`models/apartment_meter_reading.py`) with unique `(room_id, billing_year, billing_month)`, `room_id`, `lease_id` (auto-matched to active lease for the month), `reading_date`, `electricity_prev`/`electricity_curr`/`electricity_usage`, `water_prev`/`water_curr`/`water_usage`, auto-prefill of `*_prev` from the prior month's `*_curr` (or room initial meter), `curr >= prev` validation, and computed `electricity_fee` / `water_fee` / `total_utility_fee` from the month's `apartment.utility.rate` (falling back to Settings defaults).
  - [x] Lock snapshot unit prices on `action_confirm()` so changing Settings or rates in future months never mutates confirmed/billed historical usage records.
  - [x] Add views and menus for Monthly Utility Rates and Meter Readings (`views/apartment_utility_rate_views.xml`, `views/apartment_meter_reading_views.xml`), plus ACLs (staff can record/confirm readings; admin manages rates and settings).
  - [x] Add unit tests (`tests/test_apartment_utilities.py`) covering default settings fallback, custom monthly rate overrides, auto-carryover of previous meter readings, `curr < prev` rejection, duplicate `(room, year, month)` rejection, and snapshot immutability after confirm.
- Done when: Staff can record monthly room electricity/water usages, custom monthly rates override defaults cleanly, usage fees calculate accurately, and `test_apartment_utilities` passes.

### Phase 4: Room Rent & Utility Billing via Odoo Accounting (`account.move`) [STATUS: DONE]
- Goal: Generate monthly Odoo customer invoices (`account.move`) combining room rent, electricity fee, and water fee from each month's confirmed usage records.
- Tasks:
  - [x] Extend `account.move` (`models/account_move.py`) with `apartment_lease_id`, `apartment_room_id`, `apartment_meter_reading_id`, `apartment_billing_year`, and `apartment_billing_month`, plus duplicate-bill validation preventing two active (non-cancelled) bills for the same `(apartment_lease_id, billing_year, billing_month)`.
  - [x] Implement single-lease **Create Monthly Bill** action and batch **Generate Monthly Bills** wizard (`wizards/apartment_generate_bills_wizard.py`, `views/apartment_generate_bills_wizard_views.xml`) for a chosen `(billing_year, billing_month)` with options to auto-post or keep as draft.
  - [x] Build invoice line generation (`move_type = 'out_invoice'`):
    - Line 1: Room Rent (`1` x `lease.monthly_rent`).
    - Line 2: Electricity Fee (`reading.electricity_usage` x `reading.electricity_unit_price`, label showing `prev -> curr kWh`).
    - Line 3: Water Fee (`reading.water_usage` x `reading.water_unit_price`, label showing `prev -> curr m3`).
  - [x] Link generated invoice back to `apartment.meter.reading` (`invoice_id`, `state = billed`), expose **Bills / Invoices** smart buttons on `apartment.lease` and `apartment.room`, and add an **Apartment Bills** menu filtered to `apartment_lease_id != False`.
  - [x] Add unit tests (`tests/test_apartment_billing.py`) covering single and batch invoice generation, rent + electricity + water line totals, missing/unconfirmed reading handling, duplicate-bill prevention, and re-billing after cancelling an invoice.
- Done when: Generating monthly bills produces valid `account.move` invoices with accurate rent + electricity + water lines that post cleanly in `odoo_dev`, and `test_apartment_billing` passes.

### Phase 5: Payment Provider Integration (`account_payment` + Stripe) [STATUS: DONE]
- Goal: Enable tenants to pay posted apartment rent bills online through Odoo's payment provider engine and verify the end-to-end flow with Stripe test mode.
- Tasks:
  - [x] Verify `account_payment` invoice payment wiring on posted apartment `account.move` bills (portal payment button, `/my/invoices/<id>` checkout, and **Share Payment Link** via `payment.link.wizard`).
  - [x] Add helper actions/fields on `account.move` and `apartment.lease` to surface linked `payment.transaction` status and open the tenant portal bill preview directly from the backend.
  - [x] Configure `payment_stripe` in local `odoo_dev` (ensure company chart of accounts and Stripe payment journal/method are initialized, Test Mode enabled with `.env` Stripe test keys, Card payment method active).
  - [x] Add automated tests (`tests/test_apartment_payment.py`) creating a posted apartment invoice and simulating a `payment.transaction` completion (`_set_done()` + `_post_process()`) to assert that `account.payment` is created, reconciled against the invoice, and `payment_state` transitions to `paid` / `in_payment`.
- Done when: `test_apartment_payment` passes and a real test-card (`4242 4242 4242 4242`) payment against a posted apartment rent bill in `odoo_dev` marks the bill Paid and creates a reconciled `account.payment`.

### Phase 6: Tenant Portal Pages (View Bills & Payment History) [STATUS: DONE]
- Goal: Provide dedicated, tenant-scoped Customer Portal pages where logged-in tenants can view their apartment bills, pay unpaid bills, and inspect their full payment history.
- Tasks:
  - [x] Implement `ApartmentPortal` controller (`controllers/portal.py`, extending `CustomerPortal`) adding:
    - Portal home (`/my`) counters and menu cards for **Apartment Bills** and **Apartment Payments**.
    - `/my/apartment/bills` and `/my/apartment/bills/<int:invoice_id>`: tenant's rent bills with room code, billing period, meter reading breakdown (previous, current, units, rate, fee), total amount, payment status badge, and **Pay Now** button routing to `account_payment` Stripe checkout.
    - `/my/apartment/payments` (with pagination, sorting, and status filters): tenant's payment history combining reconciled `account.payment` records and online `payment.transaction` entries for apartment bills, showing date, reference, room/period, provider (e.g., Stripe), amount, status, and bill link.
  - [x] Create QWeb portal templates (`views/portal_templates.xml`) matching Odoo 18's standard portal layout.
  - [x] Add portal security rules (`security/apartment_security.xml`) scoping tenant reads strictly to `partner_id = user.partner_id.commercial_partner_id`.
  - [x] Add `HttpCase` portal tests (`tests/test_apartment_portal.py`) verifying authenticated portal tenants see their own bills and payments, receive HTTP 403/404 for another tenant's bills, and unauthenticated visitors are redirected to login.
- Done when: Logged-in portal tenants can view `/my/apartment/bills` and `/my/apartment/payments`, launch Stripe checkout for unpaid bills, see confirmed payments immediately after paying, and `test_apartment_portal` passes.

### Phase 7: End-to-End Verification & Tutorial Documentation [STATUS: DONE]
- Goal: Run full automated and end-to-end configuration verification in `odoo_dev` and document setup and workflows.
- Tasks:
  - [x] Run the full addon test suite (`--test-tags /apartment_management`) and confirm zero warnings or failures.
  - [x] Verify `odoo_dev` readiness (`apartment_management` and `payment_stripe` installed, `generic_coa` active, Stripe provider in Test Mode & published with Bank journal and active Card method, `/web/login` HTTP 200) and verify the full workflow programmatically across `TestApartmentRoom`, `TestApartmentLease`, `TestApartmentUtilities`, `TestApartmentBilling`, `TestApartmentPayment`, and `TestApartmentPortal`.
  - [x] Write `tutorials/005-Apartment_management_system/TUTORIAL.md` covering module installation, Chart of Accounts & Stripe Test Mode setup, monthly staff workflow, and tenant portal walkthrough.
  - [x] Update `TODO.md` checkboxes once implementation is complete.
- Done when: All automated tests pass, the full local Stripe payment and portal flow is verified end-to-end, and the tutorial doc is complete.

---

## Confirmed Decisions

- **Billing engine:** Use Odoo Accounting (`account.move` customer invoices) + `account_payment` so rent bills leverage Odoo's built-in invoicing, reconciliation, and payment provider pipeline.
- **Tenant payment view:** Build Customer Portal pages (`/my/apartment/bills` and `/my/apartment/payments`) for tenant users alongside backend views for staff and admins.
- **Monthly utility workflow:** Staff record monthly electricity and water meter readings per room (producing monthly usage records), and those usages are multiplied by that month's unit prices (defaulted from module Settings and customizable per month) when generating the monthly room rent invoice.

## Unknowns, risks, assumptions

- **Chart of Accounts in `odoo_dev`:** `account` is currently uninstalled in `odoo_dev`. Installing `account` requires an active Chart of Accounts (`l10n_generic_coa` or regional localization) on the default company before `account.move` invoices can be posted; Phase 4/5 setup must verify a COA is loaded on the company.
- **Stripe local testing:** Stripe webhooks cannot reach `localhost:8069` directly without `stripe listen --forward-to http://localhost:8069/payment/stripe/webhook`, though standard browser return (`/payment/stripe/return`) already confirms `PaymentIntent` status synchronously (same behavior documented in `tutorials/001-Built-in_payment_stripe/TUTORIAL.md`).
- **Assumptions:**
  - Single-company setup in `odoo_dev` using the company's default currency.
  - One monthly meter reading record per `(room, billing_year, billing_month)` covers both electricity and water meters.
  - Partial/prorated mid-month rent calculation is out of scope for v1 (full `lease.monthly_rent` is billed per month; staff can adjust invoice lines before posting if needed).
