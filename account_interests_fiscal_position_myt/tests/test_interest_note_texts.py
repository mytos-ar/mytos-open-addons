# Copyright 2026 Base Lógica (baselogica.com)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import Command, fields
from odoo.tests import tagged
from odoo.tools import html2plaintext

from odoo.addons.l10n_ar.tests.common import TestArCommon

MODULE = "account_interests_fiscal_position_myt"
# the mark the interests module leaves on its notes, to find them
MARK = "Interests Invoice"


@tagged("post_install", "-at_install")
class TestInterestNoteTexts(TestArCommon):
    """The interest note says what it charges in the words of the customer who reads
    it: the period and the rate as a percentage, each line by what it charges and its
    price in cents; and its paper and its email, without the mark the interests module
    uses to find its notes, which stays in the note."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("es_419")
        cls.env["ir.module.module"]._load_module_terms(
            [MODULE], ["es_419"], overwrite=True
        )
        cls.journal = cls._create_journal("preprinted")
        # the run of 01/12 charges the period from 01/11 to 30/11
        cls.to_date = fields.Date.to_date("2026-12-01")
        cls.customer = cls.partner_cf
        cls.customer.lang = "es_419"
        cls.vat = cls.env["account.tax"].search(
            [
                ("type_tax_use", "=", "sale"),
                ("amount", "=", 21.0),
                ("amount_type", "=", "percent"),
                ("company_id", "=", cls.company_ri.id),
            ],
            limit=1,
        )
        product = cls.env["product.product"].create(
            {
                "name": "Late payment interest",
                "type": "service",
                "list_price": 0.0,
                "taxes_id": [Command.set(cls.vat.ids)],
            }
        )
        receivable = cls.env["account.account"].search(
            [
                ("account_type", "=", "asset_receivable"),
                *cls.env["account.account"]._check_company_domain(cls.company_ri),
            ]
        )
        cls.rule = cls.env["res.company.interest"].create(
            {
                "company_id": cls.company_ri.id,
                "receivable_account_ids": [Command.set(receivable.ids)],
                "interest_product_id": product.id,
                "rate": 0.0218,
                "past_due_rate": 0.0218,
                "rule_type": "monthly",
                "interval": 1,
                "next_date": cls.to_date,
                "automatic_validation": False,
                "domain": f"[('move_id.invoice_origin', '!=', '{MARK}')]",
            }
        )

    def setUp(self):
        super().setUp()
        # the interests module commits between batches, which the test cursor forbids
        self.patch(self.env.cr, "commit", lambda: None)

    def _invoice(self, due, origin=False):
        """An invoice of $ 121.000 (100.000 plus VAT), due on `due`."""
        invoice = self.env["account.move"].create(
            {
                "move_type": "out_invoice",
                "partner_id": self.customer.id,
                "journal_id": self.journal.id,
                "invoice_date": due,
                "invoice_date_due": due,
                "invoice_origin": origin,
                "invoice_line_ids": [
                    Command.create(
                        {
                            "name": "Service",
                            "quantity": 1,
                            "price_unit": 100000.0,
                            "tax_ids": [Command.set(self.vat.ids)],
                        }
                    )
                ],
            }
        )
        invoice.action_post()
        return invoice

    def _note(self):
        self.rule.create_interest_invoices()
        return self.env["account.move"].search(
            [("partner_id", "=", self.customer.id), ("invoice_origin", "=", MARK)]
        )

    def _text(self, note):
        return html2plaintext(note.narration or "").strip()

    def _paper(self, move):
        html, _type = self.env["ir.actions.report"]._render_qweb_html(
            "account.report_invoice", move.ids
        )
        return html.decode()

    def _email(self, move):
        return str(
            self.env["account.move.send"]._get_default_mail_body(
                move, move._get_mail_template(), "en_US"
            )
        )

    def _papers_to_print(self):
        """The papers this module changes, to look at them printed with each document
        layout before delivering a change: the interest note, with the debt overdue
        before the period and the invoices that fell due in it, and an invoice with an
        origin of its own, which still shows it."""
        self._invoice(fields.Date.to_date("2026-10-20"))
        invoice = self._invoice(fields.Date.to_date("2026-11-14"), origin="S00042")
        return [
            ("interest-note", "account.account_invoices", self._note()),
            ("invoice-with-origin", "account.account_invoices", invoice),
        ]

    def test_each_line_says_what_it_charges(self):
        """The debt overdue before the period and the invoices that fell due in it, each
        in its line, by what it charges."""
        self._invoice(fields.Date.to_date("2026-10-20"))
        self._invoice(fields.Date.to_date("2026-11-14"))
        note = self._note()
        self.assertEqual(
            set(note.invoice_line_ids.mapped("name")),
            {
                "Interés sobre la deuda vencida antes del período",
                "Interés sobre las facturas vencidas en el período",
            },
        )

    def test_late_payment_line_says_what_it_charges(self):
        """A payment made in the period after its due date, in its line."""
        self.rule.late_payment_interest = True
        invoice = self._invoice(fields.Date.to_date("2026-11-10"))
        self.env["account.payment.register"].with_context(
            active_model="account.move", active_ids=invoice.ids
        ).create({"payment_date": fields.Date.to_date("2026-11-20")})._create_payments()
        note = self._note()
        self.assertEqual(
            note.invoice_line_ids.mapped("name"),
            ["Interés sobre los pagos fuera de término"],
        )

    def test_price_in_cents(self):
        """$ 121.000 overdue 17 days at 2,18 % per month: $ 1.494,75, not
        $ 1.494,753333, which Odoo shows with all its decimals."""
        self._invoice(fields.Date.to_date("2026-11-14"))
        note = self._note()
        self.assertEqual(note.invoice_line_ids.price_unit, 1494.75)
        self.assertEqual(note.amount_untaxed, 1494.75)

    def test_note_says_the_period_and_the_rate(self):
        """The note at the bottom, with the period and the rate as a percentage."""
        self._invoice(fields.Date.to_date("2026-11-14"))
        note = self._note()
        self.assertEqual(
            self._text(note),
            "Intereses por mora del 01/11/2026 al 30/11/2026, a la tasa del 2,18 % "
            "mensual.",
        )

    def test_two_rates_say_which_one_charges_what(self):
        """With another rate for the debt overdue before the period, the note says
        both, each with what it charges."""
        self.rule.past_due_rate = 0.03
        self._invoice(fields.Date.to_date("2026-10-20"))
        self._invoice(fields.Date.to_date("2026-11-14"))
        note = self._note()
        self.assertEqual(
            self._text(note),
            "Intereses por mora del 01/11/2026 al 30/11/2026: 3,00 % mensual sobre la "
            "deuda vencida antes del período y 2,18 % mensual sobre el resto.",
        )

    def test_only_the_debt_overdue_before_takes_its_rate(self):
        """A note of only the debt overdue before the period says its rate, and only
        that one."""
        self.rule.past_due_rate = 0.03
        self._invoice(fields.Date.to_date("2026-10-20"))
        note = self._note()
        self.assertEqual(
            self._text(note),
            "Intereses por mora del 01/11/2026 al 30/11/2026, a la tasa del 3,00 % "
            "mensual.",
        )

    def test_paper_without_the_mark(self):
        """The paper of the note does not show the mark as its origin."""
        self._invoice(fields.Date.to_date("2026-11-14"))
        note = self._note()
        self.assertNotIn(MARK, self._paper(note))

    def test_paper_keeps_the_origin_of_an_invoice(self):
        """An invoice with an origin of its own still shows it on its paper."""
        invoice = self._invoice(fields.Date.to_date("2026-11-14"), origin="S00042")
        self.assertIn("S00042", self._paper(invoice))

    def test_email_without_the_mark(self):
        """The email of the note does not give the mark as its reference, and says the
        rest as Odoo writes it."""
        self._invoice(fields.Date.to_date("2026-11-14"))
        note = self._note()
        email = self._email(note)
        self.assertNotIn(MARK, email)
        self.assertIn("amounting in", email)

    def test_email_keeps_the_reference_of_an_invoice(self):
        """An invoice with an origin of its own still gives it as its reference."""
        invoice = self._invoice(fields.Date.to_date("2026-11-14"), origin="S00042")
        self.assertIn("(with reference: S00042)", self._email(invoice))

    def test_note_invoices_the_period_of_the_rule(self):
        """The note invoices the period whose interest it charges, from 01/11 to 30/11,
        and not the month of its own date: its paper and ARCA say that period."""
        self._invoice(fields.Date.to_date("2026-11-14"))
        note = self._note()
        note.action_post()
        self.assertEqual(
            (note.l10n_ar_afip_service_start, note.l10n_ar_afip_service_end),
            (fields.Date.to_date("2026-11-01"), fields.Date.to_date("2026-11-30")),
        )

    def test_late_payment_note_invoices_the_period_of_the_rule(self):
        """A note of only a payment made late in the period invoices the period of the
        rule too, and not the dates of the invoice paid late."""
        self.rule.late_payment_interest = True
        invoice = self._invoice(fields.Date.to_date("2026-11-10"))
        self.env["account.payment.register"].with_context(
            active_model="account.move", active_ids=invoice.ids
        ).create({"payment_date": fields.Date.to_date("2026-11-20")})._create_payments()
        note = self._note()
        note.action_post()
        self.assertEqual(
            (note.l10n_ar_afip_service_start, note.l10n_ar_afip_service_end),
            (fields.Date.to_date("2026-11-01"), fields.Date.to_date("2026-11-30")),
        )
