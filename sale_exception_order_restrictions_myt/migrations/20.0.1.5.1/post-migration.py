# Copyright 2026 Base Lógica (baselogica.com)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
"""The order shows each exception as "name: description". The names were long and the
lists of the exception engine cut them; the description of the customer's data rules
began with the same sentence as their name, and it was read twice. Now the name is short
and says what stops the order, and the description of those four only what to do. The
rules are loaded once (noupdate), so the update changes each text here, field by field
and language by language, only where it is still the one the module wrote: what a
company changed stays. Running it again changes nothing."""

from psycopg2.extras import Json

MODULE = "sale_exception_order_restrictions_myt"

# xmlid -> field -> {language: (the module's text before, its text now)}
TEXTS = {
    "exception_rule_payment_term": {
        "name": {
            "en_US": (
                "Payment terms other than the customer's",
                "Payment terms other than the form's",
            ),
            "es_419": (
                "Los términos de pago no son los de la ficha del cliente",
                "Términos de pago distintos de la ficha",
            ),
        },
    },
    "exception_rule_missing_delivery_method": {
        "name": {
            "en_US": (
                "Order with goods and no delivery method",
                "Goods without delivery method",
            ),
            "es_419": (
                "La orden lleva mercadería y no tiene método de entrega",
                "Mercadería sin método de entrega",
            ),
        },
    },
    "exception_rule_delivery_method": {
        "name": {
            "en_US": (
                "Delivery method other than the customer's",
                "Delivery method other than the form's",
            ),
            "es_419": (
                "El método de entrega no es el de la ficha del cliente",
                "Método de entrega distinto de la ficha",
            ),
        },
    },
    "exception_rule_purchase_order": {
        "name": {
            "en_US": (
                "Customer's purchase order missing",
                "Purchase order missing",
            ),
            "es_419": (
                "Falta la orden de compra del cliente",
                "Falta la orden de compra",
            ),
        },
    },
    "exception_rule_credit_limit": {
        "name": {
            "en_US": (
                "Customer over its credit limit",
                "Credit limit exceeded",
            ),
            "es_419": (
                "El cliente supera su límite de crédito",
                "Límite de crédito superado",
            ),
        },
    },
    "exception_rule_customer_salesperson": {
        "name": {
            "en_US": (
                "Customer without a salesperson",
                "Form without salesperson",
            ),
            "es_419": (
                "La ficha del cliente no tiene vendedor",
                "Ficha sin vendedor",
            ),
        },
        "description": {
            "en_US": (
                (
                    "The customer's form has no salesperson: choose it in Salesperson, "
                    "in the Sales & Purchase tab of the customer or of its company, and"
                    " confirm."
                ),
                (
                    "Choose the salesperson in the Sales & Purchase tab of the customer"
                    " or of its company, and confirm."
                ),
            ),
            "es_419": (
                (
                    "La ficha del cliente no tiene vendedor: elegilo en Vendedor, en la"
                    " pestaña Ventas y compras del cliente o de su empresa, y confirmá."
                ),
                (
                    "Elegí el vendedor en la pestaña Ventas y compras del cliente o de "
                    "su empresa, y confirmá."
                ),
            ),
        },
    },
    "exception_rule_customer_industry": {
        "name": {
            "en_US": (
                "Customer without an industry",
                "Form without industry",
            ),
            "es_419": (
                "La ficha del cliente no tiene industria",
                "Ficha sin industria",
            ),
        },
        "description": {
            "en_US": (
                (
                    "The customer's form has no industry: choose it in Industry, in the"
                    " Sales & Purchase tab of the customer's company, and confirm."
                ),
                (
                    "Choose the industry in the Sales & Purchase tab of the customer's "
                    "company, and confirm."
                ),
            ),
            "es_419": (
                (
                    "La ficha del cliente no tiene industria: elegila en Industria, en "
                    "la pestaña Ventas y compras de la empresa del cliente, y confirmá."
                ),
                (
                    "Elegí la industria en la pestaña Ventas y compras de la empresa "
                    "del cliente, y confirmá."
                ),
            ),
        },
    },
    "exception_rule_delivery_address": {
        "name": {
            "en_US": (
                "Delivery address without street or city",
                "Delivery without street or city",
            ),
            "es_419": (
                "La dirección de entrega no tiene calle o ciudad",
                "Entrega sin calle o ciudad",
            ),
        },
        "description": {
            "en_US": (
                (
                    "The order carries goods and its delivery address lacks the street "
                    "or the city: fill them in the contact of the delivery address, and"
                    " confirm."
                ),
                (
                    "Fill in the street and the city in the contact of the delivery "
                    "address, and confirm."
                ),
            ),
            "es_419": (
                (
                    "La orden lleva mercadería y a su dirección de entrega le falta la "
                    "calle o la ciudad: completalas en el contacto de la dirección de "
                    "entrega y confirmá."
                ),
                (
                    "Completá la calle y la ciudad en el contacto de la dirección de "
                    "entrega, y confirmá."
                ),
            ),
        },
    },
    "exception_rule_form_delivery_method": {
        "name": {
            "en_US": (
                "Customer without a delivery method",
                "Form without delivery method",
            ),
            "es_419": (
                "La ficha del cliente no tiene método de entrega",
                "Ficha sin método de entrega",
            ),
        },
        "description": {
            "en_US": (
                (
                    "The order carries goods and the customer's form has no delivery "
                    "method: choose it in Delivery Method, in the Sales & Purchase tab "
                    "of the delivery address or of its company, and confirm."
                ),
                (
                    "Choose the delivery method in the Sales & Purchase tab of the "
                    "delivery address or of its company, and confirm."
                ),
            ),
            "es_419": (
                (
                    "La orden lleva mercadería y la ficha del cliente no tiene método "
                    "de entrega: elegilo en Método de entrega, en la pestaña Ventas y "
                    "compras de la dirección de entrega o de su empresa, y confirmá."
                ),
                (
                    "Elegí el método de entrega en la pestaña Ventas y compras de la "
                    "dirección de entrega o de su empresa, y confirmá."
                ),
            ),
        },
    },
}

# one fixed query per translated field (jsonb): the text of one language changes only if
# it is still the module's
QUERIES = {
    "name": (
        "UPDATE exception_rule SET name = name || %s WHERE id = %s AND name ->> %s = %s"
    ),
    "description": (
        "UPDATE exception_rule SET description = description || %s "
        "WHERE id = %s AND description ->> %s = %s"
    ),
}


def migrate(cr, version):
    for xmlid, fields in TEXTS.items():
        cr.execute(
            "SELECT res_id FROM ir_model_data "
            "WHERE module = %s AND name = %s AND model = 'exception.rule'",
            [MODULE, xmlid],
        )
        row = cr.fetchone()
        if not row:
            continue
        for field, languages in fields.items():
            for lang, (before, now) in languages.items():
                cr.execute(QUERIES[field], [Json({lang: now}), row[0], lang, before])
