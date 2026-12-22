# Copyright 2026 Base Lógica (baselogica.com)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import models


class ReportProductPricelist(models.AbstractModel):
    _inherit = "report.product.report_pricelist"

    def _get_report_data(self, data, report_type="html"):
        """The brand column, only when a product of the report has a brand: a
        pricelist of products without brands stays as Odoo prints it."""
        values = super()._get_report_data(data, report_type)
        rows = [
            row
            for product in values["products"]
            for row in [product, *product.get("variants", [])]
        ]
        values["show_brand"] = any(row.get("brand") for row in rows)
        return values

    def _get_product_data(self, is_product_tmpl, product, pricelist, quantities, date):
        """The brand of each product and of each variant, which is the one of its
        product."""
        data = super()._get_product_data(
            is_product_tmpl, product, pricelist, quantities, date
        )
        data["brand"] = product.product_brand_id.name or ""
        return data
