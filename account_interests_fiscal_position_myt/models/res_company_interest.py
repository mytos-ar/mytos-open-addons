# Copyright 2026 Base Lógica (baselogica.com)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from collections import defaultdict

from dateutil.relativedelta import relativedelta

from odoo import Command, models
from odoo.tools import safe_eval
from odoo.tools.misc import format_date, formatLang

# The keys the interests module gives to what a note charges, which it also writes as
# the name of each line (account_interests, models/res_company_interest.py): the debt
# overdue before the period, the invoices that fell due in it and, with late payment
# interest, the payments made after their due date.
BEFORE = "Deuda periodos anteriores"
IN_THE_PERIOD = "Deuda último periodo"
PAID_LATE = "Deuda pagos vencidos"


class ResCompanyInterest(models.Model):
    _inherit = "res.company.interest"

    def _prepare_interest_invoice(self, partner, debt, to_date, journal):
        vals = super()._prepare_interest_invoice(partner, debt, to_date, journal)
        if not vals:
            return vals
        position = self._myt_overdue_fiscal_position(partner, to_date)
        if position is None:
            # nothing to read: the one of the customer's form, as the interests module
            position = self.env["account.fiscal.position"].browse(
                vals["fiscal_position_id"]
            )
        # the taxes of the product as Odoo picks them on an invoice line: the ones of
        # the company or, for a branch without its own, of its parent company
        taxes = position.map_tax(
            self.interest_product_id.taxes_id._filter_taxes_by_company(self.company_id)
        )
        vals["fiscal_position_id"] = position.id
        # the period whose interest the note charges, and not the month of its date,
        # which the Argentine localization fills in when the note is confirmed: its
        # paper and the electronic invoice say this one
        start, end = self._myt_period(to_date)
        vals["l10n_ar_afip_service_start"] = start
        vals["l10n_ar_afip_service_end"] = end
        # what the customer reads, in the customer's language, not in the one of the
        # user who runs the scheduled action
        rule = self.with_context(lang=partner.lang or self.env.user.lang)
        names = rule._myt_line_names()
        currency = self.company_id.currency_id
        for command in vals["invoice_line_ids"]:
            line = command[2]
            line["tax_ids"] = [Command.set(taxes.ids)]
            line["name"] = names.get(line["name"], line["name"])
            # in cents, as the amount the line charges
            line["price_unit"] = currency.round(line["price_unit"])
        vals["narration"] = rule._myt_note_text(debt, to_date)
        return vals

    def _myt_line_names(self):
        """Each line of the note, by what it charges."""
        return {
            BEFORE: self.env._("Interest on the debt overdue before the period"),
            IN_THE_PERIOD: self.env._(
                "Interest on the invoices that fell due in the period"
            ),
            PAID_LATE: self.env._("Interest on the payments made after their due date"),
        }

    def _myt_note_text(self, debt, to_date):
        """The note at the bottom: the period and the rate of what the note charges, as
        a percentage. The debt overdue before the period takes its own rate, when the
        rule has one; the rest, the rate of the rule, as the interests module computes
        them."""
        self.ensure_one()
        start, end = self._myt_period(to_date)
        per = {
            "daily": self.env._("per day"),
            "weekly": self.env._("per week"),
            "monthly": self.env._("per month"),
            "yearly": self.env._("per year"),
        }[self.rule_type]
        charged = [
            key
            for key, value in debt.items()
            if isinstance(value, int | float) and value > 0
        ]
        before = self.past_due_rate or self.rate
        rates = {before if key == BEFORE else self.rate for key in charged}
        period = {
            "start": format_date(self.env, start),
            "end": format_date(self.env, end),
            "per": per,
        }
        if len(rates) > 1:
            return self.env._(
                "Late payment interest from %(start)s to %(end)s: %(before)s %(per)s "
                "on the debt overdue before the period and %(rate)s %(per)s on the "
                "rest.",
                before=self._myt_percent(before),
                rate=self._myt_percent(self.rate),
                **period,
            )
        return self.env._(
            "Late payment interest from %(start)s to %(end)s, at a rate of %(rate)s "
            "%(per)s.",
            rate=self._myt_percent(rates.pop() if rates else self.rate),
            **period,
        )

    def _myt_period(self, to_date):
        """The first and the last day of the period the rule charges up to `to_date`,
        as the interests module computes it: from one period before, to the day
        before `to_date`."""
        self.ensure_one()
        start = to_date + self._calculate_date_deltas(self.rule_type, -self.interval)
        return start, to_date - relativedelta(days=1)

    def _myt_percent(self, rate):
        """A rate of the rule, a fraction of four decimals (0.0218), as the customer
        reads it (2,18 %)."""
        return f"{formatLang(self.env, rate * 100, digits=2)} %"

    def _myt_overdue_fiscal_position(self, partner, to_date):
        """The fiscal position of the invoices whose interest the note charges: the ones
        still overdue at the end of the period and, with late payment interest, the ones
        paid late in it, with the same filters as the interests module. With several,
        the one of the largest part of the debt; None when there is no invoice."""
        self.ensure_one()
        debt = defaultdict(float)
        overdue = self.env["account.move.line"].search(
            self._get_move_line_domains()
            + [
                ("partner_id", "=", partner.id),
                ("amount_residual", ">", 0),
                ("date_maturity", "<", to_date),
            ]
        )
        for line in overdue:
            debt[line.move_id.fiscal_position_id] += line.amount_residual
        if self.late_payment_interest:
            from_date = to_date + self._calculate_date_deltas(
                self.rule_type, -self.interval
            )
            domain = [
                ("debit_move_id.partner_id", "=", partner.id),
                ("debit_move_id.parent_state", "=", "posted"),
                ("debit_move_id.account_id", "in", self.receivable_account_ids.ids),
                ("credit_move_id.date", ">=", from_date),
                ("credit_move_id.date", "<", to_date),
            ]
            if self.domain:
                domain.append(
                    (
                        "debit_move_id",
                        "any",
                        safe_eval.safe_eval(self.domain, self._get_eval_context()),
                    )
                )
            for part in self.env["account.partial.reconcile"].search(domain):
                paid = part.debit_move_id
                if paid.date_maturity and part.credit_move_id.date > paid.date_maturity:
                    debt[paid.move_id.fiscal_position_id] += part.amount
        if not debt:
            return None
        return max(debt, key=debt.get)
