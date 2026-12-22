# Copyright 2026 Base Lógica (baselogica.com)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import fields, models

METHODS = [
    ("_myt_exception_payment_term", "Payment terms other than the form's"),
    (
        "_myt_exception_missing_delivery_method",
        "Goods without delivery method",
    ),
    ("_myt_exception_delivery_method", "Delivery method other than the form's"),
    ("_myt_exception_purchase_order", "Purchase order missing"),
    ("_myt_exception_urgent", "Urgent order"),
    ("_myt_exception_fractional_quantity", "Goods quantity with decimals"),
    ("_myt_exception_credit_limit", "Credit limit exceeded"),
    ("_myt_exception_salesperson", "Form without salesperson"),
    ("_myt_exception_industry", "Form without industry"),
    ("_myt_exception_delivery_address", "Delivery without street or city"),
    ("_myt_exception_form_delivery_method", "Form without delivery method"),
]


class ExceptionRule(models.Model):
    _inherit = "exception.rule"

    method = fields.Selection(
        selection_add=METHODS,
        ondelete={method: "cascade" for method, _label in METHODS},
    )
