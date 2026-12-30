from werkzeug.exceptions import NotFound

from odoo import _, http
from odoo.http import request

from odoo.addons.portal.controllers.portal import CustomerPortal, pager as portal_pager

from ..models.enums.payment_tx_state import PaymentTxState
from ..models.enums.portal_bill_filter import PortalBillFilter
from ..models.enums.portal_payment_status import PortalPaymentStatus

_ITEMS_PER_PAGE = 20


def _map_tx_status(state: str) -> tuple[PortalPaymentStatus, str]:
    """Map payment.transaction state to portal filter key and display label."""
    if state in (PaymentTxState.DONE, PaymentTxState.AUTHORIZED):
        return PortalPaymentStatus.DONE, _("Confirmed")
    if state in (PaymentTxState.CANCEL, PaymentTxState.ERROR):
        return PortalPaymentStatus.FAILED, _("Failed / Cancelled")
    return PortalPaymentStatus.PENDING, _("Pending")


class ApartmentPortal(CustomerPortal):
    """Customer Portal routes allowing tenants to view apartment bills and payment history.

    Example:
        GET /my/apartment/bills
        GET /my/apartment/payments
    """

    def _get_tenant_bills_domain(self):
        """Return base domain for posted apartment invoices owned by current tenant."""
        partner = request.env.user.partner_id.commercial_partner_id
        return [
            ("move_type", "=", "out_invoice"),
            ("apartment_lease_id", "!=", False),
            ("state", "=", "posted"),
            ("partner_id", "child_of", partner.id),
        ]

    def _collect_payment_entries(self, bills):
        """Build sorted, deduplicated payment history entries for the given apartment bills."""
        entries = []
        covered_payment_ids = set()
        bill_id_set = set(bills.ids)

        txs = bills.sudo().mapped("transaction_ids").sorted(
            key=lambda t: (t.last_state_change or t.create_date),
            reverse=True,
        )
        for tx in txs:
            if tx.payment_id:
                covered_payment_ids.add(tx.payment_id.id)
            linked_bills = tx.invoice_ids.filtered(lambda inv: inv.id in bill_id_set)
            primary_bill = linked_bills[:1]
            status_key, status_label = _map_tx_status(tx.state)
            entries.append({
                "date": (tx.last_state_change or tx.create_date).date(),
                "reference": tx.reference,
                "room_code": primary_bill.apartment_room_id.code or "",
                "billing_period": primary_bill.apartment_billing_period or "",
                "provider_name": tx.provider_id.name or _("Online Payment"),
                "amount": tx.amount,
                "currency": tx.currency_id,
                "status_key": status_key,
                "status_label": status_label,
                "bill_id": primary_bill.id if primary_bill else False,
                "bill_name": primary_bill.name if primary_bill else "",
            })

        reconciled_payments = bills.sudo()._get_reconciled_payments()
        for payment in reconciled_payments:
            if payment.id in covered_payment_ids:
                continue
            linked_bills = payment.reconciled_invoice_ids.filtered(lambda inv: inv.id in bill_id_set)
            primary_bill = linked_bills[:1]
            entries.append({
                "date": payment.date,
                "reference": payment.name or payment.memo or _("Payment"),
                "room_code": primary_bill.apartment_room_id.code or "",
                "billing_period": primary_bill.apartment_billing_period or "",
                "provider_name": payment.journal_id.name or _("Manual Payment"),
                "amount": payment.amount,
                "currency": payment.currency_id,
                "status_key": PortalPaymentStatus.DONE,
                "status_label": _("Confirmed"),
                "bill_id": primary_bill.id if primary_bill else False,
                "bill_name": primary_bill.name if primary_bill else "",
            })

        return entries

    def _prepare_home_portal_values(self, counters):
        """Populate Apartment Bills and Apartment Payments counters on /my home page."""
        values = super()._prepare_home_portal_values(counters)
        move_sudo = request.env["account.move"].sudo()
        if "apartment_bill_count" in counters or "apartment_payment_count" in counters:
            bills = move_sudo.search(self._get_tenant_bills_domain())
            if "apartment_bill_count" in counters:
                values["apartment_bill_count"] = len(bills)
            if "apartment_payment_count" in counters:
                values["apartment_payment_count"] = len(self._collect_payment_entries(bills))
        return values

    @http.route(
        ["/my/apartment/bills", "/my/apartment/bills/page/<int:page>"],
        type="http",
        auth="user",
        website=True,
    )
    def portal_my_apartment_bills(self, page=1, sortby=None, filterby=None, **kwargs):
        """Render paginated apartment rent and utility bills for the logged-in tenant."""
        values = self._prepare_portal_layout_values()
        move_sudo = request.env["account.move"].sudo()
        domain = list(self._get_tenant_bills_domain())

        searchbar_sortings = {
            "date": {"label": _("Bill Date"), "order": "invoice_date desc, id desc"},
            "period": {"label": _("Billing Period"), "order": "apartment_billing_period desc, id desc"},
            "amount": {"label": _("Amount"), "order": "amount_total desc, id desc"},
        }
        searchbar_filters = {
            PortalBillFilter.ALL: {"label": _("All"), "domain": []},
            PortalBillFilter.UNPAID: {"label": _("Unpaid"), "domain": [("payment_state", "in", ("not_paid", "partial"))]},
            PortalBillFilter.PAID: {"label": _("Paid"), "domain": [("payment_state", "in", ("paid", "in_payment"))]},
        }
        if sortby not in searchbar_sortings:
            sortby = "period"
        if filterby not in searchbar_filters:
            filterby = PortalBillFilter.ALL

        domain += searchbar_filters[filterby]["domain"]
        total_bills = move_sudo.search_count(domain)
        pager = portal_pager(
            url="/my/apartment/bills",
            url_args={"sortby": sortby, "filterby": filterby},
            total=total_bills,
            page=page,
            step=_ITEMS_PER_PAGE,
        )
        bills = move_sudo.search(
            domain,
            order=searchbar_sortings[sortby]["order"],
            limit=_ITEMS_PER_PAGE,
            offset=pager["offset"],
        )

        values.update({
            "bills": bills,
            "page_name": "apartment_bills",
            "pager": pager,
            "default_url": "/my/apartment/bills",
            "searchbar_sortings": searchbar_sortings,
            "searchbar_filters": searchbar_filters,
            "sortby": sortby,
            "filterby": filterby,
        })
        return request.render("apartment_management.portal_my_apartment_bills", values)

    @http.route(
        ["/my/apartment/bills/<int:invoice_id>"],
        type="http",
        auth="user",
        website=True,
    )
    def portal_apartment_bill_detail(self, invoice_id, **kwargs):
        """Render detailed apartment bill with utility reading breakdown and Pay Now link."""
        partner = request.env.user.partner_id.commercial_partner_id
        bill = request.env["account.move"].sudo().browse(invoice_id)
        if (
            not bill.exists()
            or not bill.apartment_lease_id
            or bill.state != "posted"
            or bill.partner_id.commercial_partner_id != partner
        ):
            raise NotFound()

        access_token = bill._portal_ensure_token()
        pay_url = f"/my/invoices/{bill.id}?access_token={access_token}"
        values = self._prepare_portal_layout_values()
        values.update({
            "bill": bill,
            "reading": bill.apartment_meter_reading_id,
            "pay_url": pay_url,
            "payment_entries": self._collect_payment_entries(bill),
            "page_name": "apartment_bill_detail",
        })
        return request.render("apartment_management.portal_apartment_bill_detail", values)

    @http.route(
        ["/my/apartment/payments", "/my/apartment/payments/page/<int:page>"],
        type="http",
        auth="user",
        website=True,
    )
    def portal_my_apartment_payments(self, page=1, sortby=None, filterby=None, **kwargs):
        """Render unified payment history for the logged-in tenant's apartment bills."""
        values = self._prepare_portal_layout_values()
        bills = request.env["account.move"].sudo().search(self._get_tenant_bills_domain())
        entries = self._collect_payment_entries(bills)

        searchbar_filters = {
            PortalPaymentStatus.ALL: {"label": _("All")},
            PortalPaymentStatus.DONE: {"label": _("Confirmed")},
            PortalPaymentStatus.PENDING: {"label": _("Pending")},
            PortalPaymentStatus.FAILED: {"label": _("Failed / Cancelled")},
        }
        searchbar_sortings = {
            "date": {"label": _("Date")},
            "amount": {"label": _("Amount")},
        }
        if filterby not in searchbar_filters:
            filterby = PortalPaymentStatus.ALL
        if sortby not in searchbar_sortings:
            sortby = "date"

        if filterby != PortalPaymentStatus.ALL:
            entries = [e for e in entries if e["status_key"] == filterby]

        if sortby == "amount":
            entries.sort(key=lambda e: (e["amount"], e["date"]), reverse=True)
        else:
            entries.sort(key=lambda e: (e["date"], e["reference"]), reverse=True)

        total_entries = len(entries)
        pager = portal_pager(
            url="/my/apartment/payments",
            url_args={"sortby": sortby, "filterby": filterby},
            total=total_entries,
            page=page,
            step=_ITEMS_PER_PAGE,
        )
        paged_entries = entries[pager["offset"]: pager["offset"] + _ITEMS_PER_PAGE]

        values.update({
            "payment_entries": paged_entries,
            "page_name": "apartment_payments",
            "pager": pager,
            "default_url": "/my/apartment/payments",
            "searchbar_sortings": searchbar_sortings,
            "searchbar_filters": searchbar_filters,
            "sortby": sortby,
            "filterby": filterby,
        })
        return request.render("apartment_management.portal_my_apartment_payments", values)
