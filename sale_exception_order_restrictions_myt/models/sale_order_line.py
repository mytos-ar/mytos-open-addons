# Copyright 2026 Base Lógica (baselogica.com)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import models


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    def _exception_use_current_cursor(self):
        """The lines of an order created in this same transaction, like the order
        itself (``sale.order``)."""
        return (
            bool(self.order_id._myt_created_now())
            or super()._exception_use_current_cursor()
        )

    def _detect_exceptions(self, rule):
        """The engine also stores the exceptions of the lines through the other
        connection, and only this context makes it use the one of the order. It goes no
        further than this call: with it, the engine would not stop the order. To be
        removed with ``_exception_use_current_cursor``."""
        if not self.order_id._myt_created_now():
            return super()._detect_exceptions(rule)
        lines = self.with_context(
            base_exception_no_rollback={"sale.order": self.order_id.ids}
        )
        orders = super(SaleOrderLine, lines)._detect_exceptions(rule)
        return orders.with_env(self.env)
