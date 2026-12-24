# Copyright 2026 Base Lógica (baselogica.com)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from markupsafe import Markup

from odoo import fields, models
from odoo.exceptions import AccessError, UserError
from odoo.http import request
from odoo.tools import float_is_zero
from odoo.tools.misc import format_date, formatLang

from odoo.addons.base_exception.exceptions import BaseExceptionError


class SaleOrder(models.Model):
    """The restrictions of the order at confirmation, as rules of the community
    exception engine (``sale_exception``): Odoo does not stop an order that departs
    from the customer's form, that lacks the purchase order the customer requires or
    that is urgent, it only warns about the customer over its credit limit, and it
    stops the expired quotation only in the portal. Each restriction is a rule "by
    method" (what it checks lives here, with its tests: an Odoo filter cannot compare
    the order with the customer's form), except the expired quotation, a rule with a
    filter on "Expired", the native field; each company archives a rule or makes it
    blocking, and creates its own rules with a filter. The credit limit rule comes
    archived, and so do the rules of the customer's data that Odoo does not require
    to confirm (the salesperson and the industry of the form, the street and the
    city of the delivery address and the delivery method of the form): each company
    turns on the ones it wants filled in. The portal and automated processes are not
    stopped by any rule: they confirm with a note and an activity for the
    salesperson."""

    _inherit = "sale.order"

    def _myt_payment_term_difference(self):
        """Payment terms other than the ones Odoo proposes: those of the customer's
        form, with the company of the order. A form without payment terms does not
        stop the order."""
        self.ensure_one()
        term = self.with_company(self.company_id).partner_id.property_payment_term_id
        if not term or self.payment_term_id == term:
            return False
        return self.env._(
            "payment terms %(order)s in the order and %(form)s in the form",
            order=self.payment_term_id.display_name or self.env._("none"),
            form=term.display_name,
        )

    def _myt_has_goods(self):
        return bool(
            self.order_line.filtered(
                lambda line: line.product_id.type == "consu" and not line.is_delivery
            )
        )

    def _myt_missing_delivery_method(self):
        """The order with goods and no delivery method."""
        self.ensure_one()
        return (
            self.env._("no delivery method")
            if self._myt_has_goods() and not self.carrier_id
            else False
        )

    def _myt_delivery_method_difference(self):
        """A delivery method other than the one "Add a shipping method" proposes: the
        one of the delivery address or of its company, with the company of the order.
        A method where the customer collects the goods (a pickup) and a form without
        a method do not stop the order."""
        self.ensure_one()
        carrier = self._myt_form_delivery_method()
        if (
            not carrier
            or not self.carrier_id
            or self.carrier_id == carrier
            or self.carrier_id.myt_customer_collects
        ):
            return False
        return self.env._(
            "delivery method %(order)s in the order and %(form)s in the form",
            order=self.carrier_id.display_name,
            form=carrier.display_name,
        )

    def _myt_form_delivery_method(self):
        """The delivery method "Add a shipping method" proposes: the one of the
        delivery address or of its company, with the company of the order."""
        self.ensure_one()
        shipping = self.with_company(self.company_id).partner_shipping_id
        return shipping.property_delivery_carrier_id.filtered("active") or (
            shipping.commercial_partner_id.property_delivery_carrier_id.filtered(
                "active"
            )
        )

    def _myt_missing_salesperson(self):
        """The customer without a salesperson in its form: neither the contact nor its
        company, where Odoo takes it from for the order. The order always has one
        (whoever enters it), but the form says who follows the customer."""
        self.ensure_one()
        customer = self.partner_id
        if customer.user_id or customer.commercial_partner_id.user_id:
            return False
        return self.env._(
            "no salesperson in the form of %(customer)s",
            customer=customer.commercial_partner_id.display_name,
        )

    def _myt_missing_industry(self):
        """The customer without an industry in its form: the one of its company, which
        Odoo shares with its contacts."""
        self.ensure_one()
        customer = self.partner_id.commercial_partner_id
        if customer.industry_id:
            return False
        return self.env._(
            "no industry in the form of %(customer)s", customer=customer.display_name
        )

    def _myt_collects(self):
        """The order the customer collects (its delivery method is a pickup): it needs
        neither a delivery address nor a delivery method in the form."""
        return bool(self.carrier_id.myt_customer_collects)

    def _myt_missing_delivery_address(self):
        """The order with goods whose delivery address lacks the street or the city."""
        self.ensure_one()
        shipping = self.partner_shipping_id
        if (
            not self._myt_has_goods()
            or self._myt_collects()
            or ((shipping.street or "").strip() and (shipping.city or "").strip())
        ):
            return False
        return self.env._(
            "no street or city in the delivery address %(address)s",
            address=shipping.display_name,
        )

    def _myt_missing_form_delivery_method(self):
        """The order with goods whose customer has no delivery method in its form,
        neither the delivery address nor its company: Odoo proposes none, and the
        order has no zone of its own."""
        self.ensure_one()
        if (
            not self._myt_has_goods()
            or self._myt_collects()
            or self._myt_form_delivery_method()
        ):
            return False
        return self.env._(
            "no delivery method in the form of %(customer)s",
            customer=self.partner_shipping_id.display_name,
        )

    def _myt_missing_purchase_order(self):
        """An empty Customer Reference when the customer requires its purchase order."""
        self.ensure_one()
        customer = self.partner_id.commercial_partner_id
        if (
            not customer.myt_purchase_order_required
            or (self.client_order_ref or "").strip()
        ):
            return False
        return self.env._(
            "no Customer Reference, and %(customer)s requires its purchase order",
            customer=customer.display_name,
        )

    def _myt_fractional_quantity(self):
        """A line of goods counted in units (the unit, or a unit that relates to it,
        like a dozen or a pack) with decimals, like 1.5 units: goods counted in units
        are sold whole, and Odoo lets the fraction reach the warehouse. Setting the
        precision of the quantities to whole numbers is not the same: it rounds
        without warning, also what the barcode scanner adds up."""
        self.ensure_one()
        unit = self.env.ref("uom.product_uom_unit")
        lines = self.order_line.filtered(
            lambda line: (
                not line.display_type
                and not line.is_delivery
                and line.product_id.type == "consu"
                and (line.product_uom_id.parent_path or "").startswith(f"{unit.id}/")
                and abs(line.product_uom_qty - round(line.product_uom_qty)) > 0.00001
            )
        )
        if not lines:
            return False
        return self.env._(
            "a quantity with decimals in %(products)s",
            products=", ".join(lines.product_id.mapped("display_name")),
        )

    def _myt_is_urgent(self):
        self.ensure_one()
        tag = self.env.ref(
            "sale_exception_order_restrictions_myt.crm_tag_urgent",
            raise_if_not_found=False,
        )
        return bool(tag) and tag in self.tag_ids

    def _myt_credit_limit_exceeded(self):
        """The order that takes the customer over its credit limit: the warning Odoo
        shows on the quotation (what the customer owes, its confirmed orders to
        invoice and this order, against the limit of its form or the company's), only
        with the customer credit limit turned on in Accounting. The rule comes
        archived: each company activates it."""
        self.ensure_one()
        warning = self.partner_credit_warning
        return ". ".join(warning.splitlines()) if warning else False

    def _myt_confirmation_differences(self):
        """What sets the order apart from the customer's form, what it lacks and the
        filter rules it matches, as texts of the note: only what an active rule
        checks, because what a company archived does not matter to it."""
        self.ensure_one()
        rules = self.env["exception.rule"].sudo().search([("model", "=", "sale.order")])
        methods = set(
            rules.filtered(lambda rule: rule.exception_type == "by_method").mapped(
                "method"
            )
        )
        checks = {
            "_myt_exception_payment_term": self._myt_payment_term_difference,
            "_myt_exception_missing_delivery_method": self._myt_missing_delivery_method,
            "_myt_exception_delivery_method": self._myt_delivery_method_difference,
            "_myt_exception_purchase_order": self._myt_missing_purchase_order,
            "_myt_exception_urgent": lambda: (
                self._myt_is_urgent() and self.env._("the order is urgent")
            ),
            "_myt_exception_fractional_quantity": self._myt_fractional_quantity,
            "_myt_exception_credit_limit": self._myt_credit_limit_exceeded,
            "_myt_exception_salesperson": self._myt_missing_salesperson,
            "_myt_exception_industry": self._myt_missing_industry,
            "_myt_exception_delivery_address": self._myt_missing_delivery_address,
            "_myt_exception_form_delivery_method": (
                self._myt_missing_form_delivery_method
            ),
        }
        texts = [check() for method, check in checks.items() if method in methods]
        # the filter rules each company creates, by their name
        filters = [
            rule.name
            for rule in rules
            if rule.exception_type == "by_domain"
            and self.filtered_domain(rule._get_domain())
        ]
        return [text for text in texts if text] + filters

    def _discard_tracking(self):
        """No web request environment, no catalog update. When the confirmation was
        rolled back after writing the order (the community engine could not store
        the exceptions on its own), the engine stores them again once rolled back; in
        a web request that happens while Odoo closes the cursor of the request, after
        unsetting its environment, and the native check of a catalog update failed
        reading it: the rule was lost and the exceptions popup showed none. To be
        removed when Odoo checks the environment here, or the engine writes outside
        of the request."""
        if request and request.env is None:
            return False
        return super()._discard_tracking()

    def _myt_confirms_without_brakes(self):
        """The portal and automated processes (a system process) are not stopped: the
        order is confirmed with its note and an activity for its salesperson, who
        reviews the difference."""
        return self.env.user.share or self.env.is_superuser()

    def _myt_created_now(self):
        """The orders this same transaction creates: another connection does not see
        them yet. Odoo stamps a record with the time of the transaction that creates
        it."""
        now = self.env.cr.now()
        return self.filtered(lambda order: order.create_date == now)

    def _exception_use_current_cursor(self):
        """The engine reads and stores the exceptions through another connection, so
        that they outlive the confirmation they stop. An order created and confirmed in
        one step, like the one Odoo creates from a task, is not there yet, and the
        engine failed with "Record does not exist": it uses the connection of the
        order. To be removed when ``base_exception`` does it."""
        return bool(self._myt_created_now()) or super()._exception_use_current_cursor()

    def detect_exceptions(self):
        if self._myt_confirms_without_brakes():
            return []
        try:
            return super().detect_exceptions()
        except BaseExceptionError as error:
            if not self._myt_created_now():
                raise
            # The engine shows what stops an order in a popup over the stored order.
            # This one is not created: its screen would say nothing.
            exceptions = "\n".join(
                f"- {rule.name}: {rule.description}"
                if rule.description
                else f"- {rule.name}"
                for rule in self.exception_ids
            )
            raise UserError(
                self.env._(
                    "This order is created and confirmed in one step, and these "
                    "exceptions stop it:\n\n%(exceptions)s\n\nFix them and confirm "
                    "again, or create the order in the Sales app and confirm it there.",
                    exceptions=exceptions,
                )
            ) from error

    def _myt_exception_payment_term(self):
        return self.filtered(lambda order: order._myt_payment_term_difference())

    def _myt_exception_missing_delivery_method(self):
        return self.filtered(lambda order: order._myt_missing_delivery_method())

    def _myt_exception_delivery_method(self):
        return self.filtered(lambda order: order._myt_delivery_method_difference())

    def _myt_exception_purchase_order(self):
        return self.filtered(lambda order: order._myt_missing_purchase_order())

    def _myt_exception_urgent(self):
        return self.filtered(lambda order: order._myt_is_urgent())

    def _myt_exception_fractional_quantity(self):
        return self.filtered(lambda order: order._myt_fractional_quantity())

    def _myt_exception_credit_limit(self):
        return self.filtered(lambda order: order._myt_credit_limit_exceeded())

    def _myt_exception_salesperson(self):
        return self.filtered(lambda order: order._myt_missing_salesperson())

    def _myt_exception_industry(self):
        return self.filtered(lambda order: order._myt_missing_industry())

    def _myt_exception_delivery_address(self):
        return self.filtered(lambda order: order._myt_missing_delivery_address())

    def _myt_exception_form_delivery_method(self):
        return self.filtered(lambda order: order._myt_missing_form_delivery_method())

    def _action_cancel(self):
        """An order with quantities delivered or invoiced is not cancelled: Odoo
        cancels only what is pending and leaves the delivered goods and the posted
        invoice as they are, so the cancelled order would contradict them. It is
        undone with the return and the credit note, and then it is cancelled; a
        draft invoice does not count, because Odoo cancels it with the order. It
        lives here and not on the button, so every way of cancelling reaches it: the
        order's button and "Cancel" from the list come here after the lock of
        confirmed orders, so it also stops an order a Sales administrator unlocked.
        The precision of the quantities, not the unit of each line: the line of a
        down payment has none."""
        digits = self.env["decimal.precision"].precision_get("Product Unit")
        moved = self.filtered(
            lambda order: any(
                not float_is_zero(line.qty_delivered, precision_digits=digits)
                or not float_is_zero(line.qty_invoiced_posted, precision_digits=digits)
                for line in order.order_line
                if not line.display_type
            )
        )
        if moved:
            raise UserError(
                self.env._(
                    "With quantities delivered or invoiced, the order is not "
                    "cancelled: %(orders)s. Return what was delivered and create the "
                    "credit note of what was invoiced; then it can be cancelled.",
                    orders=", ".join(moved.mapped("name")),
                )
            )
        return super()._action_cancel()

    def _myt_note_lang(self):
        """The language of the note and the activity of an order confirmed with
        differences: its salesperson's, who reads them, or else its company's. The
        payment of an online order confirms it from an automated process, which runs
        without a language of its own."""
        self.ensure_one()
        return self.user_id.lang or self.company_id.partner_id.lang or self.env.lang

    def action_confirm(self):
        """What was confirmed with differences (the portal, an automated process or
        with the exceptions ignored) stays in the note of the order; if nobody saw
        it, also in an activity for its salesperson. Both in the salesperson's
        language."""
        automatic = self._myt_confirms_without_brakes()
        notes = {}
        for order in self:
            order_in_lang = order.with_context(lang=order._myt_note_lang())
            texts = order_in_lang._myt_confirmation_differences()
            if texts and (automatic or order.ignore_exception):
                notes[order] = (order_in_lang.env, texts)
        res = super().action_confirm()
        for order, (env_in_lang, texts) in notes.items():
            body = Markup("<p>{}</p><ul>{}</ul>").format(
                env_in_lang._("Confirmed with differences:"),
                Markup().join(Markup("<li>{}</li>").format(text) for text in texts),
            )
            order.message_post(body=body, subtype_xmlid="mail.mt_note")
            if automatic and order.user_id:
                order.activity_schedule(
                    "mail.mail_activity_data_todo",
                    summary=env_in_lang._("Order confirmed with differences"),
                    note=body,
                    user_id=order.user_id.id,
                )
        return res

    def action_myt_update_prices(self):
        """ "Update Prices" of the expired quotation: today's prices, with the same
        recalculation Odoo runs when the pricelist changes (it leaves out the
        shipping and recalculates the promotions), today's date so that dated price
        rules apply, and a new expiration like a new quotation's (the days of the
        company or of its template). Manual prices and discounts go back to the
        pricelist's, as when the pricelist changes; the pricelist does not
        recalculate the shipping: it is flagged to be updated with the native button.
        The total before and after stays in the history. While the quotation is
        valid, its prices hold: it is not updated."""
        for order in self:
            if not order.is_expired:
                raise UserError(
                    self.env._(
                        "%(order)s is not an expired quotation: its prices still hold.",
                        order=order.name,
                    )
                )
            before = order.amount_total
            order.date_order = fields.Datetime.now()
            order._recompute_prices()
            order._compute_validity_date()
            if order.order_line.filtered("is_delivery"):
                # the pricelist does not recalculate the shipping: Odoo offers to update
                # it with its usual button
                order.recompute_delivery_price = True
            # the native "Expired" is computed without dependencies: without this, it
            # would stay expired in the same transaction
            order.invalidate_recordset(["is_expired"])
            order.message_post(
                body=self.env._(
                    "Prices updated to today with the pricelist (manual prices and "
                    "discounts were replaced): the "
                    "total went from %(before)s to %(after)s; the quotation is valid "
                    "until %(validity)s.",
                    before=formatLang(self.env, before, currency_obj=order.currency_id),
                    after=formatLang(
                        self.env, order.amount_total, currency_obj=order.currency_id
                    ),
                    validity=format_date(self.env, order.validity_date)
                    if order.validity_date
                    else "-",
                )
            )
        return True

    def _myt_check_sales_manager(self, action):
        """Ignoring the restrictions and unlocking a confirmed order belong to the
        Sales administrator (and to support, the system administrator): Odoo and the
        exception engine ask for it only on the button, and any salesperson could do
        it through the API. What runs as the system (sudo) stays the same."""
        user = self.env.user
        if (
            self.env.su
            or user.has_group("sales_team.group_sale_manager")
            or user.has_group("base.group_system")
        ):
            return
        raise AccessError(
            self.env._("Only a Sales administrator can %(action)s.", action=action)
        )

    def action_ignore_exceptions(self):
        self._myt_check_sales_manager(self.env._("ignore the exceptions of an order"))
        return super().action_ignore_exceptions()

    def action_unlock(self):
        self._myt_check_sales_manager(self.env._("unlock a confirmed order"))
        return super().action_unlock()

    def write(self, vals):
        # setting "Ignore Exceptions" by hand is the same as the button; clearing it
        # (back to draft) is not stopped
        if vals.get("ignore_exception"):
            self._myt_check_sales_manager(
                self.env._("ignore the exceptions of an order")
            )
        # unlocking by hand is the same as "Unlock"; a subscription that reopens is
        # unlocked by its own process
        if "locked" in vals and not vals["locked"]:
            locked = self.filtered("locked")
            if "subscription_state" in self._fields:
                locked = locked.filtered(lambda order: not order.subscription_state)
            if locked:
                self._myt_check_sales_manager(self.env._("unlock a confirmed order"))
        return super().write(vals)
