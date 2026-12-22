# Copyright 2026 Base Lógica (baselogica.com)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
"""What it changes of the interests module of the Odoo community (account_interests):
the fiscal position and the taxes of the interest note, and what the customer reads on
it. That module takes the fiscal position of the customer's form and only the taxes of
the interest product that belong to the company itself; this one takes the fiscal
position of the overdue invoices the note charges, and the taxes the way Odoo picks them
on an invoice (a branch uses the ones of its parent company). That module writes the
note for itself: the rate as a decimal, each line by an internal key, the price with all
its decimals and its own mark as the origin of the paper and the reference of the
email; this one writes the period and the rate as a percentage, each line by what it
charges and in cents, in the customer's language, and leaves the mark out of the paper
and the email. It is retired when account_interests does the same."""

from . import models
