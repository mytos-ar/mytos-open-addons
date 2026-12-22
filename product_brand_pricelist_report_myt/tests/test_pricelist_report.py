# Copyright 2026 Base Lógica (baselogica.com)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import Command
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestPricelistReportBrand(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.brand = cls.env["product.brand"].create({"name": "Brillex"})
        cls.branded = cls.env["product.product"].create(
            {
                "name": "Bleach 4 L",
                "default_code": "BLE-4",
                "product_brand_id": cls.brand.id,
            }
        )
        cls.plain = cls.env["product.product"].create(
            {"name": "Floor cloth", "default_code": "CLO-1"}
        )

    def _html(self, records):
        data = {
            "active_model": records._name,
            "active_ids": records.ids,
            "quantities": [1],
        }
        return str(self.env["report.product.report_pricelist"].get_html(data))

    def test_brand_column_with_brands(self):
        """The brand goes in its own column, before the internal reference, and a
        product without a brand leaves its cell empty."""
        html = self._html(self.branded | self.plain)
        self.assertRegex(
            html, r'<th class="px-2 text-center" style="width: 1%">Brand</th>'
        )
        self.assertRegex(
            html,
            r'<td class="text-nowrap px-2 text-center">Brillex</td>\s*'
            r"<td[^>]*>BLE-4</td>",
        )
        self.assertRegex(
            html,
            r'<td class="text-nowrap px-2 text-center"></td>\s*<td[^>]*>CLO-1</td>',
        )

    def test_no_brand_column_without_brands(self):
        """A pricelist of products without brands stays as Odoo prints it."""
        html = self._html(self.plain)
        self.assertNotIn("Brand", html)
        self.assertNotRegex(html, r"<td[^>]*></td>\s*<td[^>]*>CLO-1</td>")

    def test_each_variant_with_the_brand_of_its_product(self):
        """Each variant row shows the brand of its product."""
        self.env.ref("base.group_user").write(
            {
                "implied_ids": [
                    Command.link(self.env.ref("product.group_product_variant").id)
                ]
            }
        )
        size = self.env["product.attribute"].create(
            {
                "name": "Size",
                "value_ids": [
                    Command.create({"name": "1 L"}),
                    Command.create({"name": "5 L"}),
                ],
            }
        )
        template = self.env["product.template"].create(
            {
                "name": "Detergent",
                "product_brand_id": self.brand.id,
                "attribute_line_ids": [
                    Command.create(
                        {
                            "attribute_id": size.id,
                            "value_ids": [Command.set(size.value_ids.ids)],
                        }
                    )
                ],
            }
        )
        for variant, code in zip(
            template.product_variant_ids, ("DET-1", "DET-5"), strict=True
        ):
            variant.default_code = code
        html = self._html(template)
        for code in ("DET-1", "DET-5"):
            self.assertRegex(
                html,
                r'<td class="text-nowrap px-2 text-center">Brillex</td>\s*'
                rf"<td[^>]*>{code}</td>",
            )
