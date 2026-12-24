# Copyright 2026 Base Lógica (baselogica.com)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

from odoo.addons.base_exception.exceptions import BaseExceptionError


@tagged("post_install", "-at_install")
class TestNewOrderConfirm(TransactionCase):
    """An order created and confirmed in one step, like the one Odoo creates from a
    task: another connection does not see it yet, and that is where the engine reads
    the exceptions. The engine uses the connection of the test instead, which hides
    it: ``test_base_exception`` makes it open the other one, as in production."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # a user stored before the test: for the other connection, only the order is
        # missing
        cls.salesman = cls.env.ref("base.user_admin")
        cls.customer = cls.env["res.partner"].create({"name": "Store in one step"})
        cls.product = cls.env["product.product"].create(
            {"name": "Installation", "type": "service", "list_price": 50.0}
        )
        # each test turns on its own rule
        cls.env["exception.rule"].search([]).active = False

    def _create_and_confirm(self):
        env = self.env(user=self.salesman.id, context={"test_base_exception": True})
        order = env["sale.order"].create(
            {
                "partner_id": self.customer.id,
                "order_line": [Command.create({"product_id": self.product.id})],
            }
        )
        order.action_confirm()
        return order

    def _rule(self, model, domain):
        return self.env["exception.rule"].create(
            {
                "name": "Rule in one step",
                "description": "Fix it in one step.",
                "model": model,
                "exception_type": "by_domain",
                "domain": domain,
            }
        )

    def _assert_stopped_with_its_reason(self):
        """The order is not created, so the popup of the engine has no order to open
        on: the message says which rule stops it and what to do."""
        with self.assertRaises(UserError) as stopped:
            self._create_and_confirm()
        self.assertNotIsInstance(stopped.exception, BaseExceptionError)
        self.assertIn("Rule in one step: Fix it in one step.", str(stopped.exception))

    def test_without_exceptions_it_is_confirmed(self):
        order = self._create_and_confirm()
        self.assertEqual(order.state, "sale")
        self.assertFalse(order.exception_ids)

    def test_a_rule_that_does_not_apply_does_not_stop_it(self):
        self._rule("sale.order", "[('client_order_ref', '=', 'OTHER')]")
        self._rule("sale.order.line", "[('product_uom_qty', '=', 7)]")
        self.assertEqual(self._create_and_confirm().state, "sale")

    def test_a_rule_of_the_order_stops_it(self):
        self._rule("sale.order", "[('client_order_ref', '=', False)]")
        self._assert_stopped_with_its_reason()

    def test_a_rule_of_the_lines_stops_it(self):
        self._rule("sale.order.line", "[('product_uom_qty', '=', 1)]")
        self._assert_stopped_with_its_reason()
